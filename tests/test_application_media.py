import io
import json
import os
import stat
import tempfile
import zipfile
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from asgiref.sync import async_to_sync

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.contrib import admin
from django.core.files.storage import FileSystemStorage
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.applications.media_storage import (
    MediaStorageError,
    MediaValidationError,
    persist_application_media,
    read_application_media,
)
from apps.applications.models import (
    Applicant,
    Application,
    ApplicationAnswer,
    ApplicationMedia,
)
from apps.applications.admin import ApplicationAdmin
from apps.vacancies.models import Vacancy, VacancyCategory
from bot.app.services.application_media import (
    TelegramMediaDownloadError,
    store_telegram_media,
)


JPEG = b"\xff\xd8\xff\xe0private-jpeg"
PNG = b"\x89PNG\r\n\x1a\nprivate-png"
PDF = b"%PDF-1.7\nprivate-pdf"
MP4 = b"\x00\x00\x00\x18ftypisomprivate-video"


def docx_bytes():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("[Content_Types].xml", "<Types/>")
        archive.writestr("word/document.xml", "<document/>")
    return buffer.getvalue()


@override_settings(APPLICATION_MEDIA_MAX_BYTES=1024 * 1024)
class ApplicationMediaTests(TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.storage_settings = override_settings(
            STORAGES={
                "default": {
                    "BACKEND": "django.core.files.storage.FileSystemStorage",
                    "OPTIONS": {"location": self.temp_dir.name},
                },
                "staticfiles": {
                    "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
                },
            }
        )
        self.storage_settings.enable()
        category = VacancyCategory.objects.create(name="Media roles", slug="media-roles")
        vacancy = Vacancy.objects.create(
            title="Media test role",
            slug="media-test-role",
            category=category,
        )
        applicant = Applicant.objects.create(telegram_user_id=800201)
        self.application = Application.objects.create(
            applicant=applicant,
            vacancy=vacancy,
            question_snapshot=[
                {
                    "key": "general:photo",
                    "type": "photo",
                    "section": "general",
                    "text": "Photo",
                    "position": 0,
                    "required": True,
                }
            ],
        )

    def tearDown(self):
        self.storage_settings.disable()
        self.temp_dir.cleanup()

    def _question(self, question_type, key="general:media"):
        return {
            "key": key,
            "type": question_type,
            "section": "general",
            "text": "Attachment",
            "position": 0,
            "required": True,
        }

    def _create_application(self, question):
        category = VacancyCategory.objects.first()
        vacancy = Vacancy.objects.first()
        applicant = Applicant.objects.create(
            telegram_user_id=800300 + Application.objects.count()
        )
        return Application.objects.create(
            applicant=applicant,
            vacancy=vacancy,
            question_snapshot=[question],
        )

    def _persist(self, application, question, content, file_id, filename, media_type):
        return persist_application_media(
            application_id=application.pk,
            telegram_user_id=application.applicant.telegram_user_id,
            question=question,
            content=content,
            telegram_file_id=file_id,
            telegram_file_unique_id=f"unique-{file_id}",
            filename=filename,
            requested_media_type=media_type,
        )

    def test_supported_photo_video_note_documents_and_certificates_are_stored(self):
        uploads = [
            ("photo", "photo", "photo.jpg", JPEG, "photo"),
            ("video", "video", "intro.mp4", MP4, "video"),
            ("video", "video_note", "circle.mp4", MP4, "video_note"),
            ("file", "document", "resume.docx", docx_bytes(), "document"),
            ("certificate_files", "image", "certificate.png", PNG, "image"),
            ("certificate_files", "pdf", "certificate.pdf", PDF, "pdf"),
        ]

        for index, (question_type, media_type, filename, content, key) in enumerate(uploads):
            with self.subTest(question_type=question_type, media_type=media_type):
                question = self._question(question_type, key=f"general:media_{index}")
                application = self._create_application(question)
                media, duplicate = self._persist(
                    application,
                    question,
                    content,
                    f"telegram-file-{index}",
                    filename,
                    media_type,
                )
                self.assertFalse(duplicate)
                self.assertEqual(media.media_type, media_type if media_type != "document" else "document")
                stored = FileSystemStorage(location=self.temp_dir.name).open(media.storage_key, "rb")
                with stored:
                    self.assertEqual(stored.read(), content)
                self.assertEqual(
                    stat.S_IMODE(os.stat(os.path.join(self.temp_dir.name, media.storage_key)).st_mode),
                    0o600,
                )
                self.assertEqual(media.file_size, len(content))
                self.assertEqual(len(media.sha256), 64)

    def test_upload_is_idempotent_and_preserves_telegram_reference(self):
        question = self._question("photo", key="general:photo")
        first, was_duplicate = self._persist(
            self.application,
            question,
            JPEG,
            "same-file-id",
            "candidate.jpg",
            "photo",
        )
        second, was_duplicate_again = self._persist(
            self.application,
            question,
            JPEG,
            "same-file-id",
            "candidate.jpg",
            "photo",
        )

        self.assertFalse(was_duplicate)
        self.assertTrue(was_duplicate_again)
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(ApplicationMedia.objects.filter(application=self.application).count(), 1)
        answer = ApplicationAnswer.objects.get(application=self.application)
        self.assertEqual(answer.answer_data["file_id"], "same-file-id")
        self.assertEqual(answer.answer_data["media_id"], first.pk)

    def test_same_telegram_file_unique_id_is_not_stored_twice(self):
        question = self._question("photo", key="general:photo")
        first, _ = self._persist(
            self.application,
            question,
            JPEG,
            "telegram-id-one",
            "candidate.jpg",
            "photo",
        )
        second, duplicate = persist_application_media(
            application_id=self.application.pk,
            telegram_user_id=self.application.applicant.telegram_user_id,
            question=question,
            content=JPEG,
            telegram_file_id="telegram-id-two",
            telegram_file_unique_id="unique-telegram-id-one",
            filename="candidate.jpg",
            requested_media_type="photo",
        )
        self.assertTrue(duplicate)
        self.assertEqual(second.pk, first.pk)
        self.assertEqual(ApplicationMedia.objects.filter(application=self.application).count(), 1)

    def test_invalid_content_and_oversized_content_are_rejected(self):
        with self.assertRaises(MediaValidationError):
            self._persist(
                self.application,
                self._question("photo", key="general:photo"),
                b"not-an-image",
                "bad-type",
                "candidate.jpg",
                "photo",
            )

        with override_settings(APPLICATION_MEDIA_MAX_BYTES=8):
            with self.assertRaises(MediaValidationError):
                self._persist(
                    self.application,
                    self._question("photo", key="general:photo"),
                    JPEG,
                    "too-large",
                    "candidate.jpg",
                    "photo",
                )
        self.assertEqual(ApplicationMedia.objects.count(), 0)

    def test_interrupted_storage_write_does_not_create_media_metadata(self):
        with patch(
            "apps.applications.media_storage.default_storage.save",
            side_effect=OSError("test storage unavailable"),
        ):
            with self.assertRaises(MediaStorageError):
                self._persist(
                    self.application,
                    self._question("photo", key="general:photo"),
                    JPEG,
                    "interrupted-upload",
                    "candidate.jpg",
                    "photo",
                )
        self.assertEqual(ApplicationMedia.objects.count(), 0)
        self.assertFalse(ApplicationAnswer.objects.exists())

    def test_interrupted_telegram_download_does_not_persist_partial_content(self):
        class InterruptedBot:
            async def get_file(self, file_id):
                return SimpleNamespace(
                    file_path="uploads/photo.jpg",
                    file_size=len(JPEG),
                    file_unique_id="interrupted-unique",
                )

            async def download_file(self, file_path, destination):
                destination.write(JPEG[:4])
                raise OSError("test interrupted download")

        with self.assertRaises(TelegramMediaDownloadError):
            async_to_sync(store_telegram_media)(
                InterruptedBot(),
                application_id=self.application.pk,
                telegram_user_id=self.application.applicant.telegram_user_id,
                question=self._question("photo", key="general:photo"),
                file_id="interrupted-file",
                file_unique_id="interrupted-unique",
                filename="candidate.jpg",
                requested_media_type="photo",
            )
        self.assertEqual(ApplicationMedia.objects.count(), 0)
        self.assertEqual(self.application.answers.count(), 0)

    def test_storage_key_is_random_and_filename_is_not_used_as_a_path(self):
        question = self._question("photo", key="general:photo")
        first, _ = self._persist(
            self.application,
            question,
            JPEG,
            "file-one",
            "../../private/candidate.jpg",
            "photo",
        )
        self.assertEqual(first.original_filename, "candidate.jpg")
        self.assertTrue(first.storage_key.startswith(f"applications/{self.application.pk}/"))
        self.assertNotIn("candidate", first.storage_key)
        self.assertNotIn("..", first.storage_key)

    def test_restart_style_storage_reopen_and_admin_view_authorization(self):
        question = self._question("photo", key="general:photo")
        media, _ = self._persist(
            self.application,
            question,
            JPEG,
            "persistent-file",
            "portrait.jpg",
            "photo",
        )

        reopened = FileSystemStorage(location=self.temp_dir.name).open(media.storage_key, "rb")
        with reopened:
            self.assertEqual(reopened.read(), JPEG)
        self.application.status = Application.Status.SUBMITTED
        self.application.save(update_fields=["status"])

        url = reverse("application-media", args=(self.application.pk, media.pk))
        self.assertEqual(self.client.get(url).status_code, 302)
        User = get_user_model()
        staff = User.objects.create_user(username="media-staff", password="test", is_staff=True)
        self.client.force_login(staff)
        self.assertEqual(self.client.get(url).status_code, 403)

        staff.user_permissions.add(
            Permission.objects.get(
                content_type__app_label="applications",
                codename="view_application",
            )
        )
        self.application.assigned_hr = staff
        self.application.save(update_fields=["assigned_hr"])
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(b"".join(response.streaming_content), JPEG)
        self.assertTrue(response["Content-Disposition"].startswith("inline;"))
        self.assertIn("private", response["Cache-Control"])
        self.assertIn("no-store", response["Cache-Control"])

    def test_attachment_cannot_be_requested_through_another_application(self):
        question = self._question("photo", key="general:photo")
        media, _ = self._persist(
            self.application,
            question,
            JPEG,
            "private-file",
            "portrait.jpg",
            "photo",
        )
        other = self._create_application(question)
        staff = get_user_model().objects.create_user(
            username="media-owner",
            password="test",
            is_staff=True,
        )
        staff.user_permissions.add(
            Permission.objects.get(
                content_type__app_label="applications",
                codename="view_application",
            )
        )
        self.application.assigned_hr = staff
        self.application.save(update_fields=["assigned_hr"])
        self.client.force_login(staff)

        response = self.client.get(
            reverse("application-media", args=(other.pk, media.pk))
        )
        self.assertEqual(response.status_code, 404)

    def test_missing_storage_object_returns_not_found(self):
        question = self._question("photo", key="general:photo")
        media, _ = self._persist(
            self.application,
            question,
            JPEG,
            "missing-file",
            "portrait.jpg",
            "photo",
        )
        FileSystemStorage(location=self.temp_dir.name).delete(media.storage_key)
        stored_media, file_object = read_application_media(media.pk, self.application.pk)
        self.assertEqual(stored_media.pk, media.pk)
        self.assertIsNone(file_object)

    def test_application_deletion_removes_storage_object_after_commit(self):
        media, _ = self._persist(
            self.application,
            self._question("photo", key="general:photo"),
            JPEG,
            "delete-with-application",
            "portrait.jpg",
            "photo",
        )
        storage = FileSystemStorage(location=self.temp_dir.name)
        self.assertTrue(storage.exists(media.storage_key))

        with self.captureOnCommitCallbacks(execute=True):
            self.application.delete()

        self.assertFalse(storage.exists(media.storage_key))

    def test_admin_lists_local_and_legacy_attachments_with_types_and_names(self):
        question = self._question("photo", key="general:photo")
        media, _ = self._persist(
            self.application,
            question,
            JPEG,
            "stored-photo",
            "portrait.jpg",
            "photo",
        )
        ApplicationAnswer.objects.create(
            application=self.application,
            question_key="general:video",
            question_text="Video",
            question_type="video",
            answer_data={"file_id": "legacy-video-id", "name": "intro.mp4"},
        )

        html = str(ApplicationAdmin(Application, admin.site).application_attachments(self.application))

        self.assertIn("Photo", html)
        self.assertIn("portrait.jpg", html)
        self.assertIn(reverse("application-media", args=(self.application.pk, media.pk)), html)
        self.assertIn("Video", html)
        self.assertIn("intro.mp4", html)
        self.assertIn(
            reverse("application-legacy-media", args=(self.application.pk, "legacy-video-id")),
            html,
        )

    def test_legacy_telegram_attachment_remains_private_and_application_bound(self):
        answer = ApplicationAnswer.objects.create(
            application=self.application,
            question_key="general:photo",
            question_text="Photo",
            question_type="photo",
            answer_data={"file_id": "legacy-photo-id"},
        )
        staff = get_user_model().objects.create_user(
            username="legacy-media-admin",
            password="test",
            is_staff=True,
        )
        staff.user_permissions.add(
            Permission.objects.get(
                content_type__app_label="applications",
                codename="view_application",
            )
        )
        self.application.assigned_hr = staff
        self.application.save(update_fields=["assigned_hr"])
        self.client.force_login(staff)
        url = reverse(
            "application-legacy-media",
            args=(self.application.pk, "legacy-photo-id"),
        )
        api_response = MagicMock()
        api_response.__enter__.return_value.read.return_value = json.dumps(
            {
                "ok": True,
                "result": {
                    "file_path": "photos/legacy.jpg",
                    "file_size": len(JPEG),
                },
            }
        ).encode()
        file_response = io.BytesIO(JPEG)

        with patch.dict(os.environ, {"BOT_TOKEN": "test-token-only"}), patch(
            "config.admin_views.urllib.request.urlopen",
            side_effect=[api_response, file_response],
        ) as urlopen:
            response = self.client.get(url)
            body = b"".join(response.streaming_content)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(body, JPEG)
        self.assertEqual(urlopen.call_count, 2)
        self.assertEqual(answer.answer_data["file_id"], "legacy-photo-id")

        other_application = self._create_application(self._question("photo", "general:photo"))
        with patch("config.admin_views.urllib.request.urlopen") as upstream:
            not_attached = self.client.get(
                reverse(
                    "application-legacy-media",
                    args=(other_application.pk, "legacy-photo-id"),
                )
            )
        self.assertEqual(not_attached.status_code, 404)
        upstream.assert_not_called()

    def test_legacy_references_are_preserved_and_backfill_is_repeatable(self):
        question = self._question("certificate_files", key="general:certificate_files")
        self.application.question_snapshot = [question]
        self.application.save(update_fields=["question_snapshot"])
        answer = ApplicationAnswer.objects.create(
            application=self.application,
            question_key=question["key"],
            question_text="Certificates",
            question_type="certificate_files",
            answer_data=[{"file_id": "old-telegram-id", "name": "old.pdf", "kind": "pdf"}],
        )
        self.application.status = Application.Status.SUBMITTED
        self.application.save(update_fields=["status"])

        copied, duplicate = persist_application_media(
            application_id=self.application.pk,
            telegram_user_id=self.application.applicant.telegram_user_id,
            question=question,
            content=PDF,
            telegram_file_id="old-telegram-id",
            telegram_file_unique_id="old-unique-id",
            filename="old.pdf",
            requested_media_type="pdf",
            allow_legacy=True,
        )
        repeated, is_duplicate = persist_application_media(
            application_id=self.application.pk,
            telegram_user_id=self.application.applicant.telegram_user_id,
            question=question,
            content=PDF,
            telegram_file_id="old-telegram-id",
            telegram_file_unique_id="old-unique-id",
            filename="old.pdf",
            requested_media_type="pdf",
            allow_legacy=True,
        )
        answer.refresh_from_db()

        self.assertFalse(duplicate)
        self.assertTrue(is_duplicate)
        self.assertEqual(copied.pk, repeated.pk)
        self.assertEqual(answer.answer_data[0]["file_id"], "old-telegram-id")
        self.assertEqual(answer.answer_data[0]["media_id"], copied.pk)

    def test_backfill_default_is_a_non_mutating_dry_run(self):
        question = self._question("photo", key="general:photo")
        self.application.question_snapshot = [question]
        self.application.save(update_fields=["question_snapshot"])
        ApplicationAnswer.objects.create(
            application=self.application,
            question_key=question["key"],
            question_text="Photo",
            question_type="photo",
            answer_data={"file_id": "legacy-photo-id"},
        )

        output = io.StringIO()
        call_command("backfill_application_media", stdout=output)

        self.assertIn("Dry run: 1 legacy attachment(s)", output.getvalue())
        self.assertEqual(ApplicationMedia.objects.count(), 0)
        self.assertEqual(
            ApplicationAnswer.objects.get(application=self.application).answer_data,
            {"file_id": "legacy-photo-id"},
        )
