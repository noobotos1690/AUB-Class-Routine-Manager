import 'package:flutter/material.dart';

import '../data/models.dart';
import '../state.dart';
import 'home.dart';
import 'theme.dart';

class ManagePage extends StatelessWidget {
  const ManagePage({super.key, required this.state});

  final RoutineState state;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final canEdit = state.isManager;
    final faculty = state.visibleTeachers;
    final courses = state.visibleCourses;
    final accounts = state.manageableUsers;

    Widget addButton(String label, VoidCallback onPressed) => Align(
          alignment: Alignment.centerLeft,
          child: TextButton.icon(
            onPressed: onPressed,
            icon: const Icon(Icons.add, size: 18),
            label: Text(label),
          ),
        );

    return TabBody(
      children: [
        Text(
          'Directory',
          style: theme.textTheme.titleLarge?.copyWith(fontWeight: FontWeight.w700),
        ),
        Text(
          canEdit
              ? 'Departments, faculty, rooms, courses and accounts. Use the department '
                  'button at the top to filter.'
              : 'Read only. Ask a coordinator or admin to make changes.',
          style: theme.textTheme.bodySmall?.copyWith(color: theme.colorScheme.onSurfaceVariant),
        ),
        const SizedBox(height: Insets.lg),
        SectionLabel('Departments · ${state.departments.length}'),
        if (state.departments.isEmpty)
          const _Empty('No departments yet. An admin adds them here first.'),
        for (final dept in state.departments)
          _EntryCard(
            icon: Icons.apartment_outlined,
            title: dept.code,
            subtitle: dept.name,
            onDelete: state.isAdmin
                ? () => _delete(context, () => state.deleteDepartment(dept.id), dept.code)
                : null,
          ),
        if (state.isAdmin) addButton('Add department', () => _addDepartment(context)),
        const SizedBox(height: Insets.xl),
        SectionLabel('Faculty · ${faculty.length}'),
        if (faculty.isEmpty) const _Empty('No faculty members in this view.'),
        for (final teacher in faculty)
          _EntryCard(
            icon: Icons.person_outline,
            title: teacher.name,
            subtitle: '${teacher.designation} · ${state.deptCode(teacher.departmentId)}\n'
                '${teacher.email} · ${teacher.phone}',
            onDelete: canEdit
                ? () => _delete(context, () => state.deleteTeacher(teacher.id), teacher.name)
                : null,
          ),
        if (canEdit) addButton('Add faculty member', () => _addTeacher(context)),
        const SizedBox(height: Insets.xl),
        SectionLabel('Rooms · ${state.rooms.length}'),
        if (state.rooms.isEmpty) const _Empty('No rooms yet. Rooms are shared by all departments.'),
        for (final room in state.rooms)
          _EntryCard(
            icon: room.isLab ? Icons.science_outlined : Icons.meeting_room_outlined,
            title: '${room.code} · ${room.type}',
            subtitle: '${room.capacity} seats · ${room.building}, ${room.floor}\n${room.status}',
            tone: room.isActive ? null : theme.colorScheme.error,
            onDelete: canEdit
                ? () => _delete(context, () => state.deleteRoom(room.id), room.code)
                : null,
          ),
        if (canEdit) addButton('Add room', () => _addRoom(context)),
        const SizedBox(height: Insets.xl),
        SectionLabel('Courses · ${courses.length}'),
        if (courses.isEmpty) const _Empty('No courses in this view.'),
        for (final course in courses)
          _EntryCard(
            icon: Icons.menu_book_outlined,
            title: '${course.code} · ${state.deptCode(course.departmentId)}',
            subtitle: '${course.title}\n${course.credit.toStringAsFixed(1)} credits · ${course.semester}',
            onDelete: canEdit
                ? () => _delete(context, () => state.deleteCourse(course.code), course.code)
                : null,
          ),
        if (canEdit) addButton('Add course', () => _addCourse(context)),
        if (state.role.creatable.isNotEmpty) ...[
          const SizedBox(height: Insets.xl),
          SectionLabel('Accounts · ${accounts.length}'),
          Text(
            'Passwords are stored only as salted hashes and are never shown. You can set a '
            'new one; the person then picks their own at the next sign-in.',
            style: theme.textTheme.bodySmall?.copyWith(color: theme.colorScheme.onSurfaceVariant),
          ),
          const SizedBox(height: Insets.sm),
          for (final user in accounts)
            _EntryCard(
              icon: user.active ? Icons.badge_outlined : Icons.block,
              title: '${user.username} · ${roleOf(user.role).label}',
              subtitle: [
                if (user.departmentId.isNotEmpty) state.deptCode(user.departmentId),
                if (user.teacherId != null) state.teacherName(user.teacherId!),
                user.active ? 'Active' : 'Disabled',
                if (user.mustChangePassword) 'Must change password',
              ].join(' · '),
              tone: user.active ? null : theme.colorScheme.error,
              trailing: PopupMenuButton<String>(
                tooltip: 'Account actions',
                onSelected: (action) => switch (action) {
                  'password' => _setPassword(context, user),
                  'toggle' => _report(context, state.setUserActive(user, !user.active)),
                  _ => _delete(context, () => state.deleteUser(user), user.username),
                },
                itemBuilder: (context) => [
                  const PopupMenuItem(value: 'password', child: Text('Set new password')),
                  PopupMenuItem(value: 'toggle', child: Text(user.active ? 'Disable' : 'Enable')),
                  const PopupMenuItem(value: 'delete', child: Text('Delete')),
                ],
              ),
            ),
          addButton('Add account', () => _addUser(context)),
        ],
      ],
    );
  }

  Future<void> _report(BuildContext context, Future<String?> action) async {
    final error = await action;
    if (error != null && context.mounted) {
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(error)));
    }
  }

  Future<void> _delete(
    BuildContext context,
    Future<String?> Function() action,
    String label,
  ) async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: Text('Delete $label?'),
        content: const Text('This cannot be undone. Records still in use cannot be deleted.'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(context, false), child: const Text('Cancel')),
          FilledButton(onPressed: () => Navigator.pop(context, true), child: const Text('Delete')),
        ],
      ),
    );
    if (confirmed != true) return;
    final error = await action();
    if (!context.mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(content: Text(error ?? '$label deleted')),
    );
  }

  /// Department options this user may add records to; coordinators only get their own.
  Map<String, String> get _departmentOptions => <String, String>{
        for (final dept in state.editableDepartments) dept.id: '${dept.code} · ${dept.name}',
      };

  String? get _defaultDepartment {
    final options = _departmentOptions;
    if (options.containsKey(state.deptId)) return state.deptId;
    return options.isEmpty ? null : options.keys.first;
  }

  Future<void> _addDepartment(BuildContext context) async {
    final code = TextEditingController();
    final name = TextEditingController();
    await _form(
      context,
      title: 'Add department',
      fields: (_) => [
        TextField(
          controller: code,
          textCapitalization: TextCapitalization.characters,
          decoration: const InputDecoration(labelText: 'Code', hintText: 'BBA'),
        ),
        TextField(
          controller: name,
          decoration: const InputDecoration(
            labelText: 'Name',
            hintText: 'Department of Business Administration',
          ),
        ),
      ],
      submit: () => state.addDepartment(code.text, name.text),
    );
    code.dispose();
    name.dispose();
  }

  Future<void> _addTeacher(BuildContext context) async {
    final name = TextEditingController();
    final email = TextEditingController();
    final phone = TextEditingController();
    var designation = designations.first;
    var department = _defaultDepartment;

    await _form(
      context,
      title: 'Add faculty member',
      fields: (setLocal) => [
        TextField(controller: name, decoration: const InputDecoration(labelText: 'Full name')),
        _dropdown<String>('Department', department, _departmentOptions,
            (value) => setLocal(() => department = value)),
        _dropdown<String>('Designation', designation, {for (final d in designations) d: d},
            (value) => setLocal(() => designation = value ?? designation)),
        TextField(
          controller: email,
          keyboardType: TextInputType.emailAddress,
          decoration: const InputDecoration(labelText: 'Email'),
        ),
        TextField(
          controller: phone,
          keyboardType: TextInputType.phone,
          decoration: const InputDecoration(labelText: 'Phone'),
        ),
      ],
      submit: () => state.addTeacher(
        name: name.text,
        designation: designation,
        email: email.text,
        phone: phone.text,
        departmentId: department ?? '',
      ),
    );
    name.dispose();
    email.dispose();
    phone.dispose();
  }

  Future<void> _addRoom(BuildContext context) async {
    final code = TextEditingController();
    final capacity = TextEditingController(text: '40');
    final building = TextEditingController(text: 'Main Building');
    final floor = TextEditingController(text: '1st Floor');
    var type = roomTypes.first;
    var status = roomStates.first;

    await _form(
      context,
      title: 'Add room',
      fields: (setLocal) => [
        TextField(controller: code, decoration: const InputDecoration(labelText: 'Room code')),
        _dropdown<String>('Type', type, {for (final t in roomTypes) t: t},
            (value) => setLocal(() => type = value ?? type)),
        TextField(
          controller: capacity,
          keyboardType: TextInputType.number,
          decoration: const InputDecoration(labelText: 'Capacity'),
        ),
        TextField(controller: building, decoration: const InputDecoration(labelText: 'Building')),
        TextField(controller: floor, decoration: const InputDecoration(labelText: 'Floor')),
        _dropdown<String>('Status', status, {for (final s in roomStates) s: s},
            (value) => setLocal(() => status = value ?? status)),
      ],
      submit: () => state.addRoom(
        code: code.text,
        type: type,
        capacity: int.tryParse(capacity.text.trim()) ?? 0,
        building: building.text,
        floor: floor.text,
        status: status,
      ),
    );
    code.dispose();
    capacity.dispose();
    building.dispose();
    floor.dispose();
  }

  Future<void> _addCourse(BuildContext context) async {
    final code = TextEditingController();
    final title = TextEditingController();
    final credit = TextEditingController(text: '3.0');
    var department = _defaultDepartment;

    await _form(
      context,
      title: 'Add course',
      fields: (setLocal) => [
        TextField(
          controller: code,
          textCapitalization: TextCapitalization.characters,
          decoration: const InputDecoration(labelText: 'Course code', hintText: 'CSE 405'),
        ),
        TextField(controller: title, decoration: const InputDecoration(labelText: 'Title')),
        _dropdown<String>('Department', department, _departmentOptions,
            (value) => setLocal(() => department = value)),
        TextField(
          controller: credit,
          keyboardType: const TextInputType.numberWithOptions(decimal: true),
          decoration: const InputDecoration(labelText: 'Credits'),
        ),
      ],
      submit: () => state.addCourse(
        code: code.text,
        title: title.text,
        credit: double.tryParse(credit.text.trim()) ?? 0,
        departmentId: department ?? '',
      ),
    );
    code.dispose();
    title.dispose();
    credit.dispose();
  }

  Future<void> _addUser(BuildContext context) async {
    final username = TextEditingController();
    final password = TextEditingController();
    final confirm = TextEditingController();
    final roles = state.role.creatable;
    var newRole = roles.first;
    var department = _defaultDepartment;
    String? linked;

    await _form(
      context,
      title: 'Add account',
      action: 'Create',
      fields: (setLocal) {
        final departments = <String, String>{
          if (newRole == Role.admin) '': 'None (all departments)',
          ..._departmentOptions,
        };
        if (!departments.containsKey(department)) department = departments.keys.firstOrNull;
        final faculty = <String, String>{
          for (final teacher in state.teachers)
            if (teacher.departmentId == department) teacher.id: teacher.name,
        };
        if (!faculty.containsKey(linked)) linked = null;
        return [
          TextField(
            controller: username,
            autocorrect: false,
            decoration: const InputDecoration(labelText: 'Username'),
          ),
          _dropdown<Role>('Role', newRole, {for (final r in roles) r: r.label},
              (value) => setLocal(() => newRole = value ?? newRole)),
          _dropdown<String>('Department', department, departments,
              (value) => setLocal(() => department = value),
              key: ValueKey('dept-$newRole')),
          if (newRole == Role.teacher)
            _dropdown<String>('Faculty member', linked, faculty,
                (value) => setLocal(() => linked = value),
                key: ValueKey('faculty-$department')),
          TextField(
            controller: password,
            obscureText: true,
            autocorrect: false,
            enableSuggestions: false,
            decoration: const InputDecoration(labelText: 'Temporary password'),
          ),
          TextField(
            controller: confirm,
            obscureText: true,
            autocorrect: false,
            enableSuggestions: false,
            decoration: const InputDecoration(
              labelText: 'Confirm password',
              helperText: 'They must change it at the first sign-in.',
            ),
          ),
        ];
      },
      submit: () => state.addUser(
        username: username.text,
        newRole: newRole,
        departmentId: department ?? '',
        linkedTeacher: linked,
        password: password.text,
        confirm: confirm.text,
      ),
    );
    username.dispose();
    password.dispose();
    confirm.dispose();
  }

  Future<void> _setPassword(BuildContext context, AppUser user) async {
    final password = TextEditingController();
    final confirm = TextEditingController();
    await _form(
      context,
      title: 'New password for ${user.username}',
      action: 'Set password',
      fields: (_) => [
        const Text('The current password is never shown. The user must change this one at '
            'the next sign-in.'),
        TextField(
          controller: password,
          obscureText: true,
          autocorrect: false,
          enableSuggestions: false,
          decoration: const InputDecoration(labelText: 'New password'),
        ),
        TextField(
          controller: confirm,
          obscureText: true,
          autocorrect: false,
          enableSuggestions: false,
          decoration: const InputDecoration(labelText: 'Confirm password'),
        ),
      ],
      submit: () => state.setUserPassword(user, password.text, confirm.text),
    );
    password.dispose();
    confirm.dispose();
  }
}

