import logging
from django.conf import settings
from django.core.mail import send_mail
from api_ingesta.models import Sistema, Ejecucion

logger = logging.getLogger(__name__)


def evaluar_y_notificar_alerta(sistema: Sistema, ejecucion: Ejecucion) -> bool:
    """
    Evalúa si el sistema requiere envío de alerta por correo:
    - Solo dispara si severidad es ERROR o CRITICAL.
    - Aplica regla Anti-Spam: si sistema.alerta_activa ya es True, omite el envío.
    """
    if ejecucion.severidad not in ('ERROR', 'CRITICAL'):
        return False

    if sistema.alerta_activa:
        return False

    asunto = f"[NOC-ALERTA {ejecucion.severidad}] Fallo detectado en {sistema.codigo} - {sistema.nombre}"
    cuerpo = (
        f"Se ha registrado un incidente crítico en el sistema monitoreado:\n\n"
        f"- Sistema: [{sistema.codigo}] {sistema.nombre}\n"
        f"- Severidad: {ejecucion.severidad}\n"
        f"- Fecha de fallo: {ejecucion.fecha_fallo.strftime('%Y-%m-%d %H:%M:%S %Z')}\n"
        f"- Resumen: {ejecucion.mensaje_resumen}\n"
        f"- ID Log Documental (MongoDB): {ejecucion.mongo_log_id}\n\n"
        f"Por favor ingrese al Dashboard NOC MSC-04 para gestionar este incidente.\n"
        f"Nota: Las alertas adicionales para {sistema.codigo} permanecerán silenciadas hasta su resolución."
    )

    try:
        if settings.EMAIL_HOST_USER and settings.EMAIL_HOST_PASSWORD and 'cambiar_password' not in settings.EMAIL_HOST_PASSWORD:
            send_mail(
                subject=asunto,
                message=cuerpo,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[sistema.correo_responsable],
                fail_silently=False,
            )
        else:
            logger.warning(f"SMTP simulado (credenciales no configuradas): {asunto} -> {sistema.correo_responsable}")
    except Exception as exc:
        logger.error(f"Error enviando alerta SMTP para {sistema.codigo}: {exc}")

    # Activa la bandera anti-spam del sistema
    sistema.alerta_activa = True
    sistema.save(update_fields=['alerta_activa'])
    return True