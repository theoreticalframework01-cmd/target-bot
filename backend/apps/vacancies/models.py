from django.db import models
from django.conf import settings


class VacancyCategory(models.Model):
    name = models.CharField(max_length=120, unique=True)
    slug = models.SlugField(max_length=120, unique=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "vacancy category"
        verbose_name_plural = "vacancy categories"

    def __str__(self):
        return self.name


class Vacancy(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        INACTIVE = "inactive", "Inactive"
        CLOSED = "closed", "Closed"

    slug = models.SlugField(max_length=180, unique=True)
    title = models.CharField(max_length=200)
    translations = models.JSONField(default=dict, blank=True)
    category = models.ForeignKey(
        VacancyCategory,
        on_delete=models.PROTECT,
        related_name="vacancies",
    )
    branch = models.ForeignKey(
        "organization.Branch",
        on_delete=models.PROTECT,
        related_name="vacancies",
        null=True,
        blank=True,
    )
    department = models.ForeignKey(
        "organization.Department",
        on_delete=models.SET_NULL,
        related_name="vacancies",
        null=True,
        blank=True,
    )
    requirements = models.TextField(blank=True)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ACTIVE)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_vacancies",
        null=True,
        blank=True,
        editable=False,
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="updated_vacancies",
        null=True,
        blank=True,
        editable=False,
    )
    deleted_at = models.DateTimeField(null=True, blank=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["title"]
        verbose_name = "vacancy"
        verbose_name_plural = "vacancies"

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        if self.status == self.Status.ACTIVE:
            self.is_active = True
        elif self.status in {self.Status.INACTIVE, self.Status.CLOSED}:
            self.is_active = False
        super().save(*args, **kwargs)


class VacancyQuestion(models.Model):
    class QuestionType(models.TextChoices):
        SHORT_TEXT = "short_text", "Short text"
        LONG_TEXT = "long_text", "Long text"
        NUMBER = "number", "Number"
        YES_NO = "yes_no", "Yes/No"
        SINGLE_CHOICE = "single_choice", "Single choice"
        MULTIPLE_CHOICE = "multiple_choice", "Multiple choice"
        DATE = "date", "Date"
        PHONE = "phone", "Phone number"
        FILE = "file", "File upload"
        PHOTO = "photo", "Photo"
        VIDEO = "video", "Video"
        URL = "url", "URL/link"
        CERTIFICATE_FILES = "certificate_files", "Certificate files"
        DOCUMENT = "document", "Supporting document"

    vacancy = models.ForeignKey(
        Vacancy,
        on_delete=models.CASCADE,
        related_name="questions",
    )
    text = models.CharField(max_length=500)
    question_type = models.CharField(
        max_length=20,
        choices=QuestionType.choices,
        default=QuestionType.SHORT_TEXT,
    )
    options = models.JSONField(default=list, blank=True)
    translations = models.JSONField(default=dict, blank=True)
    position = models.PositiveIntegerField(
        default=27,
        help_text="1-based position in the complete candidate questionnaire.",
    )
    is_required = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)
    department = models.ForeignKey(
        "organization.Department",
        on_delete=models.CASCADE,
        related_name="vacancy_questions",
        null=True,
        blank=True,
        help_text="Optional department restriction.",
    )
    positions = models.ManyToManyField(
        "vacancies.Vacancy",
        related_name="targeted_questions",
        blank=True,
        help_text="Optional positions that receive this question.",
    )
    condition = models.JSONField(
        default=dict,
        blank=True,
        help_text='Optional condition, e.g. {"question_key":"talent:department","operator":"equals","value":"IT"}',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["position", "id"]
        verbose_name = "vacancy question"
        verbose_name_plural = "vacancy questions"

    def __str__(self):
        return f"{self.vacancy}: {self.text}"
