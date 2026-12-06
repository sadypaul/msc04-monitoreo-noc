from functools import wraps
from django.core.exceptions import PermissionDenied


def rol_requerido(*roles_permitidos):
    """
    Verifica que el usuario autenticado tenga uno de los roles permitidos.
    Si no cumple, lanza PermissionDenied (HTTP 403 Forbidden).
    """
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped_view(request, *args, **kwargs):
            if not request.user.is_authenticated:
                raise PermissionDenied("Debe iniciar sesión.")

            if request.user.is_superuser:
                return view_func(request, *args, **kwargs)

            perfil = getattr(request.user, 'perfil', None)
            if not perfil or perfil.rol.nombre not in roles_permitidos:
                raise PermissionDenied("No tienes permisos suficientes para acceder a este recurso.")

            return view_func(request, *args, **kwargs)
        return _wrapped_view
    return decorator