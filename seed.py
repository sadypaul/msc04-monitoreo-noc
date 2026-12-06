import os
import django
from datetime import datetime, timezone

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'msc04_core.settings')
django.setup()

from django.contrib.auth.models import User
from core_auth.models import Rol, PerfilUsuario
from api_ingesta.models import Sistema, Ejecucion
from api_ingesta.mongo_client import insert_raw_log


def run_seed():
    print("Iniciando poblamiento de datos MSC-04...")

    # 1. Roles
    rol_admin, _ = Rol.objects.get_or_create(
        nombre='Administrador',
        defaults={'descripcion': 'Acceso total a sistemas, usuarios, configuración y gestión de incidentes.'}
    )
    rol_operador, _ = Rol.objects.get_or_create(
        nombre='Operador NOC',
        defaults={'descripcion': 'Gestiona estados de fallos, revisa logs JSON y registra auditoría.'}
    )
    rol_auditor, _ = Rol.objects.get_or_create(
        nombre='Auditor',
        defaults={'descripcion': 'Acceso de solo lectura a métricas, incidentes y trazabilidad.'}
    )

    # 2. Usuarios de prueba (clave común: Msc2026*)
    usuarios_data = [
        ('admin_noc', 'admin@msc-noc.cl', 'Sady', 'Marcoleta', rol_admin, True),
        ('operador_noc', 'operador@msc-noc.cl', 'Jordan', 'Jimenez', rol_operador, False),
        ('auditor_noc', 'auditor@msc-noc.cl', 'Jeffrey', 'Isminio', rol_auditor, False),
    ]

    for username, email, first, last, rol, is_staff in usuarios_data:
        user, created = User.objects.get_or_create(
            username=username,
            defaults={'email': email, 'first_name': first, 'last_name': last, 'is_staff': is_staff}
        )
        if created:
            user.set_password('Msc2026*')
            user.save()
        PerfilUsuario.objects.get_or_create(usuario=user, defaults={'rol': rol})

    # 3. Sistemas monitoreados
    sistemas_data = [
        ('ERP-FIN', 'ERP Financiero Central', 'erp-soporte@msc-noc.cl'),
        ('PORTAL-CLI', 'Portal Web Clientes', 'web-ops@msc-noc.cl'),
        ('API-PAGOS', 'Pasarela de Pagos Transbank/STP', 'pagos-critico@msc-noc.cl'),
    ]

    sistemas_objs = {}
    for codigo, nombre, correo in sistemas_data:
        sis, _ = Sistema.objects.get_or_create(
            codigo=codigo,
            defaults={'nombre': nombre, 'correo_responsable': correo, 'activo': True}
        )
        sistemas_objs[codigo] = sis

    # 4. Incidentes híbridos de ejemplo
    if Ejecucion.objects.count() == 0:
        sample_payload_1 = {
            'sistema': 'API-PAGOS',
            'severidad': 'CRITICAL',
            'mensaje': 'Timeout en conexión con gateway bancario (504 Gateway Timeout)',
            'host': 'srv-pagos-prod-01.msc.local',
            'trace_id': 'tr-99812-abc',
            'stacktrace': 'ConnectionTimeoutError: Read timed out after 30000ms at BankClient.authorize()',
        }
        mongo_id_1 = insert_raw_log(sample_payload_1)
        Ejecucion.objects.create(
            sistema=sistemas_objs['API-PAGOS'],
            severidad='CRITICAL',
            mensaje_resumen=sample_payload_1['mensaje'],
            estado_gestion='PENDIENTE',
            fecha_fallo=datetime.now(timezone.utc),
            mongo_log_id=mongo_id_1,
        )

        sample_payload_2 = {
            'sistema': 'ERP-FIN',
            'severidad': 'ERROR',
            'mensaje': 'Fallo en cierre batch contable nocturno: deadlock en tabla asientos',
            'host': 'srv-erp-db-02.msc.local',
            'codigo_sql': 1213,
        }
        mongo_id_2 = insert_raw_log(sample_payload_2)
        Ejecucion.objects.create(
            sistema=sistemas_objs['ERP-FIN'],
            severidad='ERROR',
            mensaje_resumen=sample_payload_2['mensaje'],
            estado_gestion='EN_REVISION',
            fecha_fallo=datetime.now(timezone.utc),
            mongo_log_id=mongo_id_2,
        )

    print("Seed ejecutado correctamente: Roles, Usuarios, Sistemas e Incidentes híbridos listos.")


if __name__ == '__main__':
    run_seed()