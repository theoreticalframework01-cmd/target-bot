import io
import json
import os
from pathlib import Path
import subprocess
import sys
import urllib.error
from unittest.mock import MagicMock, patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase
from django.urls import reverse

from apps.applications.models import Applicant, Application, ApplicationAnswer
from apps.vacancies.models import Vacancy, VacancyCategory
from bot.app.handlers.hr_admin import (
    configured_admin_ids,
    configured_super_admin_ids,
)


User = get_user_model()
BOT_TOKEN_FOR_TEST = "test-token-not-a-real-credential"


class CertificateDownloadSecurityTests(TestCase):
    def setUp(self):
        category = VacancyCategory.objects.create(
            name="Security test roles",
            slug="security-test-roles",
        )
        vacancy = Vacancy.objects.create(
            title="Security test role",
            slug="security-test-role",
            category=category,
        )
        applicant = Applicant.objects.create(telegram_user_id=800100)
        application = Application.objects.create(
            applicant=applicant,
            vacancy=vacancy,
            status=Application.Status.SUBMITTED,
        )
        self.file_id = "stored-certificate-file-id"
        ApplicationAnswer.objects.create(
            application=application,
            question_key="general:certificate_files",
            question_text="Certificates",
            question_type="certificate_files",
            answer_data=[{"file_id": self.file_id, "name": "certificate.pdf"}],
        )
        self.application = application
        self.url = reverse(
            "application-certificate-download",
            args=(application.pk, self.file_id),
        )
        self.admin = User.objects.create_user(
            username="certificate-admin",
            email="certificate-admin@example.invalid",
            password="test-password",
            is_staff=True,
        )
        self.admin.user_permissions.add(
            Permission.objects.get(
                content_type__app_label="applications",
                codename="view_application",
            )
        )
        application.assigned_hr = self.admin
        application.save(update_fields=["assigned_hr"])

    def test_certificate_download_streams_without_exposing_token(self):
        telegram_response = MagicMock()
        telegram_response.__enter__.return_value.read.return_value = json.dumps(
            {
                "ok": True,
                "result": {
                    "file_path": "documents/certificate.pdf",
                    "file_size": len(b"private certificate contents"),
                },
            }
        ).encode()
        file_bytes = b"private certificate contents"
        file_response = io.BytesIO(file_bytes)

        self.client.force_login(self.admin)
        with patch.dict(os.environ, {"BOT_TOKEN": BOT_TOKEN_FOR_TEST}), patch(
            "config.admin_views.urllib.request.urlopen",
            side_effect=[telegram_response, file_response],
        ) as urlopen:
            response = self.client.get(self.url)
            body = b"".join(response.streaming_content)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(body, file_bytes)
        self.assertEqual(response["Content-Type"], "application/octet-stream")
        self.assertIn("private", response["Cache-Control"])
        self.assertIn("no-store", response["Cache-Control"])
        self.assertIn("attachment;", response["Content-Disposition"])
        self.assertNotIn(BOT_TOKEN_FOR_TEST, body.decode(errors="ignore"))
        self.assertNotIn(BOT_TOKEN_FOR_TEST, response.get("Location", ""))
        self.assertNotIn(
            BOT_TOKEN_FOR_TEST,
            " ".join(str(value) for value in response.headers.values()),
        )
        self.assertEqual(urlopen.call_count, 2)
        self.assertIn(BOT_TOKEN_FOR_TEST, urlopen.call_args_list[0].args[0])
        self.assertIn(BOT_TOKEN_FOR_TEST, urlopen.call_args_list[1].args[0])

    def test_certificate_download_rejects_anonymous_and_unauthorized_staff(self):
        anonymous_response = self.client.get(self.url)
        self.assertEqual(anonymous_response.status_code, 302)
        self.assertIn("/admin/login/", anonymous_response["Location"])

        staff_user = User.objects.create_user(
            username="unprivileged-staff",
            password="test-password",
            is_staff=True,
        )
        self.client.force_login(staff_user)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 403)

    def test_unknown_stored_file_id_is_not_forwarded_to_telegram(self):
        self.client.force_login(self.admin)
        with patch("config.admin_views.urllib.request.urlopen") as urlopen:
            response = self.client.get(
                reverse(
                    "application-certificate-download",
                    args=(self.application.pk, "not-an-attached-file"),
                )
            )

        self.assertEqual(response.status_code, 404)
        urlopen.assert_not_called()

    def test_telegram_invalid_file_id_returns_not_found(self):
        telegram_response = MagicMock()
        telegram_response.__enter__.return_value.read.return_value = json.dumps(
            {"ok": False, "description": "invalid file"}
        ).encode()
        self.client.force_login(self.admin)

        with patch.dict(os.environ, {"BOT_TOKEN": BOT_TOKEN_FOR_TEST}), patch(
            "config.admin_views.urllib.request.urlopen",
            return_value=telegram_response,
        ):
            response = self.client.get(self.url)

        self.assertEqual(response.status_code, 404)
        self.assertNotIn(BOT_TOKEN_FOR_TEST.encode(), response.content)

    def test_telegram_http_400_for_invalid_file_id_returns_not_found(self):
        error = urllib.error.HTTPError(
            "https://api.telegram.org/",
            400,
            "Bad Request",
            {},
            io.BytesIO(b"invalid file"),
        )
        self.client.force_login(self.admin)

        with patch.dict(os.environ, {"BOT_TOKEN": BOT_TOKEN_FOR_TEST}), patch(
            "config.admin_views.urllib.request.urlopen",
            side_effect=error,
        ):
            response = self.client.get(self.url)

        self.assertEqual(response.status_code, 404)
        self.assertNotIn(BOT_TOKEN_FOR_TEST.encode(), response.content)

    def test_telegram_api_failures_return_generic_gateway_error(self):
        self.client.force_login(self.admin)
        with patch.dict(os.environ, {"BOT_TOKEN": BOT_TOKEN_FOR_TEST}), patch(
            "config.admin_views.urllib.request.urlopen",
            side_effect=urllib.error.URLError("upstream unavailable"),
        ):
            response = self.client.get(self.url)

        self.assertEqual(response.status_code, 502)
        self.assertNotIn(BOT_TOKEN_FOR_TEST.encode(), response.content)
        self.assertNotIn(b"upstream unavailable", response.content)

    def test_telegram_file_download_failure_returns_generic_gateway_error(self):
        telegram_response = MagicMock()
        telegram_response.__enter__.return_value.read.return_value = json.dumps(
            {"ok": True, "result": {"file_path": "documents/certificate.pdf"}}
        ).encode()
        self.client.force_login(self.admin)

        with patch.dict(os.environ, {"BOT_TOKEN": BOT_TOKEN_FOR_TEST}), patch(
            "config.admin_views.urllib.request.urlopen",
            side_effect=[
                telegram_response,
                urllib.error.URLError("upstream download unavailable"),
            ],
        ):
            response = self.client.get(self.url)

        self.assertEqual(response.status_code, 502)
        self.assertNotIn(BOT_TOKEN_FOR_TEST.encode(), response.content)
        self.assertNotIn(b"upstream download unavailable", response.content)

    def test_missing_bot_token_returns_service_unavailable(self):
        self.client.force_login(self.admin)
        with patch.dict(os.environ, {"BOT_TOKEN": ""}), patch(
            "config.admin_views.urllib.request.urlopen"
        ) as urlopen:
            response = self.client.get(self.url)

        self.assertEqual(response.status_code, 503)
        urlopen.assert_not_called()


