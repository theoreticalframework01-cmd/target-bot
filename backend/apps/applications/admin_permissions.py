from apps.accounts.owner import is_platform_owner


def application_queryset_for_admin(request, queryset):
    if is_platform_owner(request.user):
        return queryset
    return queryset.filter(assigned_hr=request.user)


def answer_queryset_for_admin(request, queryset):
    if is_platform_owner(request.user):
        return queryset
    return queryset.filter(application__assigned_hr=request.user)


def status_history_queryset_for_admin(request, queryset):
    if is_platform_owner(request.user):
        return queryset
    return queryset.filter(application__assigned_hr=request.user)


def can_access_application(request, application):
    return (
        is_platform_owner(request.user)
        or application.assigned_hr_id == request.user.pk
    )


def applicant_queryset_for_admin(request, queryset):
    if is_platform_owner(request.user):
        return queryset
    return queryset.filter(applications__assigned_hr=request.user).distinct()


def can_access_applicant(request, applicant):
    if is_platform_owner(request.user):
        return True
    return applicant.applications.filter(assigned_hr=request.user).exists()