Widget _dropdown<T>(
  String label,
  T? value,
  Map<T, String> options,
  ValueChanged<T?> onChanged, {
  Key? key,
}) =>
    DropdownButtonFormField<T>(
      key: key,
      initialValue: options.containsKey(value) ? value : null,
      isExpanded: true,
      decoration: InputDecoration(labelText: label),
      items: [
        for (final entry in options.entries)
          DropdownMenuItem(
            value: entry.key,
            child: Text(entry.value, overflow: TextOverflow.ellipsis),
          ),
      ],
      onChanged: onChanged,
    );

/// A dialog with [fields] that stays open and shows the error until [submit] succeeds.
Future<void> _form(
  BuildContext context, {
  required String title,
  required List<Widget> Function(StateSetter setLocal) fields,
  required Future<String?> Function() submit,
  String action = 'Add',
}) async {
  String? error;
  var busy = false;
  await showDialog<void>(
    context: context,
    builder: (context) => StatefulBuilder(
      builder: (context, setLocal) => AlertDialog(
        title: Text(title),
        content: SizedBox(
          width: 400,
          child: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                for (final field in fields(setLocal))
                  Padding(padding: const EdgeInsets.only(bottom: Insets.md), child: field),
                if (error != null) ErrorBanner(error!),
              ],
            ),
          ),
        ),
        actions: [
          TextButton(
            onPressed: busy ? null : () => Navigator.pop(context),
            child: const Text('Cancel'),
          ),
          FilledButton(
            onPressed: busy
                ? null
                : () async {
                    setLocal(() {
                      busy = true;
                      error = null;
                    });
                    final problem = await submit();
                    if (!context.mounted) return;
                    if (problem == null) {
                      Navigator.pop(context);
                    } else {
                      setLocal(() {
                        busy = false;
                        error = problem;
                      });
                    }
                  },
            child: Text(busy ? 'Saving…' : action),
          ),
        ],
      ),
    ),
  );
}

