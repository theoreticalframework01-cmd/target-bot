# TargetHRBot Security and Ownership Review

## Executive summary

The read-only review found no verified Critical or High findings. Two Medium issues are directly evidenced: HR candidate information can be sent in Telegram group chats, and vacancy hard deletion leaves Applicant identity records. Additional Medium risks concern global HR data scope, audit coverage, and unverified recovery controls. No fixes were implemented.

The review covered local source and documentation only. No production data, database records, media contents, or secret values were accessed. The workspace is not a Git repository, so tracked status, commit history, and commit conventions could not be verified.

## Findings

| # | Severity | File | Lines | Vulnerability | Confidence |
|---|----------|------|-------|---------------|------------|
| 1 | 🟡 MEDIUM | [hr_admin.py](bot/app/handlers/hr_admin.py) | 72-79, 447-453, 643-644, 700-750 | HR commands and callbacks authorize by sender ID but do not require a private chat; candidate details or media may be sent into a group. | 9/10 |
| 2 | 🟡 MEDIUM | [hr_admin.py](bot/app/services/hr_admin.py), [models.py](backend/apps/applications/models.py), [hr_admin.py](bot/app/handlers/hr_admin.py) | 200-215; 7-13, 33; 871-890 | Vacancy hard deletion removes applications and related data but leaves Applicant Telegram identity fields, despite the UI describing permanent deletion. | 9/10 |
| 3 | 🟡 MEDIUM | [applications.py](bot/app/services/applications.py), [hr_admin.py](bot/app/handlers/hr_admin.py) | 453-488; 48-79 | HR application access appears global rather than branch-scoped. This is a risk if branch-specific access is intended; that policy was not available to verify. | 7/10 |
| 4 | 🟡 MEDIUM | [admin.py](backend/apps/applications/admin.py), [admin_views.py](backend/config/admin_views.py), [hr_admin.py](bot/app/handlers/hr_admin.py) | 313-345, 372-432; 189-205; 871-890 | Sensitive exports, media access, and Telegram destructive actions lack complete project audit-event coverage, limiting incident investigation. | 8/10 |
| 5 | 🟡 MEDIUM | [README.md](README.md), [docker-compose.yml](docker-compose.yml) | 210-223, 269-299; 1-45 | Repository documentation says automated backup/log retention and restore procedures are not configured here; loss or deletion recovery is unverified. | 9/10 |
| 6 | 🟡 MEDIUM | [settings.py](backend/config/settings.py) | 94-116 | No project-level MFA or session-revocation workflow was found. External identity controls were not inspected. | 8/10 |
| 7 | ⚪ LOW | [pyproject.toml](pyproject.toml) | 1-17 | Package metadata has no author/license declaration; no project license or ownership/assignment record was identified. Code, branding, offer text, and external asset rights remain unverified. | 8/10 |

## Ownership and intellectual property

- `pyproject.toml` identifies the package and dependencies but provides no author or license declaration. No project `LICENSE` or ownership/assignment record was identified.
- Third-party dependencies listed in `pyproject.toml` are Django, aiogram, python-dotenv, psycopg, gunicorn, WhiteNoise, and optional django-storages. Package license notices and dependency versions were not independently audited.
- The project includes Target-branded material and legal/content assets that may have separate ownership or licensing requirements. Their provenance and permissions were not verified.
- No Git metadata was available, so code provenance, repository ownership, and tracked-file status could not be checked.

## Authentication, authorization, roles, and privilege

- Django’s built-in auth/admin and session components are enabled. The highest Django privilege is the built-in superuser.
- Telegram `ADMIN_IDS` and `SUPER_ADMIN_IDS` are separate allowlists. Telegram Super Admin is used for hard deletion and does not imply Django superuser access.
- No separate Platform Owner role, ownership transfer process, or project-specific account model was found.
- No custom Telegram administrator-management workflow was found. Whether ordinary Django staff can add, modify, deactivate, or delete other Django administrators depends on database-configured auth permissions and groups; effective settings were not inspected.
- No application feature was found that grants a school administrator unrestricted database, server, or deployment access.
- Django media and legacy download endpoints enforce staff/admin and application-view permission checks. No unauthenticated media-download bypass was identified in the inspected code.
- Telegram HR access appears global. If branch-specific authorization is a requirement, current application access may expose cross-branch candidate data.

## Infrastructure and secrets

- Production settings enforce `DEBUG=False`, allowed hosts, HTTPS redirect, HSTS, and secure session/CSRF cookies.
- Compose binds the web port to loopback and does not publish PostgreSQL ports. External proxy/TLS, firewall, host, and production environment settings were not verified.
- Local `.env` and `.env.save` files were mode `0600`; env files are excluded by ignore configuration. Secret values were not read or disclosed. Git history/tracking and deployed secret handling could not be verified.
- No exposed secret value was identified in the inspected source. Logs and production configuration were not exhaustively audited.
- S3 configuration does not itself enforce bucket public-access blocking or server-side encryption; these depend on external bucket policy/defaults.

## Candidate data, media, exports, and deletion

- Application records include identity, answers, status history, and media metadata.
- New media is configured for private storage with restrictive filesystem permissions. Media endpoints check application-view permissions and return private/no-store responses.
- Django XLSX exports include candidate answers and contact information. Exports are admin actions but are not logged there.
- Application status changes are logged, but media views, exports, and Telegram hard-delete actions lack corresponding project audit events.
- The Django `ApplicationAdmin` disables ordinary application deletion, while the Telegram hard-delete path leaves Applicant identity records.
- The README says attachment expiry is not automated and retention must be defined. Backup expiry/deletion semantics are also not established.
- Files exist under `media/applications/`; their contents were not opened and their status as real candidate or production data was not determined.

## Auditability, recovery, and deployment readiness

- No project-level MFA, session inventory/revocation workflow, owner recovery procedure, or tested restore procedure was found.
- README documents no automated backups/log retention in this Compose setup. Health checks do not establish Telegram availability, queue progress, backup success, or restoreability.
- No S3 bucket policy, external TLS proxy, production database grants, live environment values, backup job, or monitoring configuration was inspected.
- The deployment file referenced by documentation was outside the reviewed workspace and was not accessed.

## Recommended remediation order and verification

1. **Prevent group-chat disclosure.** Require private chats for all HR commands/callbacks and media delivery. Test group attempts return no candidate data or attachments while private flows still work.
2. **Correct deletion semantics.** Define candidate-erasure and retention rules; delete/anonymize unneeded Applicant identities and expire linked media/backups. Test deletion for applicants with and without other applications.
3. **Decide on branch scoping.** If required, test cross-branch listing, detail access, download, and export denial for ordinary admins.
4. **Improve audit coverage.** Add events for exports, media access, role/permission changes, and destructive actions. Test actor/object attribution and event creation for each operation.
5. **Establish recovery.** Implement encrypted, monitored backups and documented retention/restore procedures. Test database and media consistency through a restore drill.
6. **Decide and enforce MFA/revocation requirements.** Test MFA enforcement and revocation of Django sessions and Telegram admin access.
7. **Verify IP and licensing.** Obtain code ownership/assignment and asset permission records; publish project/dependency notices and an SBOM. This requires documentary/legal verification rather than a unit test.

## Facts and unverified assumptions

Findings are based on local source and documentation. No Git history, production environment file, live database, production infrastructure, S3 bucket policy, external identity provider, or media contents were inspected. Effective Django user/group permissions, external deployment protections, actual backup/restore behavior, and ownership/licensing therefore remain unverified. Tests were not run because this was a read-only audit and database access was prohibited.
