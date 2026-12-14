from django.conf import settings
from django.db import migrations


def enforce_single_superuser(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return

    owner_id = settings.PLATFORM_OWNER_USER_ID
    with schema_editor.connection.cursor() as cursor:
        cursor.execute(
            "SELECT id FROM auth_user WHERE is_superuser = TRUE ORDER BY id"
        )
        superuser_ids = [row[0] for row in cursor.fetchall()]
    if superuser_ids != [owner_id]:
        raise RuntimeError(
            "Database must contain exactly one superuser with "
            "PLATFORM_OWNER_USER_ID before applying Owner enforcement."
        )

    schema_editor.execute(
        f"""
        CREATE OR REPLACE FUNCTION targethr_enforce_single_superuser()
        RETURNS trigger AS $$
        BEGIN
            IF NEW.is_superuser AND NEW.id <> {owner_id} THEN
                RAISE EXCEPTION 'Only the configured Platform Owner may be superuser';
            END IF;
            IF TG_OP = 'UPDATE' AND NEW.id = {owner_id} THEN
                IF NEW.username IS DISTINCT FROM OLD.username
                   OR NEW.is_staff IS DISTINCT FROM OLD.is_staff
                   OR NEW.is_active IS DISTINCT FROM OLD.is_active
                   OR NEW.is_superuser IS DISTINCT FROM OLD.is_superuser THEN
                    RAISE EXCEPTION 'Configured Platform Owner identity is protected';
                END IF;
            END IF;
            IF TG_OP = 'UPDATE' AND OLD.id = {owner_id}
               AND NEW.id IS DISTINCT FROM OLD.id THEN
                RAISE EXCEPTION 'Configured Platform Owner identity is protected';
            END IF;
            IF TG_OP = 'UPDATE' AND NEW.id = {owner_id}
               AND OLD.id <> {owner_id} THEN
                RAISE EXCEPTION 'Configured Platform Owner identity is protected';
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    schema_editor.execute(
        """
        DROP TRIGGER IF EXISTS targethr_enforce_single_superuser
        ON auth_user;
        CREATE TRIGGER targethr_enforce_single_superuser
        BEFORE INSERT OR UPDATE OF id, username, is_staff, is_active, is_superuser
        ON auth_user
        FOR EACH ROW
        EXECUTE FUNCTION targethr_enforce_single_superuser();
        """
    )
    schema_editor.execute(
        f"""
        CREATE OR REPLACE FUNCTION targethr_prevent_owner_delete()
        RETURNS trigger AS $$
        BEGIN
            IF OLD.id = {owner_id} THEN
                RAISE EXCEPTION 'Configured Platform Owner cannot be deleted';
            END IF;
            RETURN OLD;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    schema_editor.execute(
        """
        DROP TRIGGER IF EXISTS targethr_prevent_owner_delete
        ON auth_user;
        CREATE TRIGGER targethr_prevent_owner_delete
        BEFORE DELETE ON auth_user
        FOR EACH ROW
        EXECUTE FUNCTION targethr_prevent_owner_delete();
        """
    )


def remove_owner_enforcement(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return
    schema_editor.execute(
        "DROP TRIGGER IF EXISTS targethr_enforce_single_superuser ON auth_user;"
    )
    schema_editor.execute(
        "DROP TRIGGER IF EXISTS targethr_prevent_owner_delete ON auth_user;"
    )
    schema_editor.execute(
        "DROP FUNCTION IF EXISTS targethr_enforce_single_superuser();"
    )
    schema_editor.execute(
        "DROP FUNCTION IF EXISTS targethr_prevent_owner_delete();"
    )


class Migration(migrations.Migration):
    dependencies = [
        ("auth", "0012_alter_user_first_name_max_length"),
    ]

    operations = [
        migrations.RunPython(
            enforce_single_superuser,
            remove_owner_enforcement,
        ),
    ]
