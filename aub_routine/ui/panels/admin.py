"""Admin dashboard panels: users, roles and departments."""

from __future__ import annotations

from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.widget import Widget

from ... import config, passwords
from ...models import Department, Role, User
from ...services import ValidationError
from .. import theme
from ..modals import FormModal
from ..widgets import AppButton, Badge, SearchBox, text, vcenter
from .base import Column, Panel, Table, row_actions, toolbar


def _small(label: str, variant: str, width: float, callback) -> AppButton:
    button = AppButton(text=label, variant=variant, small=True, width=dp(width),
                       height=dp(30))
    button.size_hint_y = None
    button.bind(on_release=lambda *_: callback())
    return button


def _role_badge(user: User, service) -> Badge:
    role = service.role(user.role_id)
    name = role.name if role else user.role_id or "—"
    return Badge(name, fg=theme.PRIMARY, bg=theme.PRIMARY_SOFT)


class UsersPanel(Panel):
    COLUMNS = (
        Column("Username", 1.4), Column("Role", 1.2), Column("Department", 1.6),
        Column("Teacher link", 1.2), Column("Status", 0.8), Column("Last login", 1.2),
        Column("", None, "right", width=176),
    )

    def __init__(self, dashboard, **kwargs) -> None:
        super().__init__(dashboard, **kwargs)
        bar = toolbar(height=46)
        search = SearchBox(hint="Search users...")
        search.on_text = self._filter
        bar.add_widget(search)
        bar.add_widget(Widget())
        add = AppButton(text="Add user", icon_name="plus", variant="primary",
                        width=dp(120))
        add.size_hint_y = 1
        add.bind(on_release=lambda *_: self._open_form())
        bar.add_widget(add)
        self.add(bar)
        self._search = search

        self.table = Table(
            self.COLUMNS, row_height=54, empty_title="No users yet",
            empty_text="Create the first user account.", empty_icon="users")
        self.add(self.table)
        self._render("")

    def _render(self, query: str = "") -> None:
        needle = query.strip().casefold()
        rows = []
        for user in self.service.users:
            dept = self.service.department_label(user.department_id)
            teacher = self.service.teacher_name(user.teacher_id) if user.teacher_id else "—"
            haystack = f"{user.username} {dept} {teacher}".casefold()
            if needle and needle not in haystack:
                continue
            status = Badge("Active" if user.active else "Inactive",
                           fg=theme.SUCCESS if user.active else theme.DANGER,
                           bg=theme.SUCCESS_SOFT if user.active else theme.DANGER_SOFT)
            actions = [
                _small("Edit", "secondary", 52, lambda u=user: self._open_form(u)),
                _small("Reset", "secondary", 56, lambda u=user: self._reset(u)),
                _small("Deactivate" if user.active else "Activate", "danger", 92,
                       lambda u=user: self._toggle(u)),
            ]
            rows.append([
                text(user.username, size=theme.SIZE_SM + 0.5, color=theme.INK,
                     bold=True),
                _role_badge(user, self.service),
                text(dept, size=theme.SIZE_SM, color=theme.MUTED, shorten=True),
                text(teacher, size=theme.SIZE_SM, color=theme.MUTED, shorten=True),
                status,
                text(user.last_login_at[:16].replace("T", " ") or "Never",
                     size=theme.SIZE_XS, color=theme.FAINT),
                row_actions(*actions, width=196),
            ])
        self.table.set_rows(rows)

    def _filter(self, query: str) -> None:
        self._render(query)

    def _open_form(self, user: User | None = None) -> None:
        fields = [
            {"key": "username", "label": "Username", "required": True,
             "placeholder": "letters, digits, - _ .",
             "value": user.username if user else ""},
            {"key": "role_id", "label": "Role", "type": "select", "required": True,
             "options": [(r.role_id, r.name) for r in self.service.roles],
             "value": user.role_id if user else "ROLE-STUDENT"},
            {"key": "department_id", "label": "Department", "type": "select",
             "options": [("", "— none —")] + self.service.department_options(),
             "value": user.department_id if user else "D-001"},
            {"key": "teacher_id", "label": "Linked teacher", "type": "select",
             "options": [("", "— none —")] + self.service.teacher_options(),
             "value": user.teacher_id if user else ""},
        ]
        if user is None:
            fields.append({"key": "password", "label": "Temporary password",
                           "required": True,
                           "placeholder": "User must change it at first login",
                           "hint": "Min. 10 chars with a letter and a digit."})
        FormModal(
            title="Edit user" if user else "Add user",
            subtitle="Passwords are never displayed — only set or reset.",
            fields=fields,
            rows=[["username"], ["role_id", "department_id"], ["teacher_id"]]
                 + ([["password"]] if user is None else []),
            submit_label="Save user",
            height=560 if user is None else 480,
            danger=("Delete", lambda: self._delete(user)) if user else None,
            on_submit=lambda values: self._save(values, user),
        ).open()

    def _save(self, values: dict[str, str], user: User | None) -> None:
        self.service.save_user(self.app.current_user, values,
                               user.user_id if user else None)
        self.notify(f"User {'updated' if user else 'created'}.")
        self.dashboard.rebuild()

    def _toggle(self, user: User) -> None:
        def run() -> None:
            try:
                self.service.set_user_active(self.app.current_user, user.user_id,
                                             not user.active)
            except ValidationError as exc:
                self.notify(exc.message, kind="error", duration=6)
                return
            self.notify(f"{user.username} {'activated' if not user.active else 'deactivated'}.")
            self.dashboard.rebuild()
        self.confirm(f"{'Deactivate' if user.active else 'Activate'} user",
                     f"{'Deactivate' if user.active else 'Activate'} {user.username}?",
                     run, label="Confirm")

    def _delete(self, user: User) -> None:
        def run() -> None:
            try:
                self.service.delete_user(self.app.current_user, user.user_id)
            except ValidationError as exc:
                self.notify(exc.message, kind="error", duration=6)
                return
            self.notify(f"{user.username} deleted.")
            self.dashboard.rebuild()
        self.confirm("Delete user", f"Permanently delete {user.username}?", run)

    def _reset(self, user: User) -> None:
        temp = passwords.generate_password()

        def run() -> None:
            try:
                self.service.reset_password(self.app.current_user, user.user_id, temp)
            except ValidationError as exc:
                self.notify(exc.message, kind="error", duration=8)
                return
            self.notify(f"Temporary password for {user.username}: {temp}",
                        kind="info", duration=12)
            self.dashboard.rebuild()
        self.confirm("Reset password",
                     f"Set a temporary password for {user.username}? They must change "
                     "it at next login. The password is shown once after reset.",
                     run, label="Reset", danger=False)


