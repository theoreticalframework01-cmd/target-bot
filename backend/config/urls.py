from pathlib import Path
from django.contrib import admin
from django.http import FileResponse, Http404
from django.urls import include, path, re_path

FRONTEND_DIST = Path(__file__).resolve().parent.parent / "frontend_dist"


def spa_view(request, resource=""):
    if not FRONTEND_DIST.exists():
        raise Http404("Frontend build not found")
    target = (FRONTEND_DIST / resource).resolve() if resource else FRONTEND_DIST / "index.html"
    if target.is_file() and str(target).startswith(str(FRONTEND_DIST.resolve())):
        content_type = None
        if target.suffix == ".webmanifest":
            content_type = "application/manifest+json"
        elif target.name == "sw.js":
            content_type = "application/javascript"
        response = FileResponse(open(target, "rb"), content_type=content_type)
        if target.name in {"sw.js", "index.html", "manifest.webmanifest"}:
            response["Cache-Control"] = "no-cache"
        if target.name == "sw.js":
            response["Service-Worker-Allowed"] = "/"
        return response
    index_file = FRONTEND_DIST / "index.html"
    if index_file.is_file():
        response = FileResponse(open(index_file, "rb"), content_type="text/html; charset=utf-8")
        response["Cache-Control"] = "no-cache"
        return response
    raise Http404("index.html not found")

from .admin_views import (
    application_certificate_download,
    application_legacy_media_download,
    application_media_view,
    reports_view,
)
from .views import public_offer_view

urlpatterns = [
    path("api/", include("apps.api.urls")),
    path(
        "oferta/",
        public_offer_view,
        name="public_offer",
    ),
    path(
        "admin/reports/",
        admin.site.admin_view(reports_view),
        name="reports",
    ),
    path(
        "admin/applications/<int:application_id>/certificate/<path:file_id>/",
        application_certificate_download,
        name="application-certificate-download",
    ),
    path(
        "admin/applications/<int:application_id>/media/<int:media_id>/",
        application_media_view,
        name="application-media",
    ),
    path(
        "admin/applications/<int:application_id>/attachment/<path:file_id>/",
        application_legacy_media_download,
        name="application-legacy-media",
    ),
    path("admin/", admin.site.urls),
    re_path(r"^(?P<resource>.*)$", spa_view, name="spa"),
]