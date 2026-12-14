from django.db import models
from django.db.models import Q
from django.conf import settings
from django.utils import timezone


class Applicant(models.Model):
    telegram_user_id = models.BigIntegerField(unique=True, null=True, blank=True)
    web_identifier = models.UUIDField(unique=True, null=True, blank=True)
    username = models.CharField(max_length=255, blank=True)
    first_name = models.CharField(max_length=255, blank=True)
    last_name = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["telegram_user_id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(telegram_user_id__isnull=False)
                | Q(web_identifier__isnull=False),
                name="applicant_has_platform_identifier",
            )
        ]

    def __str__(self):
        return f"Telegram {self.telegram_user_id}"


class TelegramBotUser(models.Model):
    class Language(models.TextChoices):
        UZBEK = "uz", "Uzbek"
        RUSSIAN = "ru", "Russian"
        ENGLISH = "en", "English"

    telegram_user_id = models.BigIntegerField(unique=True)
    language = models.CharField(
        max_length=2,
        choices=Language.choices,
        default=Language.UZBEK,
    )
    announcements_opted_out = models.BooleanField(default=True)
    is_blocked = models.BooleanField(default=False)
    first_seen_at = models.DateTimeField(auto_now_add=True)
    last_interaction_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["telegram_user_id"]
        indexes = [
            models.Index(
                fields=["announcements_opted_out", "is_blocked"],
                name="botuser_announce_elig_idx",
            ),
        ]

    def __str__(self):
        return "Telegram bot user"


class Application(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        SUBMITTED = "submitted", "Submitted"
        ARCHIVED = "archived", "Archived"

    class HRStatus(models.TextChoices):
        NEW = "new", "New"
        REVIEWING = "reviewing", "Reviewing"
        SHORTLISTED = "shortlisted", "Shortlisted"
        INTERVIEW = "interview", "Interview"
        ACCEPTED = "accepted", "Accepted"
        REJECTED = "rejected", "Rejected"

    class Source(models.TextChoices):
        TELEGRAM = "telegram", "Telegram"
        WEB = "web", "Web"

    class ReviewStatus(models.TextChoices):
        NEW = "new", "New"
        REVIEWED = "reviewed", "Reviewed"
        DEFERRED = "deferred", "Deferred"
        NOT_REVIEWED = "not_reviewed", "Not reviewed"

    applicant = models.ForeignKey(Applicant, on_delete=models.PROTECT, related_name="applications")
    vacancy = models.ForeignKey("vacancies.Vacancy", on_delete=models.PROTECT, related_name="applications")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DRAFT)
    hr_status = models.CharField(max_length=16, choices=HRStatus.choices, default=HRStatus.NEW)
    review_status = models.CharField(
        max_length=16,
        choices=ReviewStatus.choices,
        default=ReviewStatus.NEW,
    )
    source = models.CharField(max_length=16, choices=Source.choices, default=Source.TELEGRAM)
    assigned_hr = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="assigned_applications",
        null=True,
        blank=True,
    )
    language = models.CharField(max_length=2, default="uz")
    current_step = models.PositiveIntegerField(default=0)
    question_snapshot = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    submitted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [models.UniqueConstraint(fields=["applicant"], condition=Q(status="draft"), name="one_draft_application_per_applicant")]

    def __str__(self):
        return f"Application #{self.pk} — {self.vacancy.title}"


class ApplicationStatusHistory(models.Model):
    application = models.ForeignKey(
        Application,
        on_delete=models.CASCADE,
        related_name="status_history",
    )
    old_status = models.CharField(max_length=16)
    new_status = models.CharField(max_length=16)
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="application_status_changes",
    )
    changed_at = models.DateTimeField(auto_now_add=True)
    comment = models.TextField(blank=True)

    class Meta:
        ordering = ["-changed_at"]


class ApplicationReviewHistory(models.Model):
    application = models.ForeignKey(
        Application,
        on_delete=models.CASCADE,
        related_name="review_history",
    )
    old_status = models.CharField(max_length=16)
    new_status = models.CharField(max_length=16)
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="application_review_changes",
    )
    changed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-changed_at"]


class ApplicationAnswer(models.Model):
    application = models.ForeignKey(Application, on_delete=models.CASCADE, related_name="answers")
    vacancy_question = models.ForeignKey("vacancies.VacancyQuestion", on_delete=models.SET_NULL, null=True, blank=True, related_name="application_answers")
    question_key = models.CharField(max_length=80)
    section = models.CharField(max_length=16, default="general")
    question_text = models.CharField(max_length=1000)
    question_type = models.CharField(max_length=20)
    position = models.PositiveIntegerField(default=0)
    is_required = models.BooleanField(default=True)
    answer_data = models.JSONField(null=True, blank=True)
    is_skipped = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["position", "id"]
        constraints = [models.UniqueConstraint(fields=["application", "question_key"], name="unique_application_question_answer")]


