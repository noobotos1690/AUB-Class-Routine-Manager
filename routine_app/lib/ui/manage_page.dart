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
    final canEdit = state.role == Role.coordinator;

    return TabBody(
      children: [
        Text(
          'Directory',
          style: theme.textTheme.titleLarge?.copyWith(fontWeight: FontWeight.w700),
        ),
        Text(
          canEdit
              ? 'Teachers, rooms and courses stored in the local database.'
              : 'Switch to the Admin role on the Routine tab to make changes.',
          style: theme.textTheme.bodySmall?.copyWith(color: theme.colorScheme.onSurfaceVariant),
        ),
        const SizedBox(height: Insets.lg),
        SectionLabel('Teachers · ${state.teachers.length}'),
        for (final teacher in state.teachers)
          Padding(
            padding: const EdgeInsets.only(bottom: Insets.sm),
            child: _EntryCard(
              icon: Icons.person_outline,
              title: teacher.name,
              subtitle: '${teacher.designation} · ${teacher.email}\n${teacher.phone}',
              onDelete: canEdit
                  ? () => _delete(context, () => state.deleteTeacher(teacher.id), teacher.name)
                  : null,
            ),
          ),
        const SizedBox(height: Insets.sm),
        if (canEdit)
          Align(
            alignment: Alignment.centerLeft,
            child: TextButton.icon(
              onPressed: () => _addTeacher(context),
              icon: const Icon(Icons.add, size: 18),
              label: const Text('Add teacher'),
            ),
          ),
        const SizedBox(height: Insets.xl),
        SectionLabel('Rooms · ${state.rooms.length}'),
        for (final room in state.rooms)
          Padding(
            padding: const EdgeInsets.only(bottom: Insets.sm),
            child: _EntryCard(
              icon: room.isLab ? Icons.science_outlined : Icons.meeting_room_outlined,
              title: '${room.code} · ${room.type}',
              subtitle: '${room.capacity} seats · ${room.building}, ${room.floor}\n${room.status}',
              tone: room.isActive ? null : theme.colorScheme.error,
              onDelete: canEdit
                  ? () => _delete(context, () => state.deleteRoom(room.id), room.code)
                  : null,
            ),
          ),
        const SizedBox(height: Insets.sm),
        if (canEdit)
          Align(
            alignment: Alignment.centerLeft,
            child: TextButton.icon(
              onPressed: () => _addRoom(context),
              icon: const Icon(Icons.add, size: 18),
              label: const Text('Add room'),
            ),
          ),
        const SizedBox(height: Insets.xl),
        SectionLabel('Courses · ${state.courses.length}'),
        for (final course in state.courses)
          Padding(
            padding: const EdgeInsets.only(bottom: Insets.sm),
            child: _EntryCard(
              icon: Icons.menu_book_outlined,
              title: course.code,
              subtitle: '${course.title}\n${course.credit.toStringAsFixed(1)} credits · ${course.semester}',
              onDelete: canEdit
                  ? () => _delete(context, () => state.deleteCourse(course.code), course.code)
                  : null,
            ),
          ),
        const SizedBox(height: Insets.sm),
        if (canEdit)
          Align(
            alignment: Alignment.centerLeft,
            child: TextButton.icon(
              onPressed: () => _addCourse(context),
              icon: const Icon(Icons.add, size: 18),
              label: const Text('Add course'),
            ),
          ),
      ],
    );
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

  Future<void> _addTeacher(BuildContext context) async {
    final name = TextEditingController();
    final email = TextEditingController();
    final phone = TextEditingController();
    String designation = designations.first;
    String? error;

    await showDialog<void>(
      context: context,
      builder: (context) => StatefulBuilder(
        builder: (context, setLocal) => AlertDialog(
          title: const Text('Add teacher'),
          content: SizedBox(
            width: 400,
            child: SingleChildScrollView(
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  TextField(controller: name, decoration: const InputDecoration(labelText: 'Full name')),
                  const SizedBox(height: Insets.md),
                  DropdownButtonFormField<String>(
                    initialValue: designation,
                    isExpanded: true,
                    decoration: const InputDecoration(labelText: 'Designation'),
                    items: [
                      for (final value in designations)
                        DropdownMenuItem(value: value, child: Text(value)),
                    ],
                    onChanged: (value) => setLocal(() => designation = value ?? designation),
                  ),
                  const SizedBox(height: Insets.md),
                  TextField(
                    controller: email,
                    keyboardType: TextInputType.emailAddress,
                    decoration: const InputDecoration(labelText: 'Email'),
                  ),
                  const SizedBox(height: Insets.md),
                  TextField(
                    controller: phone,
                    keyboardType: TextInputType.phone,
                    decoration: const InputDecoration(labelText: 'Phone'),
                  ),
                  if (error != null) ...[
                    const SizedBox(height: Insets.md),
                    ErrorBanner(error!),
                  ],
                ],
              ),
            ),
          ),
          actions: [
            TextButton(onPressed: () => Navigator.pop(context), child: const Text('Cancel')),
            FilledButton(
              onPressed: () async {
                final problem = await state.addTeacher(
                  name: name.text,
                  designation: designation,
                  email: email.text,
                  phone: phone.text,
                );
                if (!context.mounted) return;
                if (problem != null) {
                  setLocal(() => error = problem);
                } else {
                  Navigator.pop(context);
                }
              },
              child: const Text('Add'),
            ),
          ],
        ),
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
    String type = roomTypes.first;
    String status = roomStates.first;
    String? error;

    await showDialog<void>(
      context: context,
      builder: (context) => StatefulBuilder(
        builder: (context, setLocal) => AlertDialog(
          title: const Text('Add room'),
          content: SizedBox(
            width: 400,
            child: SingleChildScrollView(
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  TextField(controller: code, decoration: const InputDecoration(labelText: 'Room code')),
                  const SizedBox(height: Insets.md),
                  Row(
                    children: [
                      Expanded(
                        child: DropdownButtonFormField<String>(
                          initialValue: type,
                          decoration: const InputDecoration(labelText: 'Type'),
                          items: [
                            for (final value in roomTypes)
                              DropdownMenuItem(value: value, child: Text(value)),
                          ],
                          onChanged: (value) => setLocal(() => type = value ?? type),
                        ),
                      ),
                      const SizedBox(width: Insets.md),
                      Expanded(
                        child: TextField(
                          controller: capacity,
                          keyboardType: TextInputType.number,
                          decoration: const InputDecoration(labelText: 'Capacity'),
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: Insets.md),
                  TextField(controller: building, decoration: const InputDecoration(labelText: 'Building')),
                  const SizedBox(height: Insets.md),
                  TextField(controller: floor, decoration: const InputDecoration(labelText: 'Floor')),
                  const SizedBox(height: Insets.md),
                  DropdownButtonFormField<String>(
                    initialValue: status,
                    decoration: const InputDecoration(labelText: 'Status'),
                    items: [
                      for (final value in roomStates)
                        DropdownMenuItem(value: value, child: Text(value)),
                    ],
                    onChanged: (value) => setLocal(() => status = value ?? status),
                  ),
                  if (error != null) ...[
                    const SizedBox(height: Insets.md),
                    ErrorBanner(error!),
                  ],
                ],
              ),
            ),
          ),
          actions: [
            TextButton(onPressed: () => Navigator.pop(context), child: const Text('Cancel')),
            FilledButton(
              onPressed: () async {
                final problem = await state.addRoom(
                  code: code.text,
                  type: type,
                  capacity: int.tryParse(capacity.text.trim()) ?? 0,
                  building: building.text,
                  floor: floor.text,
                  status: status,
                );
                if (!context.mounted) return;
                if (problem != null) {
                  setLocal(() => error = problem);
                } else {
                  Navigator.pop(context);
                }
              },
              child: const Text('Add'),
            ),
          ],
        ),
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
    String? error;

    await showDialog<void>(
      context: context,
      builder: (context) => StatefulBuilder(
        builder: (context, setLocal) => AlertDialog(
          title: const Text('Add course'),
          content: SizedBox(
            width: 400,
            child: SingleChildScrollView(
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  TextField(
                    controller: code,
                    textCapitalization: TextCapitalization.characters,
                    decoration: const InputDecoration(labelText: 'Course code', hintText: 'CSE 405'),
                  ),
                  const SizedBox(height: Insets.md),
                  TextField(controller: title, decoration: const InputDecoration(labelText: 'Title')),
                  const SizedBox(height: Insets.md),
                  TextField(
                    controller: credit,
                    keyboardType: const TextInputType.numberWithOptions(decimal: true),
                    decoration: const InputDecoration(labelText: 'Credits'),
                  ),
                  if (error != null) ...[
                    const SizedBox(height: Insets.md),
                    ErrorBanner(error!),
                  ],
                ],
              ),
            ),
          ),
          actions: [
            TextButton(onPressed: () => Navigator.pop(context), child: const Text('Cancel')),
            FilledButton(
              onPressed: () async {
                final problem = await state.addCourse(
                  code: code.text,
                  title: title.text,
                  credit: double.tryParse(credit.text.trim()) ?? 0,
                );
                if (!context.mounted) return;
                if (problem != null) {
                  setLocal(() => error = problem);
                } else {
                  Navigator.pop(context);
                }
              },
              child: const Text('Add'),
            ),
          ],
        ),
      ),
    );
    code.dispose();
    title.dispose();
    credit.dispose();
  }
}

class _EntryCard extends StatelessWidget {
  const _EntryCard({
    required this.icon,
    required this.title,
    required this.subtitle,
    this.onDelete,
    this.tone,
  });

  final IconData icon;
  final String title;
  final String subtitle;
  final VoidCallback? onDelete;
  final Color? tone;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;
    return SurfaceCard(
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
        ],
      ),
    );
  }
}
