import 'package:flutter/material.dart';

import '../data/models.dart';
import '../state.dart';
import 'home.dart';
import 'theme.dart';

class RoutinePage extends StatelessWidget {
  const RoutinePage({super.key, required this.state});

  final RoutineState state;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;
    final sessions = state.sessionsOn(state.selectedDay);
    final showSectionPicker = state.role == Role.student;
    final showTeacherPicker = state.role == Role.teacher;

    return TabBody(
      children: [
        SegmentedButton<Role>(
          segments: const [
            ButtonSegment(value: Role.student, label: Text('Student'), icon: Icon(Icons.school_outlined)),
            ButtonSegment(value: Role.teacher, label: Text('Teacher'), icon: Icon(Icons.person_outline)),
            ButtonSegment(value: Role.coordinator, label: Text('Admin'), icon: Icon(Icons.tune)),
          ],
          selected: <Role>{state.role},
          showSelectedIcon: false,
          onSelectionChanged: (selection) => state.setRole(selection.first),
        ),
        const SizedBox(height: Insets.lg),
        if (showSectionPicker)
          Row(
            children: [
              Text('Section', style: theme.textTheme.labelLarge),
              const SizedBox(width: Insets.md),
              for (final code in sections)
                Padding(
                  padding: const EdgeInsets.only(right: Insets.sm),
                  child: ChoiceChip(
                    label: Text(code),
                    selected: state.section == code,
                    onSelected: (_) => state.setSection(code),
                  ),
                ),
            ],
          ),
        if (showTeacherPicker)
          DropdownButtonFormField<String>(
            initialValue: state.teacherId,
            decoration: const InputDecoration(labelText: 'Teacher'),
            items: [
              for (final teacher in state.teachers)
                DropdownMenuItem(value: teacher.id, child: Text(teacher.name)),
            ],
            onChanged: (value) {
              if (value != null) state.setTeacher(value);
            },
          ),
        if (showSectionPicker || showTeacherPicker) const SizedBox(height: Insets.lg),
        SizedBox(
          height: 40,
          child: ListView.separated(
            scrollDirection: Axis.horizontal,
            itemCount: days.length,
            separatorBuilder: (_, _) => const SizedBox(width: Insets.sm),
            itemBuilder: (context, index) {
              final day = days[index];
              final count = state.sessionsOn(day).length;
              final selected = state.selectedDay == day;
              return ChoiceChip(
                label: Text('${dayShort[day]} · $count'),
                selected: selected,
                onSelected: (_) => state.setDay(day),
              );
            },
          ),
        ),
        const SizedBox(height: Insets.lg),
        Row(
          children: [
            Expanded(
              child: Text(
                '${state.selectedDay} · ${sessions.length} '
                '${sessions.length == 1 ? 'class' : 'classes'}',
                style: theme.textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700),
              ),
            ),
            if (state.role == Role.coordinator)
              TextButton.icon(
                onPressed: () => _addClass(context),
                icon: const Icon(Icons.add, size: 18),
                label: const Text('Add class'),
              ),
          ],
        ),
        const SizedBox(height: Insets.sm),
        if (sessions.isEmpty)
          EmptyHint(
            icon: Icons.event_available_outlined,
            title: 'No classes on ${dayShort[state.selectedDay]}',
            message: state.role == Role.student
                ? 'Nothing scheduled for section ${state.section} on this day.'
                : 'Nothing scheduled for this ${state.role == Role.teacher ? 'teacher' : 'day'}.',
            action: state.role == Role.coordinator
                ? FilledButton.tonal(
                    onPressed: () => _addClass(context),
                    child: const Text('Add a class'),
                  )
                : null,
          )
        else
          for (final session in sessions)
            Padding(
              padding: const EdgeInsets.only(bottom: Insets.sm),
              child: _SessionCard(
                session: session,
                state: state,
                onDelete: state.role == Role.coordinator
                    ? () => _confirmDelete(context, session)
                    : null,
              ),
            ),
        const SizedBox(height: Insets.lg),
        SurfaceCard(
          child: Row(
            children: [
              Icon(Icons.storage_outlined, color: scheme.primary, size: 20),
              const SizedBox(width: Insets.md),
              Expanded(
                child: Text(
                  'Every change is written to the on-device SQLite database immediately. '
                  'The app works without a network and keeps all data on this phone.',
                  style: theme.textTheme.bodySmall?.copyWith(color: scheme.onSurfaceVariant),
                ),
              ),
            ],
          ),
        ),
      ],
    );
  }

  Future<void> _addClass(BuildContext context) async {
    final created = await showDialog<bool>(
      context: context,
      builder: (context) => _AddSessionDialog(state: state),
    );
    if (created == true && context.mounted) {
      ScaffoldMessenger.of(context)
          .showSnackBar(const SnackBar(content: Text('Class added to the routine')));
    }
  }

  Future<void> _confirmDelete(BuildContext context, Session session) async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Remove this class?'),
        content: Text(
          '${session.courseCode} · Section ${session.section}\n'
          '${session.day}, ${formatTime(session.startTime)} – ${formatTime(session.endTime)}',
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(context, false), child: const Text('Cancel')),
          FilledButton(onPressed: () => Navigator.pop(context, true), child: const Text('Remove')),
        ],
      ),
    );
    if (confirmed == true) await state.deleteSession(session.id);
  }
}

