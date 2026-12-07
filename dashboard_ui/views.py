from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib import messages
from django.db import transaction
from django.http import JsonResponse

from core_auth.decorators import rol_requerido
from core_auth.models import Rol, PerfilUsuario
from api_ingesta.models import Sistema, Ejecucion, HistorialAuditoria
from api_ingesta.mongo_client import get_raw_log_by_id


@login_required
def dashboard_view(request):
    sistemas = Sistema.objects.filter(activo=True).order_by('codigo')

    filtro_sistema = request.GET.get('sistema', '').strip()
    filtro_severidad = request.GET.get('severidad', '').strip()
    filtro_estado = request.GET.get('estado', '').strip()

    ejecuciones = Ejecucion.objects.select_related('sistema').all()

    if filtro_sistema:
        ejecuciones = ejecuciones.filter(sistema__codigo=filtro_sistema)
    if filtro_severidad:
        ejecuciones = ejecuciones.filter(severidad=filtro_severidad)
    if filtro_estado:
        ejecuciones = ejecuciones.filter(estado_gestion=filtro_estado)

    perfil = getattr(request.user, 'perfil', None)
    rol_nombre = perfil.rol.nombre if perfil else ('Administrador' if request.user.is_superuser else 'Sin Rol')
    puede_auditar = rol_nombre in ('Administrador', 'Auditor')

    lista_ejecuciones = list(ejecuciones[:100])
    if puede_auditar:
        for ej in lista_ejecuciones:
            ej.ultimas_auditorias = list(
                HistorialAuditoria.objects.select_related('usuario')
                .filter(ejecucion=ej)
                .order_by('-id')[:3]
            )

    total_pendientes = Ejecucion.objects.filter(estado_gestion='PENDIENTE').count()
    total_en_revision = Ejecucion.objects.filter(estado_gestion='EN_REVISION').count()
    total_criticos = Ejecucion.objects.filter(severidad='CRITICAL').exclude(estado_gestion__in=['RESUELTO', 'DESCARTADO']).count()
    sistemas_en_alerta = sistemas.filter(alerta_activa=True).count()

    perfil = getattr(request.user, 'perfil', None)
    rol_nombre = perfil.rol.nombre if perfil else ('Administrador' if request.user.is_superuser else 'Sin Rol')

    context = {
        'sistemas': sistemas,
        'ejecuciones': lista_ejecuciones,
        'filtro_sistema': filtro_sistema,
        'filtro_severidad': filtro_severidad,
        'filtro_estado': filtro_estado,
        'total_pendientes': total_pendientes,
        'total_en_revision': total_en_revision,
        'total_criticos': total_criticos,
        'sistemas_en_alerta': sistemas_en_alerta,
        'rol_nombre': rol_nombre,
        'puede_gestionar': rol_nombre in ('Administrador', 'Operador NOC'),
        'puede_auditar': rol_nombre in ('Administrador', 'Auditor'),
        'es_admin': rol_nombre == 'Administrador',
    }
    return render(request, 'dashboard_ui/dashboard.html', context)


@login_required
def ver_log_mongo_json(request, ejecucion_id):
    ejecucion = get_object_or_404(Ejecucion, id=ejecucion_id)
    doc = get_raw_log_by_id(ejecucion.mongo_log_id)

    if not doc:
        return JsonResponse(
            {
                'error': 'Documento no encontrado en MongoDB o ID inválido.',
                'mongo_log_id': ejecucion.mongo_log_id,
            },
            status=404
        )

    return JsonResponse({
        'ejecucion_id': ejecucion.id,
        'sistema': ejecucion.sistema.codigo,
        'mongo_log_id': ejecucion.mongo_log_id,
        'documento_mongo': doc,
    })