class ApplicationMedia(models.Model):
    class MediaType(models.TextChoices):
        PHOTO = "photo", "Photo"
        IMAGE = "image", "Image"
        VIDEO = "video", "Video"
        VIDEO_NOTE = "video_note", "Video note"
        DOCUMENT = "document", "Document"
        PDF = "pdf", "PDF"

    application = models.ForeignKey(
        Application,
        on_delete=models.CASCADE,
        related_name="media",
    )
    question_key = models.CharField(max_length=80)
    media_type = models.CharField(max_length=16, choices=MediaType.choices)
    original_filename = models.CharField(max_length=255)
    content_type = models.CharField(max_length=127)
    file_size = models.PositiveBigIntegerField()
    sha256 = models.CharField(max_length=64)
    storage_key = models.CharField(max_length=512, unique=True)
    telegram_file_id = models.CharField(max_length=512)
    telegram_file_unique_id = models.CharField(max_length=512, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["application", "question_key", "telegram_file_unique_id"],
                name="unique_application_telegram_media",
            )
        ]
        indexes = [
            models.Index(fields=["application", "question_key"]),
        ]


class ApplicationNotificationDelivery(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        RETRYING = "retrying", "Retrying"
        SENT = "sent", "Sent"
        FAILED = "failed", "Failed"

    class EventType(models.TextChoices):
        NEW_APPLICATION = "new_application", "New application"
        ACCEPTED_APPLICATION = "accepted_application", "Accepted application"

    application = models.ForeignKey(
        Application,
        on_delete=models.CASCADE,
        related_name="notification_deliveries",
    )
    recipient_telegram_id = models.BigIntegerField(null=True, blank=True)
    idempotency_key = models.CharField(max_length=128, unique=True)
    event_type = models.CharField(
        max_length=32,
        choices=EventType.choices,
        default=EventType.NEW_APPLICATION,
    )
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.PENDING,
    )
    attempt_count = models.PositiveSmallIntegerField(default=0)
    next_attempt_at = models.DateTimeField(default=timezone.now, null=True, blank=True)
    last_attempt_at = models.DateTimeField(null=True, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    last_error_code = models.CharField(max_length=64, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["next_attempt_at", "id"]
        indexes = [
            models.Index(fields=["status", "next_attempt_at"]),
        ]

    def __str__(self):
        return f"Notification delivery #{self.pk} ({self.status})"


class InAppNotification(models.Model):
    class EventType(models.TextChoices):
        NEW_APPLICATION = "new_application", "New application"
        ACCEPTED_APPLICATION = "accepted_application", "Accepted application"

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="in_app_notifications",
    )
    application = models.ForeignKey(
        Application,
        on_delete=models.CASCADE,
        related_name="in_app_notifications",
    )
    event_type = models.CharField(
        max_length=32,
        choices=EventType.choices,
    )
    title = models.CharField(max_length=200)
    message = models.TextField()
    action_url = models.CharField(max_length=500)
    idempotency_key = models.CharField(max_length=128, unique=True)
    read_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(
                fields=["recipient", "read_at", "created_at"],
                name="inapp_recipient_read_idx",
            ),
        ]

    def __str__(self):
        return f"In-app notification #{self.pk} ({self.event_type})"


class Announcement(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        QUEUED = "queued", "Queued"
        SENDING = "sending", "Sending"
        COMPLETED = "completed", "Completed"
        COMPLETED_WITH_ERRORS = "completed_with_errors", "Completed with errors"
        CANCELLED = "cancelled", "Cancelled"

    text = models.TextField()
    translations = models.JSONField(default=dict, blank=True)
    created_by_telegram_id = models.BigIntegerField()
    created_by_username = models.CharField(max_length=255, blank=True)
    status = models.CharField(
        max_length=32,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    total_recipients = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    queued_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"Announcement #{self.pk} ({self.status})"


class AnnouncementDelivery(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        RETRYING = "retrying", "Retrying"
        SENT = "sent", "Sent"
        FAILED = "failed", "Failed"
        SKIPPED = "skipped", "Skipped"

    announcement = models.ForeignKey(
        Announcement,
        on_delete=models.CASCADE,
        related_name="deliveries",
    )
    recipient = models.ForeignKey(
        TelegramBotUser,
        on_delete=models.PROTECT,
        related_name="announcement_deliveries",
    )
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.PENDING,
    )
    attempt_count = models.PositiveSmallIntegerField(default=0)
    next_attempt_at = models.DateTimeField(default=timezone.now, null=True, blank=True)
    last_attempt_at = models.DateTimeField(null=True, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    last_error_code = models.CharField(max_length=64, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["next_attempt_at", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["announcement", "recipient"],
                name="unique_announcement_recipient",
            ),
        ]
        indexes = [
            models.Index(fields=["status", "next_attempt_at"]),
        ]

    def __str__(self):
        return f"Announcement delivery #{self.pk} ({self.status})"