class _SessionCard extends StatelessWidget {
  const _SessionCard({
    required this.session,
    required this.state,
    required this.onDelete,
  });

  final Session session;
  final RoutineState state;
  final VoidCallback? onDelete;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;

    return SurfaceCard(
      padding: const EdgeInsets.all(Insets.md),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Container(
            width: 74,
            padding: const EdgeInsets.symmetric(vertical: Insets.sm),
            decoration: BoxDecoration(
              color: scheme.secondaryContainer,
              borderRadius: BorderRadius.circular(12),
            ),
            child: Column(
              children: [
                Text(
                  formatTime(session.startTime),
                  textAlign: TextAlign.center,
                  maxLines: 1,
                  style: theme.textTheme.labelSmall?.copyWith(
                    color: scheme.onSecondaryContainer,
                    fontWeight: FontWeight.w700,
                    fontSize: 11,
                  ),
                ),
                const SizedBox(height: 2),
                Text(
                  formatTime(session.endTime),
                  style: theme.textTheme.labelSmall?.copyWith(
                    color: scheme.onSecondaryContainer.withValues(alpha: 0.8),
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(width: Insets.md),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Expanded(
                      child: Text(
                        session.courseCode,
                        style: theme.textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w700),
                      ),
                    ),
                    Container(
                      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
                      decoration: BoxDecoration(
                        color: scheme.surfaceContainerHighest,
                        borderRadius: BorderRadius.circular(999),
                      ),
                      child: Text(
                        'Sec ${session.section}',
                        style: theme.textTheme.labelSmall?.copyWith(
                          color: scheme.onSurfaceVariant,
                          fontWeight: FontWeight.w600,
                        ),
                      ),
                    ),
                  ],
                ),
                Text(
                  state.courseTitle(session.courseCode),
                  maxLines: 2,
                  overflow: TextOverflow.ellipsis,
                  style: theme.textTheme.bodySmall?.copyWith(color: scheme.onSurfaceVariant),
                ),
                const SizedBox(height: Insets.xs),
                Wrap(
                  spacing: Insets.md,
                  runSpacing: 2,
                  children: [
                    _Meta(icon: Icons.person_outline, text: state.teacherName(session.teacherId)),
                    _Meta(icon: Icons.meeting_room_outlined, text: state.roomCode(session.roomId)),
                  ],
                ),
              ],
            ),
          ),
          if (onDelete != null)
            IconButton(
              tooltip: 'Remove class',
              onPressed: onDelete,
              icon: Icon(Icons.delete_outline, size: 20, color: scheme.error),
            ),
        ],
      ),
    );
  }
}

class _Meta extends StatelessWidget {
  const _Meta({required this.icon, required this.text});

  final IconData icon;
  final String text;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Icon(icon, size: 14, color: scheme.onSurfaceVariant),
        const SizedBox(width: 4),
        Text(
          text,
          style: Theme.of(context).textTheme.labelSmall?.copyWith(color: scheme.onSurfaceVariant),
        ),
      ],
    );
  }
}

class _AddSessionDialog extends StatefulWidget {
  const _AddSessionDialog({required this.state});

  final RoutineState state;

  @override
  State<_AddSessionDialog> createState() => _AddSessionDialogState();
}

