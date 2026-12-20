from django.conf import settings
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.static import serve

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("store.urls")),
    # Admin-uploaded product photos. Django serves them itself so the project
    # works the same with DEBUG on or off (fine for a small store; a big site
    # would put them behind the web server or a CDN).
    re_path(r"^media/(?P<path>.*)$", serve, {"document_root": settings.MEDIA_ROOT}),
]
