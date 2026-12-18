from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import (
    ApplicationDetailView,
    ApplicationListView,
    ApplicationMediaView,
    ApplicationReviewStatusView,
    ApplicationStatusView,
    application_csv_export,
    application_count_view,
    InAppNotificationListView,
    InAppNotificationReadAllView,
    InAppNotificationReadView,
    AiAuditView,
    AiSendTelegramView,
    AiStatusView,
    AnnouncementSendView,
    AnnouncementViewSet,
    AuditListView,
    BranchViewSet,
    CandidateViewSet,
    DepartmentViewSet,
    EmployeePermissionView,
    EmployeeViewSet,
    employee_branches,
    employee_departments,
    InternshipApplicationListView,
    InternshipDirectionListView,
    NotificationListView,
    NotificationRetryView,
    PermissionViewSet,
    SettingsBotTestView,
    SettingsView,
    VacancyCategoryViewSet,
    VacancyQuestionViewSet,
    VacancyViewSet,
    vacancy_branches,
    vacancy_categories,
    WebApplicationSubmitView,
    csrf_token,
    analytics_view,
    dashboard_view,
    login_view,
    logout_view,
    me_view,
)


router = DefaultRouter()
router.register("branches", BranchViewSet, basename="branch")
router.register("departments", DepartmentViewSet, basename="department")
router.register("vacancy-categories", VacancyCategoryViewSet, basename="vacancy-category")
router.register("vacancies", VacancyViewSet, basename="vacancy")
router.register("candidates", CandidateViewSet, basename="candidate")
router.register("employees", EmployeeViewSet, basename="employee")
router.register("permissions", PermissionViewSet, basename="permission")
router.register("announcements", AnnouncementViewSet, basename="announcement")

urlpatterns = [
    path("csrf/", csrf_token, name="api-csrf"),
    path("login/", login_view, name="api-login"),
    path("logout/", logout_view, name="api-logout"),
    path("me/", me_view, name="api-me"),
    path("dashboard/", dashboard_view, name="api-dashboard"),
    path("analytics/", analytics_view, name="api-analytics"),
    path("dashboard/application-count/", application_count_view, name="api-application-count"),
    path("vacancies/categories/", vacancy_categories, name="api-vacancy-categories"),
    path("vacancies/branches/", vacancy_branches, name="api-vacancy-branches"),
    path("reports/applications.csv/", application_csv_export, name="api-applications-csv"),
    path("applications/", ApplicationListView.as_view(), name="api-applications"),
    path("applications/submit/", WebApplicationSubmitView.as_view(), name="api-applications-submit"),
    path("applications/<int:pk>/", ApplicationDetailView.as_view(), name="api-application-detail"),
    path("applications/<int:pk>/status/", ApplicationStatusView.as_view(), name="api-application-status"),
    path("applications/<int:pk>/review-status/", ApplicationReviewStatusView.as_view(), name="api-application-review-status"),
    path("applications/<int:application_id>/media/<int:media_id>/", ApplicationMediaView.as_view(), name="api-application-media"),
    path("internship/applications/", InternshipApplicationListView.as_view(), name="api-internship-applications"),
    path("internship/directions/", InternshipDirectionListView.as_view(), name="api-internship-directions"),
    path("vacancies/<int:vacancy_pk>/questions/", VacancyQuestionViewSet.as_view({"get": "list", "post": "create"}), name="api-vacancy-questions"),
    path("vacancies/<int:vacancy_pk>/questions/<int:pk>/", VacancyQuestionViewSet.as_view({"get": "retrieve", "patch": "partial_update", "delete": "destroy"}), name="api-vacancy-question-detail"),
    path("employees/<int:pk>/permissions/", EmployeePermissionView.as_view(), name="api-employee-permissions"),
    path("organization/branches/", employee_branches, name="api-employee-branches"),
    path("organization/departments/", employee_departments, name="api-employee-departments"),
    path("notifications/", NotificationListView.as_view(), name="api-notifications"),
    path("notifications/<int:pk>/retry/", NotificationRetryView.as_view(), name="api-notification-retry"),
    path("in-app-notifications/", InAppNotificationListView.as_view(), name="api-in-app-notifications"),
    path("in-app-notifications/<int:pk>/read/", InAppNotificationReadView.as_view(), name="api-in-app-notification-read"),
    path("in-app-notifications/read-all/", InAppNotificationReadAllView.as_view(), name="api-in-app-notifications-read-all"),
    path("announcements/send/", AnnouncementSendView.as_view(), name="api-announcements-send"),
    path("ai/status/", AiStatusView.as_view(), name="api-ai-status"),
    path("ai/audit/", AiAuditView.as_view(), name="api-ai-audit"),
    path("ai/send-telegram/", AiSendTelegramView.as_view(), name="api-ai-send-telegram"),
    path("audit/", AuditListView.as_view(), name="api-audit"),
    path("settings/", SettingsView.as_view(), name="api-settings"),
    path("settings/test-bot/", SettingsBotTestView.as_view(), name="api-settings-test-bot"),
] + router.urls