class TelegramAdminConfigurationTests(TestCase):
    def test_process_environment_takes_precedence_over_dotenv(self):
        with patch.dict(
            os.environ,
            {"ADMIN_IDS": "100,200", "SUPER_ADMIN_IDS": "200"},
            clear=True,
        ), patch(
            "dotenv.dotenv_values",
            return_value={"ADMIN_IDS": "1", "SUPER_ADMIN_IDS": "1"},
        ) as dotenv_values:
            self.assertEqual(configured_admin_ids(), {100, 200})
            self.assertEqual(configured_super_admin_ids(), {200})

        dotenv_values.assert_not_called()

    def test_super_admins_require_explicit_configuration(self):
        with patch.dict(os.environ, {"ADMIN_IDS": "100,200"}, clear=True), patch(
            "dotenv.dotenv_values",
            return_value={"ADMIN_IDS": "100,200"},
        ):
            self.assertEqual(configured_admin_ids(), {100, 200})
            self.assertEqual(configured_super_admin_ids(), set())

    def _load_project_settings(self, environment):
        project_root = Path(__file__).resolve().parents[1]
        backend_root = project_root / "backend"
        child_environment = os.environ.copy()
        child_environment.update(environment)
        if environment.get("DJANGO_ENV") == "production":
            test_database_values = {
                "POSTGRES_DB": "security_test_db",
                "POSTGRES_USER": "security_test_user",
                "POSTGRES_PASSWORD": "security_test_password",
                "POSTGRES_HOST": "127.0.0.1",
            }
            for name, value in test_database_values.items():
                if name not in environment and not child_environment.get(name, "").strip():
                    child_environment[name] = value
        child_environment["PYTHONPATH"] = os.pathsep.join(
            filter(
                None,
                (str(backend_root), child_environment.get("PYTHONPATH", "")),
            )
        )
        script = (
            "import json, os; import config.settings as s; "
            "print(json.dumps({"
            "'debug': s.DEBUG, "
            "'redirect': s.SECURE_SSL_REDIRECT, "
            "'hsts': s.SECURE_HSTS_SECONDS, "
            "'session_cookie_secure': s.SESSION_COOKIE_SECURE, "
            "'csrf_cookie_secure': s.CSRF_COOKIE_SECURE, "
            "'proxy_ssl_header': getattr(s, 'SECURE_PROXY_SSL_HEADER', None), "
            "'csrf_trusted_origins': s.CSRF_TRUSTED_ORIGINS, "
            "'db_name': s.DATABASES['default']['NAME'], "
            "'db_user': s.DATABASES['default']['USER'], "
            "'db_host': s.DATABASES['default']['HOST'], "
            "'db_port': s.DATABASES['default']['PORT'], "
            "'db_password_preserved': "
            "s.DATABASES['default']['PASSWORD'] == os.environ.get('POSTGRES_PASSWORD', '')"
            "}))"
        )
        return subprocess.run(
            [sys.executable, "-c", script],
            cwd=project_root,
            env=child_environment,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_production_settings_enforce_https_and_secure_cookies(self):
        result = self._load_project_settings(
            {
                "DJANGO_ENV": "production",
                "DJANGO_DEBUG": "False",
                "DJANGO_SECRET_KEY": "test-settings-key",
                "DJANGO_ALLOWED_HOSTS": "hr.example.invalid",
                "DJANGO_HSTS_SECONDS": "31536000",
                "PLATFORM_OWNER_USER_ID": "1",
            }
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        settings = json.loads(result.stdout)
        self.assertFalse(settings["debug"])
        self.assertTrue(settings["redirect"])
        self.assertEqual(settings["hsts"], 31536000)
        self.assertTrue(settings["session_cookie_secure"])
        self.assertTrue(settings["csrf_cookie_secure"])
        self.assertEqual(
            settings["proxy_ssl_header"],
            ["HTTP_X_FORWARDED_PROTO", "https"],
        )
        self.assertEqual(settings["csrf_trusted_origins"], [])

    def test_database_settings_trim_connection_fields_but_preserve_password(self):
        result = self._load_project_settings(
            {
                "DJANGO_ENV": "production",
                "DJANGO_DEBUG": "False",
                "DJANGO_SECRET_KEY": "test-settings-key",
                "DJANGO_ALLOWED_HOSTS": "hr.example.invalid",
                "PLATFORM_OWNER_USER_ID": "1",
                "POSTGRES_DB": " \t railway  ",
                "POSTGRES_USER": "\t postgres ",
                "POSTGRES_PASSWORD": "  exact-test-secret \t",
                "POSTGRES_HOST": " \tpostgres.railway.internal ",
                "POSTGRES_PORT": "\t5432 \t",
            }
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        settings = json.loads(result.stdout)
        self.assertEqual(settings["db_name"], "railway")
        self.assertEqual(settings["db_user"], "postgres")
        self.assertEqual(settings["db_host"], "postgres.railway.internal")
        self.assertEqual(settings["db_port"], "5432")
        self.assertTrue(settings["db_password_preserved"])

    def test_production_rejects_debug_enabled(self):
        result = self._load_project_settings(
            {
                "DJANGO_ENV": "production",
                "DJANGO_DEBUG": "True",
                "DJANGO_SECRET_KEY": "test-settings-key",
                "DJANGO_ALLOWED_HOSTS": "hr.example.invalid",
                "PLATFORM_OWNER_USER_ID": "1",
            }
        )

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("DJANGO_DEBUG must be False", result.stderr)

    def test_development_does_not_enable_production_security(self):
        result = self._load_project_settings(
            {
                "DJANGO_ENV": "development",
                "DJANGO_DEBUG": "True",
                "DJANGO_SECRET_KEY": "test-settings-key",
                "DJANGO_ALLOWED_HOSTS": "localhost",
            }
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        settings = json.loads(result.stdout)
        self.assertTrue(settings["debug"])
        self.assertFalse(settings["redirect"])
        self.assertEqual(settings["hsts"], 0)
        self.assertFalse(settings["session_cookie_secure"])
        self.assertFalse(settings["csrf_cookie_secure"])
        self.assertEqual(
            settings["csrf_trusted_origins"],
            [
                "http://localhost:5173",
                "http://127.0.0.1:5173",
            ],
        )

    def test_development_accepts_environment_trusted_origins(self):
        result = self._load_project_settings(
            {
                "DJANGO_ENV": "development",
                "DJANGO_DEBUG": "True",
                "DJANGO_SECRET_KEY": "test-settings-key",
                "DJANGO_ALLOWED_HOSTS": "localhost",
                "CSRF_TRUSTED_ORIGINS": "http://localhost:3000,http://127.0.0.1:3000",
            }
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        settings = json.loads(result.stdout)
        self.assertEqual(
            settings["csrf_trusted_origins"],
            [
                "http://localhost:5173",
                "http://127.0.0.1:5173",
                "http://localhost:3000",
                "http://127.0.0.1:3000",
            ],
        )

    def test_wildcard_csrf_trusted_origin_is_rejected(self):
        result = self._load_project_settings(
            {
                "DJANGO_ENV": "development",
                "DJANGO_DEBUG": "True",
                "DJANGO_SECRET_KEY": "test-settings-key",
                "DJANGO_ALLOWED_HOSTS": "localhost",
                "CSRF_TRUSTED_ORIGINS": "*",
            }
        )

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("wildcard origins", result.stderr)

    def test_production_requires_allowed_hosts(self):
        result = self._load_project_settings(
            {
                "DJANGO_ENV": "production",
                "DJANGO_DEBUG": "False",
                "DJANGO_SECRET_KEY": "test-settings-key",
                "DJANGO_ALLOWED_HOSTS": "",
                "PLATFORM_OWNER_USER_ID": "1",
            }
        )

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("DJANGO_ALLOWED_HOSTS", result.stderr)

    def test_production_requires_platform_owner_user_id(self):
        result = self._load_project_settings(
            {
                "DJANGO_ENV": "production",
                "DJANGO_DEBUG": "False",
                "DJANGO_SECRET_KEY": "test-settings-key",
                "DJANGO_ALLOWED_HOSTS": "hr.example.invalid",
                "PLATFORM_OWNER_USER_ID": "",
            }
        )

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("PLATFORM_OWNER_USER_ID", result.stderr)

    def test_production_requires_postgres_connection_settings(self):
        result = self._load_project_settings(
            {
                "DJANGO_ENV": "production",
                "DJANGO_DEBUG": "False",
                "DJANGO_SECRET_KEY": "test-settings-key",
                "DJANGO_ALLOWED_HOSTS": "hr.example.invalid",
                "PLATFORM_OWNER_USER_ID": "1",
                "POSTGRES_DB": "",
                "POSTGRES_USER": "",
                "POSTGRES_PASSWORD": "",
                "POSTGRES_HOST": "",
            }
        )

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("POSTGRES_DB", result.stderr)
        self.assertIn("POSTGRES_PASSWORD", result.stderr)