class RolesPanel(Panel):
    COLUMNS = (
        Column("Role", 1.4), Column("Dashboard", 1.4), Column("Permissions", 3.4),
        Column("Type", 0.9), Column("", None, "right", width=110),
    )

    def __init__(self, dashboard, **kwargs) -> None:
        super().__init__(dashboard, **kwargs)
        bar = toolbar(height=46)
        bar.add_widget(text("Custom roles combine a dashboard with permission flags.",
                            size=theme.SIZE_SM, color=theme.MUTED, shorten=True))
        bar.add_widget(Widget())
        add = AppButton(text="New role", icon_name="plus", variant="primary",
                        width=dp(110))
        add.size_hint_y = 1
        add.bind(on_release=lambda *_: self._open_form())
        bar.add_widget(add)
        self.add(bar)

        self.table = Table(self.COLUMNS, row_height=56, empty_title="No roles",
                           empty_icon="users")
        self.add(self.table)
        self._render()

    def _render(self) -> None:
        rows = []
        for role in self.service.roles:
            perms = role.permission_set
            perm_text = ", ".join(sorted(perms)) or "—"
            kind = Badge("Built-in" if role.is_builtin else "Custom",
                         fg=theme.MUTED if role.is_builtin else theme.PRIMARY,
                         bg=theme.SURFACE_ALT if role.is_builtin else theme.PRIMARY_SOFT)
            actions = [] if role.is_builtin else [
                _small("Edit", "secondary", 52, lambda r=role: self._open_form(r)),
                _small("Delete", "danger", 60, lambda r=role: self._delete(r)),
            ]
            rows.append([
                text(role.name, size=theme.SIZE_SM + 0.5, color=theme.INK, bold=True),
                Badge(role.base_dashboard.capitalize(), fg=theme.SUCCESS,
                      bg=theme.SUCCESS_SOFT),
                text(perm_text, size=theme.SIZE_XS, color=theme.MUTED, shorten=True),
                kind,
                row_actions(*actions, width=118) if actions else Widget(),
            ])
        self.table.set_rows(rows)

    def _open_form(self, role: Role | None = None) -> None:
        chosen = role.permission_set if role else set()
        fields = [
            {"key": "name", "label": "Role name", "required": True,
             "placeholder": "e.g. Senior coordinator",
             "value": role.name if role else ""},
            {"key": "base_dashboard", "label": "Dashboard", "type": "select",
             "required": True,
             "options": [(d, d.capitalize()) for d in config.DASHBOARDS],
             "value": role.base_dashboard if role else "coordinator"},
        ]
        for perm in config.PERMISSIONS:
            fields.append({"key": f"perm_{perm}", "label": perm.replace("_", " "),
                           "type": "checkbox", "value": perm in chosen})
        FormModal(
            title="Edit role" if role else "New role",
            subtitle="Permissions are enforced by the service layer, not just the UI.",
            fields=fields,
            rows=[["name"], ["base_dashboard"]]
                 + [[f"perm_{p}"] for p in config.PERMISSIONS],
            submit_label="Save role",
            height=640,
            on_submit=lambda values: self._save(values, role),
        ).open()

    def _save(self, values: dict[str, str], role: Role | None) -> None:
        payload = {
            "name": values.get("name", ""),
            "base_dashboard": values.get("base_dashboard", ""),
            "permissions": ";".join(
                p for p in config.PERMISSIONS
                if str(values.get(f"perm_{p}", "")).lower() in ("true", "1", "on", "yes")
            ),
        }
        self.service.save_role(self.app.current_user, payload,
                               role.role_id if role else None)
        self.notify(f"Role {'updated' if role else 'created'}.")
        self.dashboard.rebuild()

    def _delete(self, role: Role) -> None:
        def run() -> None:
            try:
                self.service.delete_role(self.app.current_user, role.role_id)
            except ValidationError as exc:
                self.notify(exc.message, kind="error", duration=6)
                return
            self.notify(f"Role {role.name} deleted.")
            self.dashboard.rebuild()
        self.confirm("Delete role", f"Delete the '{role.name}' role?", run)


