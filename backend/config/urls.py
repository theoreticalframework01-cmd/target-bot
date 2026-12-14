from django.contrib import admin
from django.urls import include, path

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
]