class _AddSessionDialogState extends State<_AddSessionDialog> {
  String? _course;
  String? _teacher;
  String? _room;
  int _slot = 0;
  String _day = days.first;
  String _section = sections.first;
  String? _error;
  bool _saving = false;

  Future<void> _save() async {
    if (_course == null || _teacher == null || _room == null) {
      setState(() => _error = 'Choose a course, teacher and room.');
      return;
    }
    setState(() {
      _saving = true;
      _error = null;
    });
    final error = await widget.state.addSession(
      courseCode: _course!,
      assignedTeacher: _teacher!,
      roomId: _room!,
      day: _day,
      slot: _slot,
      sectionCode: _section,
    );
    if (!mounted) return;
    if (error != null) {
      setState(() {
        _saving = false;
        _error = error;
      });
      return;
    }
    Navigator.pop(context, true);
  }

  @override
  Widget build(BuildContext context) {
    final state = widget.state;
    final rooms = state.activeRooms;

    return AlertDialog(
      title: const Text('Add a class'),
      content: SizedBox(
        width: 430,
        child: SingleChildScrollView(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              DropdownButtonFormField<String>(
                initialValue: _course,
                isExpanded: true,
                decoration: const InputDecoration(labelText: 'Course'),
                items: [
                  for (final course in state.courses)
                    DropdownMenuItem(
                      value: course.code,
                      child: Text('${course.code} · ${course.title}', overflow: TextOverflow.ellipsis),
                    ),
                ],
                onChanged: (value) => setState(() => _course = value),
              ),
              const SizedBox(height: Insets.md),
              DropdownButtonFormField<String>(
                initialValue: _teacher,
                isExpanded: true,
                decoration: const InputDecoration(labelText: 'Teacher'),
                items: [
                  for (final teacher in state.teachers)
                    DropdownMenuItem(value: teacher.id, child: Text(teacher.name)),
                ],
                onChanged: (value) => setState(() => _teacher = value),
              ),
              const SizedBox(height: Insets.md),
              DropdownButtonFormField<String>(
                initialValue: _room,
                isExpanded: true,
                decoration: const InputDecoration(labelText: 'Room'),
                items: [
                  for (final room in rooms)
                    DropdownMenuItem(
                      value: room.id,
                      child: Text('${room.code} · ${room.type} · ${room.capacity} seats'),
                    ),
                ],
                onChanged: (value) => setState(() => _room = value),
              ),
              const SizedBox(height: Insets.md),
              Row(
                children: [
                  Expanded(
                    child: DropdownButtonFormField<String>(
                      initialValue: _day,
                      decoration: const InputDecoration(labelText: 'Day'),
                      items: [
                        for (final day in days)
                          DropdownMenuItem(value: day, child: Text(dayShort[day]!)),
                      ],
                      onChanged: (value) => setState(() => _day = value ?? _day),
                    ),
                  ),
                  const SizedBox(width: Insets.md),
                  Expanded(
                    child: DropdownButtonFormField<String>(
                      initialValue: _section,
                      decoration: const InputDecoration(labelText: 'Section'),
                      items: [
                        for (final code in sections)
                          DropdownMenuItem(value: code, child: Text(code)),
                      ],
                      onChanged: (value) => setState(() => _section = value ?? _section),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: Insets.md),
              DropdownButtonFormField<int>(
                initialValue: _slot,
                isExpanded: true,
                decoration: const InputDecoration(labelText: 'Time slot'),
                items: [
                  for (var index = 0; index < timeSlots.length; index++)
                    DropdownMenuItem(
                      value: index,
                      child: Text(
                        '${formatTime(timeSlots[index].$1)} – ${formatTime(timeSlots[index].$2)}',
                      ),
                    ),
                ],
                onChanged: (value) => setState(() => _slot = value ?? _slot),
              ),
              if (_error != null) ...[
                const SizedBox(height: Insets.md),
                ErrorBanner(_error!),
              ],
            ],
          ),
        ),
      ),
      actions: [
        TextButton(
          onPressed: _saving ? null : () => Navigator.pop(context),
          child: const Text('Cancel'),
        ),
        FilledButton(
          onPressed: _saving ? null : _save,
          child: Text(_saving ? 'Saving…' : 'Add'),
        ),
      ],
    );
  }
}
