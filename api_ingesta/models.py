from django.db import models
from django.contrib.auth.models import User


class Sistema(models.Model):
    codigo = models.CharField(max_length=30, unique=True)
    nombre = models.CharField(max_length=120)
    descripcion = models.TextField(blank=True)
    correo_responsable = models.EmailField()
    alerta_activa = models.BooleanField(default=False)  # Flag anti-spam por sistema
    activo = models.BooleanField(default=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'SISTEMAS'

    def __str__(self):
        return f"[{self.codigo}] {self.nombre}"


class Ejecucion(models.Model):
    ESTADO_CHOICES = [
        ('PENDIENTE', 'Pendiente'),
        ('EN_REVISION', 'En Revisión'),
        ('RESUELTO', 'Resuelto'),
        ('DESCARTADO', 'Descartado'),
    ]

    SEVERIDAD_CHOICES = [
        ('INFO', 'Informativo'),
        ('WARNING', 'Advertencia'),
        ('ERROR', 'Error'),
        ('CRITICAL', 'Crítico'),
    ]

    sistema = models.ForeignKey(Sistema, on_delete=models.RESTRICT, related_name='ejecuciones')
    severidad = models.CharField(max_length=15, choices=SEVERIDAD_CHOICES, default='ERROR')
    mensaje_resumen = models.CharField(max_length=255)
    estado_gestion = models.CharField(max_length=20, choices=ESTADO_CHOICES, default='PENDIENTE', db_index=True)
    fecha_fallo = models.DateTimeField(db_index=True)
    mongo_log_id = models.CharField(max_length=64, unique=True, db_index=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'EJECUCIONES'
        ordering = ['-fecha_fallo']

    def __str__(self):
        return f"{self.sistema.codigo} - {self.severidad} ({self.estado_gestion})"


class HistorialAuditoria(models.Model):
    ejecucion = models.ForeignKey(Ejecucion, on_delete=models.RESTRICT, related_name='auditorias')
    usuario = models.ForeignKey(User, on_delete=models.RESTRICT, related_name='auditorias_realizadas')
    estado_anterior = models.CharField(max_length=20)
    estado_nuevo = models.CharField(max_length=20)
    comentario = models.TextField()
    fecha_cambio = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'HISTORIAL_AUDITORIA'
        ordering = ['-fecha_cambio']

    def __str__(self):
        return f"Ejecución #{self.ejecucion_id}: {self.estado_anterior} -> {self.estado_nuevo}"