@login_required
@rol_requerido('Administrador', 'Operador NOC')
def gestionar_incidente(request, ejecucion_id):
    if request.method != 'POST':
        return redirect('dashboard')

    ejecucion = get_object_or_404(Ejecucion, id=ejecucion_id)
    estado_nuevo = request.POST.get('estado_nuevo', '').strip()
    comentario = request.POST.get('comentario', '').strip()

    estados_validos = {'EN_REVISION', 'RESUELTO', 'DESCARTADO'}
    if estado_nuevo not in estados_validos or not comentario:
        messages.error(request, 'Debe seleccionar un estado válido e ingresar un comentario de auditoría.')
        return redirect('dashboard')

    estado_anterior = ejecucion.estado_gestion
    with transaction.atomic():
        ejecucion.estado_gestion = estado_nuevo
        ejecucion.save(update_fields=['estado_gestion'])

        HistorialAuditoria.objects.create(
            ejecucion=ejecucion,
            usuario=request.user,
            estado_anterior=estado_anterior,
            estado_nuevo=estado_nuevo,
            comentario=comentario,
        )

        if estado_nuevo in ('RESUELTO', 'DESCARTADO'):
            sistema = ejecucion.sistema
            if sistema.alerta_activa:
                sistema.alerta_activa = False
                sistema.save(update_fields=['alerta_activa'])

    messages.success(request, f'Incidente #{ejecucion.id} actualizado a {estado_nuevo} y registrado en auditoría.')
    return redirect('dashboard')


@login_required
@rol_requerido('Administrador')
def panel_administracion(request):
    if request.method == 'POST':
        accion = request.POST.get('accion')

        if accion == 'crear_sistema':
            codigo = request.POST.get('codigo', '').strip().upper()
            nombre = request.POST.get('nombre', '').strip()
            correo = request.POST.get('correo_responsable', '').strip()
            if codigo and nombre and correo:
                if Sistema.objects.filter(codigo=codigo).exists():
                    messages.error(request, f'El código de sistema "{codigo}" ya se encuentra registrado.')
                else:
                    Sistema.objects.create(
                        codigo=codigo,
                        nombre=nombre,
                        correo_responsable=correo,
                        activo=True
                    )
                    messages.success(request, f'Sistema {codigo} creado correctamente.')
            else:
                messages.error(request, 'Complete todos los campos del sistema.')

        elif accion == 'toggle_sistema':
            sis_id = request.POST.get('sistema_id')
            sis = get_object_or_404(Sistema, id=sis_id)
            sis.activo = not sis.activo
            sis.save(update_fields=['activo'])
            messages.success(request, f'Estado de {sis.codigo} cambiado a {"Activo" if sis.activo else "Inactivo"}.')

        elif accion == 'editar_sistema':
            sis_id = request.POST.get('sistema_id')
            nombre = request.POST.get('nombre', '').strip()
            correo = request.POST.get('correo_responsable', '').strip()
            if sis_id and nombre and correo:
                sis = get_object_or_404(Sistema, id=sis_id)
                sis.nombre = nombre
                sis.correo_responsable = correo
                sis.save(update_fields=['nombre', 'correo_responsable'])
                messages.success(request, f'Datos de {sis.codigo} actualizados correctamente.')
            else:
                messages.error(request, 'Complete nombre y correo responsable para actualizar.')

        elif accion == 'crear_usuario':
            username = request.POST.get('username', '').strip()
            password = request.POST.get('password', '').strip()
            rol_id = request.POST.get('rol_id')
            if username and password and rol_id:
                rol = get_object_or_404(Rol, id=rol_id)
                user, created = User.objects.get_or_create(username=username)
                user.set_password(password)
                user.is_active = True
                user.save()
                PerfilUsuario.objects.update_or_create(usuario=user, defaults={'rol': rol})
                messages.success(request, f'Usuario "{username}" asignado al rol {rol.nombre}.')
            else:
                messages.error(request, 'Complete usuario, contraseña y rol.')

        return redirect('panel_administracion')

    context = {
        'sistemas': Sistema.objects.all().order_by('codigo'),
        'usuarios': User.objects.select_related('perfil__rol').all().order_by('username'),
        'roles': Rol.objects.all().order_by('nombre'),
    }
    return render(request, 'dashboard_ui/admin_panel.html', context)

@login_required
@rol_requerido('Administrador', 'Auditor')
def bitacora_auditoria(request):
    filtro_usuario = request.GET.get('usuario', '').strip()
    filtro_sistema = request.GET.get('sistema', '').strip()

    registros = HistorialAuditoria.objects.select_related(
        'usuario', 'ejecucion', 'ejecucion__sistema'
    ).order_by('-id')

    if filtro_usuario:
        registros = registros.filter(usuario__username__icontains=filtro_usuario)
    if filtro_sistema:
        registros = registros.filter(ejecucion__sistema__codigo=filtro_sistema)

    context = {
        'registros': registros[:200],
        'sistemas': Sistema.objects.all().order_by('codigo'),
        'filtro_usuario': filtro_usuario,
        'filtro_sistema': filtro_sistema,
    }
    return render(request, 'dashboard_ui/auditoria.html', context)