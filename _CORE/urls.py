from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path('admin/', admin.site.urls),
    path('dashboard/', include('_DASHBOARD.urls')),
    path('player/', include('_PLAYER.urls')),
]

# static and media files serving in development
from django.conf import settings
from django.conf.urls.static import static
if settings.DEBUG:
    urlpatterns += path("__reload__/", include("django_browser_reload.urls")),
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