class _Empty extends StatelessWidget {
  const _Empty(this.text);

  final String text;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Padding(
      padding: const EdgeInsets.only(bottom: Insets.sm),
      child: Text(
        text,
        style: theme.textTheme.bodySmall?.copyWith(color: theme.colorScheme.onSurfaceVariant),
      ),
    );
  }
}

class _EntryCard extends StatelessWidget {
  const _EntryCard({
    required this.icon,
    required this.title,
    required this.subtitle,
    this.onDelete,
    this.tone,
    this.trailing,
  });

  final IconData icon;
  final String title;
  final String subtitle;
  final VoidCallback? onDelete;
  final Color? tone;
  final Widget? trailing;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;
    return Padding(
      padding: const EdgeInsets.only(bottom: Insets.sm),
      child: SurfaceCard(
        padding: const EdgeInsets.symmetric(horizontal: Insets.lg, vertical: Insets.md),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Icon(icon, size: 20, color: tone ?? scheme.onSurfaceVariant),
            const SizedBox(width: Insets.md),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    title,
                    style: theme.textTheme.bodyMedium?.copyWith(fontWeight: FontWeight.w600),
                  ),
                  Text(
                    subtitle,
                    style: theme.textTheme.bodySmall?.copyWith(
                      color: tone ?? scheme.onSurfaceVariant,
                      height: 1.4,
                    ),
                  ),
                ],
              ),
            ),
            if (onDelete != null)
              IconButton(
                tooltip: 'Delete',
                onPressed: onDelete,
                icon: Icon(Icons.delete_outline, size: 20, color: scheme.error),
              ),
            ?trailing,
          ],
        ),
      ),
    );
  }
}
