from datetime import datetime, timezone
from django.conf import settings
from django.db import transaction
from django.utils.dateparse import parse_datetime
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status

from .models import Sistema, Ejecucion
from .mongo_client import insert_raw_log, delete_raw_log
from alert_engine.services import evaluar_y_notificar_alerta


@api_view(['POST'])
def ingestar_log(request):
    # 1. Validación de Token de seguridad en cabecera Authorization
    auth_header = request.headers.get('Authorization', '')
    expected_token = f"Bearer {settings.API_INGESTA_TOKEN}"
    if auth_header != expected_token:
        return Response(
            {'error': 'No autorizado. Token de ingesta inválido o ausente.'},
            status=status.HTTP_401_UNAUTHORIZED
        )

    payload = request.data
    if not isinstance(payload, dict):
        return Response(
            {'error': 'El cuerpo de la petición debe ser un objeto JSON válido.'},
            status=status.HTTP_400_BAD_REQUEST
        )

    # 2. Validación de campos mínimos requeridos
    codigo_sistema = payload.get('sistema')
    severidad = str(payload.get('severidad', 'ERROR')).upper()
    mensaje = payload.get('mensaje')

    if not codigo_sistema or not mensaje:
        return Response(
            {'error': 'Los campos "sistema" y "mensaje" son obligatorios.'},
            status=status.HTTP_400_BAD_REQUEST
        )

    severidades_validas = {'INFO', 'WARNING', 'ERROR', 'CRITICAL'}
    if severidad not in severidades_validas:
        return Response(
            {'error': f'Severidad inválida. Use una de: {", ".join(severidades_validas)}'},
            status=status.HTTP_400_BAD_REQUEST
        )

    sistema = Sistema.objects.filter(codigo=codigo_sistema, activo=True).first()
    if not sistema:
        return Response(
            {'error': f'El sistema "{codigo_sistema}" no existe o está inactivo.'},
            status=status.HTTP_404_NOT_FOUND
        )

    fecha_raw = payload.get('fecha_fallo')
    fecha_fallo = parse_datetime(fecha_raw) if fecha_raw else None
    if not fecha_fallo:
        fecha_fallo = datetime.now(timezone.utc)

    # 3. Persistencia atómica híbrida (MongoDB + MariaDB con rollback)
    mongo_id = None
    try:
        mongo_id = insert_raw_log(payload)
        with transaction.atomic():
            ejecucion = Ejecucion.objects.create(
                sistema=sistema,
                severidad=severidad,
                mensaje_resumen=str(mensaje)[:255],
                estado_gestion='PENDIENTE',
                fecha_fallo=fecha_fallo,
                mongo_log_id=mongo_id,
            )
    except Exception as exc:
        # Rollback manual en MongoDB si falló la inserción en MariaDB
        if mongo_id:
            delete_raw_log(mongo_id)
        return Response(
            {'error': 'Error de persistencia híbrida. Transacción revertida.', 'detalle': str(exc)},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )

    # 4. Evaluación Anti-Spam y alerta SMTP
    alerta_enviada = evaluar_y_notificar_alerta(sistema, ejecucion)

    return Response(
        {
            'status': 'created',
            'ejecucion_id': ejecucion.id,
            'mongo_log_id': mongo_id,
            'sistema': sistema.codigo,
            'severidad': ejecucion.severidad,
            'alerta_smtp_disparada': alerta_enviada,
        },
        status=status.HTTP_201_CREATED
    )