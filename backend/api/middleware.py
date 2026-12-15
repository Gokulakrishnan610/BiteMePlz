from django.utils.deprecation import MiddlewareMixin
from django.http import HttpResponse
from django.db import close_old_connections

class DatabaseConnectionMiddleware(MiddlewareMixin):
    """Ensure database connections do not leak in async/threaded worker pools."""
    def process_request(self, request):
        close_old_connections()

    def process_response(self, request, response):
        close_old_connections()
        return response
