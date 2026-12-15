from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.http import HttpResponse, HttpResponseRedirect
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib import messages
from api.views import serve_media_file

@csrf_exempt
@require_http_methods(["OPTIONS"])
def cors_preflight(request):
    response = HttpResponse()
    response["Access-Control-Allow-Origin"] = "*"
    response["Access-Control-Allow-Methods"] = "DELETE, GET, OPTIONS, PATCH, POST, PUT"
    response["Access-Control-Allow-Headers"] = "accept, accept-encoding, authorization, content-type, dnt, origin, user-agent, x-csrftoken, x-requested-with, x-parent-session-id, X-Parent-Session-ID, cache-control, pragma"
    response["Access-Control-Allow-Credentials"] = "true"
    response["Access-Control-Max-Age"] = "86400"
    return response


@staff_member_required
def seed_demo_data_view(request):
    """Admin action view to seed demo shop, admin, and products."""
    if not settings.DEBUG:
        # Demo data creates a shop admin with a published password: never on the live server.
        messages.error(request, 'Demo data is disabled on the live server.')
        return HttpResponseRedirect('/admin/')
    from django.core.management import call_command
    from io import StringIO
    out = StringIO()
    try:
        call_command('seed_demo_data', stdout=out)
        messages.success(request, f'Demo data seeded successfully. {out.getvalue()}')
    except Exception as e:
        messages.error(request, f'Seed failed: {e}')
    return HttpResponseRedirect('/admin/')


urlpatterns = [
    path('admin/seed-demo-data/', seed_demo_data_view, name='seed_demo_data'),
    path('admin/', admin.site.urls),
    path('api/', include('api.urls')),
    path('api/startup/', include('startup.urls')),
    path('cors-preflight/', cors_preflight, name='cors_preflight'),
]

# Serve media files in development
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
else:
    # Serve media files in production using custom view
    urlpatterns += [
        path('media/<path:path>', serve_media_file, name='media_file'),
    ] 