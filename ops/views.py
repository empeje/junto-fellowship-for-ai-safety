import logging

from django.db import DatabaseError, connection
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe


logger = logging.getLogger(__name__)


@require_safe
@never_cache
def liveness(request):
    return JsonResponse({"status": "ok"})


@require_safe
@never_cache
def readiness(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1 FROM django_migrations LIMIT 1")
            if cursor.fetchone():
                return JsonResponse({"status": "ready"})
    except DatabaseError:
        logger.warning("Readiness check could not query the database.")
    return JsonResponse({"status": "unavailable"}, status=503)
