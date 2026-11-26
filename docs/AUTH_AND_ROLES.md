# Authentication, Roles & Departments

AUB Class Routine Manager 1.1.0 adds local authentication, role-based dashboards,
user/role/department administration, multi-department data, A/B sections and
Friday scheduling. This document covers the security model; see `README.md` for
the data files and `docs/UI_DESIGN_SYSTEM.md` for the (light-only) theme.

## Threat model

The app is an offline, single-machine desktop tool. The assets protected are the
routine data (who teaches what, when, where) and the integrity of schedule
changes. There is no network listener for authentication; the only networked
component is the optional LAN companion channel (`aub_routine/companion/`),
which is unchanged and uses its own mutual-TLS pairing.

| Threat | Control |
|---|---|
| Casual user editing routine data | Login required; role dashboards only show permitted actions; service layer re-checks permissions on every mutation. |
| Password disclosure | PBKDF2 hashes only; no UI, log, error path or export ever returns a password or hash. |
| Offline brute force | 600k-iteration PBKDF2-HMAC-SHA256 + per-username in-memory throttle (5 failures → 30 s cooldown). |
| Shared-PC session abuse | Logout is one click; `must_change_password` forces rotation after admin resets. |
| Tampered `users.csv` | Hashes are salted; a forged row still needs the plaintext. File-level tampering is out of scope for an offline CSV store (same trust level as the rest of `data/`). |

Out of scope: device-level attacks, malicious local admins, network attackers
(companion channel excluded from this iteration).

## Accounts & roles

`data/users.csv` — `user_id, username, password_hash, role_id, department_id,
teacher_id, active, must_change_password, created_at, last_login_at`.
`data/roles.csv` — `role_id, name, base_dashboard, permissions, is_builtin`.

Built-in roles (immutable): **Admin** (all permissions, `admin` dashboard),
**Coordinator**, **Teacher**, **Student**. Admins can create custom roles that
combine one of the existing dashboard shells (`coordinator`, `teacher`,
`student`, `admin`) with any subset of permission flags.

### Permission matrix

| Permission | Admin | Coordinator | Teacher | Student |
|---|:-:|:-:|:-:|:-:|
| `manage_users` | ✓ | | | |
| `reset_other_passwords` | ✓ | | | |
| `manage_roles` | ✓ | | | |
| `manage_departments` | ✓ | | | |
| `manage_routine` | ✓ | ✓ | ✓ | |
| `view_routine` | ✓ | ✓ | ✓ | ✓ |
| `export_pdf` | ✓ | ✓ | | ✓ |

Only Admin can hold the four admin-level flags — the service layer rejects
attempts to grant them to anyone else. All checks run in `services.py`
(`RoutineService._check` / `require_admin_actor`), never only in the UI.

### Guards

- The last active administrator cannot be deactivated, deleted or demoted.
- You cannot deactivate or delete your own account.
- Built-in roles cannot be edited or deleted; a role in use cannot be deleted.
- A department referenced by teachers, courses or users cannot be deactivated.
- Coordinator dashboards are scoped to the user's `department_id`; Admin sees
  all departments.

## Password storage

Format: `pbkdf2_sha256$600000$<b64-salt>$<b64-hash>`

- `hashlib.pbkdf2_hmac("sha256", password, salt, 600_000, dklen=32)`
- 16-byte `secrets.token_bytes` salt per password; `hmac.compare_digest` verify.
- Implemented in `aub_routine/passwords.py` — standard library only.

Policy (enforced on create / reset / change): minimum 10 characters, at least
one letter and one digit, and the password must not contain the username.

There is **no "show password"** affordance anywhere, and no code path returns a
password or hash: `User.password_hash` is excluded from `__repr__` and
`public_dict()`, admin tables never display it, and reset flows show a
generated temporary password exactly once in a toast.

## Flows

- **First run / migration:** when no active Admin exists, the app opens the
  setup wizard before any dashboard is reachable. No credentials ship with the
  installer — the administrator chooses them.
- **Login:** username + masked password, Enter submits, generic error message
  (never reveals whether the username or password was wrong). Five consecutive
  failures trigger a short in-memory cooldown. Successful login stamps
  `last_login_at`.
- **Forced change:** `must_change_password` accounts must set a new password
  (current + new + confirm) before entering a dashboard.
- **Self-service change:** every dashboard footer has *Password*; requires the
  current password.
- **Admin reset:** *Users → Reset* generates a temporary password shown once;
  the target must change it at next login.

### No recovery caveat

This is an offline app: there is no email or recovery flow. A forgotten
password can only be reset by an active administrator. Keep at least one admin
credential safe — if every admin password is lost, the `users.csv` file must be
removed to re-run the setup wizard (all accounts are then recreated).

## Migration & seeding

- Fresh installs seed two departments (CSE, EEE), A/B sections and Friday
  classes. Demo users are **off** unless `AUB_DEMO_USERS=1` is set; demo
  passwords are random and written once to `data/demo_credentials.txt`.
- Legacy installs (CSVs with a free-text `department` column, or schedules but
  no `departments.csv`/`users.csv`) are migrated in place: departments are
  derived from distinct legacy values, `teachers.csv`/`courses.csv` are
  rewritten with `department_id`, and a report is written to
  `data/migration_report.txt` plus surfaced as data issues. Rows using retired
  section `C` are flagged and rejected on edit until reassigned to A or B.