class DepartmentsPanel(Panel):
    COLUMNS = (
        Column("Code", 0.8), Column("Name", 3.2), Column("Status", 1.0),
        Column("", None, "right", width=124),
    )

    def __init__(self, dashboard, **kwargs) -> None:
        super().__init__(dashboard, **kwargs)
        bar = toolbar(height=46)
        bar.add_widget(text("Departments scope coordinator dashboards and PDF exports.",
                            size=theme.SIZE_SM, color=theme.MUTED, shorten=True))
        bar.add_widget(Widget())
        add = AppButton(text="Add department", icon_name="plus", variant="primary",
                        width=dp(160))
        add.size_hint_y = 1
        add.bind(on_release=lambda *_: self._open_form())
        bar.add_widget(add)
        self.add(bar)

        self.table = Table(self.COLUMNS, row_height=52, empty_title="No departments",
                           empty_icon="grid")
        self.add(self.table)
        self._render()

    def _render(self) -> None:
        rows = []
        for dept in self.service.departments:
            status = Badge("Active" if dept.is_active else "Inactive",
                           fg=theme.SUCCESS if dept.is_active else theme.DANGER,
                           bg=theme.SUCCESS_SOFT if dept.is_active else theme.DANGER_SOFT)
            rows.append([
                text(dept.code, size=theme.SIZE_SM + 0.5, color=theme.INK, bold=True),
                text(dept.name, size=theme.SIZE_SM, color=theme.TEXT, shorten=True),
                status,
                row_actions(
                    _small("Edit", "secondary", 52, lambda d=dept: self._open_form(d)),
                    _small("Deactivate" if dept.is_active else "Activate", "danger", 96,
                           lambda d=dept: self._toggle(d)),
                    width=160,
                ),
            ])
        self.table.set_rows(rows)

    def _open_form(self, dept: Department | None = None) -> None:
        FormModal(
            title="Edit department" if dept else "Add department",
            subtitle="Referenced departments cannot be deactivated.",
            fields=[
                {"key": "code", "label": "Code", "required": True,
                 "placeholder": "e.g. CSE", "value": dept.code if dept else ""},
                {"key": "name", "label": "Full name", "required": True,
                 "placeholder": "Department of ...",
                 "value": dept.name if dept else ""},
            ],
            rows=[["code"], ["name"]],
            submit_label="Save department",
            height=380,
            on_submit=lambda values: self._save(values, dept),
        ).open()

    def _save(self, values: dict[str, str], dept: Department | None) -> None:
        self.service.save_department(self.app.current_user, values,
                                     dept.department_id if dept else None)
        self.notify(f"Department {'updated' if dept else 'added'}.")
        self.dashboard.rebuild()

    def _toggle(self, dept: Department) -> None:
        def run() -> None:
            try:
                self.service.set_department_active(self.app.current_user,
                                                   dept.department_id, not dept.is_active)
            except ValidationError as exc:
                self.notify(exc.message, kind="error", duration=6)
                return
            self.notify(f"{dept.code} {'activated' if not dept.is_active else 'deactivated'}.")
            self.dashboard.rebuild()
        self.confirm(f"{'Deactivate' if dept.is_active else 'Activate'} department",
                     f"{'Deactivate' if dept.is_active else 'Activate'} {dept.code}?",
                     run, label="Confirm")
