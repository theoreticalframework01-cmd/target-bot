from django.core.management import call_command
from django.db import connections
from django.test.runner import DiscoverRunner
from django.utils import timezone


class PostgreSQLOwnerTestRunner(DiscoverRunner):
    """Create an isolated test Owner before Owner-enforcement migrations run."""

    def setup_databases(self, **kwargs):
        from django.conf import settings

        if not getattr(settings, "ISOLATED_POSTGRES_OWNER_TESTS", False):
            return super().setup_databases(**kwargs)

        old_names = []
        for alias in kwargs.get("aliases") or connections:
            connection = connections[alias]
            if connection.vendor != "postgresql":
                continue

            test_database_name = connection.creation._create_test_db(
                verbosity=self.verbosity,
                autoclobber=True,
                keepdb=False,
            )
            old_names.append((connection, test_database_name, True))
            settings.DATABASES[alias]["NAME"] = test_database_name
            connection.settings_dict["NAME"] = test_database_name
            connection.close()

            call_command(
                "migrate",
                "auth",
                "0012_alter_user_first_name_max_length",
                verbosity=max(self.verbosity - 1, 0),
                interactive=False,
                database=alias,
            )
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT id FROM auth_user WHERE id = %s",
                    [settings.PLATFORM_OWNER_USER_ID],
                )
                if cursor.fetchone() is None:
                    cursor.execute(
                        """
                        INSERT INTO auth_user (
                            id, password, last_login, is_superuser, username,
                            first_name, last_name, email, is_staff, is_active,
                            date_joined
                        )
                        VALUES (
                            %s, %s, NULL, TRUE, %s,
                            %s, %s, %s, TRUE, TRUE, %s
                        )
                        """,
                        [
                            settings.PLATFORM_OWNER_USER_ID,
                            "!",
                            "platform-owner-test",
                            "",
                            "",
                            "owner@example.invalid",
                            timezone.now(),
                        ],
                    )

            call_command(
                "migrate",
                verbosity=max(self.verbosity - 1, 0),
                interactive=False,
                database=alias,
                run_syncdb=True,
            )

        if kwargs.get("serialized_aliases"):
            for alias in kwargs["serialized_aliases"]:
                connection = connections[alias]
                connection._test_serialized_contents = connection.creation.serialize_db_to_string()

        return old_names

    def teardown_databases(self, old_config, **kwargs):
        for connection, old_name, destroy in old_config:
            if connection.vendor != "postgresql" or not destroy:
                continue
            connection.close()
            with connection._nodb_cursor() as cursor:
                cursor.execute(
                    """
                    SELECT pg_terminate_backend(pid)
                    FROM pg_stat_activity
                    WHERE datname = %s
                      AND pid <> pg_backend_pid()
                    """,
                    [old_name],
                )
        super().teardown_databases(old_config, **kwargs)
