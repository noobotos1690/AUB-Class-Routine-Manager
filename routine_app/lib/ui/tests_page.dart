import 'package:flutter/material.dart';

import '../data/models.dart';
import '../state.dart';
import 'home.dart';
import 'theme.dart';

class TestsPage extends StatelessWidget {
  const TestsPage({super.key, required this.state});

  final RoutineState state;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final tests = state.visibleTests;
    String? lastDate;

    return TabBody(
      children: [
        Row(
          children: [
            Expanded(
              child: Text(
                'Test routine',
                style: theme.textTheme.titleLarge?.copyWith(fontWeight: FontWeight.w700),
              ),
            ),
            if (state.role == Role.coordinator)
              TextButton.icon(
                onPressed: () => _addTest(context),
                icon: const Icon(Icons.add, size: 18),
                label: const Text('Add test'),
              ),
          ],
        ),
        Text(
          state.role == Role.student
              ? 'Tests for section ${state.section}'
              : state.role == Role.teacher
                  ? 'Invigilation for ${state.teacher(state.teacherId ?? '')?.name ?? 'this teacher'}'
                  : 'All scheduled tests, $defaultSemester',
          style: theme.textTheme.bodySmall?.copyWith(color: theme.colorScheme.onSurfaceVariant),
        ),
        const SizedBox(height: Insets.lg),
        if (tests.isEmpty)
          EmptyHint(
            icon: Icons.event_busy_outlined,
            title: 'No tests scheduled',
            message: state.role == Role.student
                ? 'Section ${state.section} has no tests on the calendar yet.'
                : 'Nothing on the test calendar for this view.',
            action: state.role == Role.coordinator
                ? FilledButton.tonal(
                    onPressed: () => _addTest(context),
                    child: const Text('Schedule a test'),
                  )
                : null,
          )
        else
          for (final test in tests) ...[
            if (test.date != lastDate) ...[
              Builder(builder: (context) {
                lastDate = test.date;
                return Padding(
                  padding: const EdgeInsets.only(top: Insets.md, bottom: Insets.sm),
                  child: Row(
                    children: [
                      Text(
                        formatDate(test.date),
                        style: theme.textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w700),
                      ),
                      const SizedBox(width: Insets.sm),
                      Text(
                        weekdayOf(test.date),
                        style: theme.textTheme.labelSmall?.copyWith(
                          color: theme.colorScheme.onSurfaceVariant,
                        ),
                      ),
                    ],
                  ),
                );
              }),
            ],
            Padding(
              padding: const EdgeInsets.only(bottom: Insets.sm),
              child: _TestCard(test: test, state: state),
            ),
          ],
      ],
    );
  }

  Future<void> _addTest(BuildContext context) async {
    final created = await showDialog<bool>(
      context: context,
      builder: (context) => _AddTestDialog(state: state),
    );
    if (created == true && context.mounted) {
      ScaffoldMessenger.of(context)
          .showSnackBar(const SnackBar(content: Text('Test scheduled')));
    }
  }
}

class _TestCard extends StatelessWidget {
  const _TestCard({required this.test, required this.state});

  final ClassTest test;
  final RoutineState state;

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
            padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
            decoration: BoxDecoration(
              color: scheme.tertiaryContainer.withValues(alpha: 0.7),
              borderRadius: BorderRadius.circular(8),
            ),
            child: Text(
              test.type,
              style: theme.textTheme.labelSmall?.copyWith(
                color: scheme.onTertiaryContainer,
                fontWeight: FontWeight.w700,
              ),
            ),
          ),
          const SizedBox(width: Insets.md),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  '${test.courseCode} · Section ${test.section}',
                  style: theme.textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w700),
                ),
                Text(
                  '${formatTime(test.startTime)} – ${formatTime(test.endTime)} · '
                  '${state.roomCode(test.roomId)}',
                  style: theme.textTheme.bodySmall?.copyWith(color: scheme.onSurfaceVariant),
                ),
                const SizedBox(height: 2),
                Text(
                  'Invigilator: ${state.teacherName(test.teacherId)}',
                  style: theme.textTheme.labelSmall?.copyWith(color: scheme.onSurfaceVariant),
                ),
                if (test.notes.isNotEmpty) ...[
                  const SizedBox(height: 4),
                  Text(test.notes, style: theme.textTheme.bodySmall),
                ],
              ],
            ),
          ),
          if (state.role == Role.coordinator)
            IconButton(
              tooltip: 'Delete test',
              onPressed: () async {
                final confirmed = await showDialog<bool>(
                  context: context,
                  builder: (context) => AlertDialog(
                    title: const Text('Delete this test?'),
                    content: Text('${test.courseCode} on ${formatDate(test.date)}'),
                    actions: [
                      TextButton(
                        onPressed: () => Navigator.pop(context, false),
                        child: const Text('Cancel'),
                      ),
                      FilledButton(
                        onPressed: () => Navigator.pop(context, true),
                        child: const Text('Delete'),
                      ),
                    ],
                  ),
                );
                if (confirmed == true) await state.deleteTest(test.id);
              },
              icon: Icon(Icons.delete_outline, size: 20, color: scheme.error),
            ),
        ],
      ),
    );
  }
}

class _AddTestDialog extends StatefulWidget {
  const _AddTestDialog({required this.state});

  final RoutineState state;

  @override
  State<_AddTestDialog> createState() => _AddTestDialogState();
}

class _AddTestDialogState extends State<_AddTestDialog> {
  String? _course;
  String? _teacher;
  String? _room;
  String _section = sections.first;
  String _type = testTypes.first;
  String _start = '09:00';
  int _duration = 60;
  DateTime _date = DateTime.now().add(const Duration(days: 1));
  final TextEditingController _notes = TextEditingController();
  String? _error;
  bool _saving = false;

  static final List<String> _times = <String>[
    for (var minutes = 8 * 60; minutes <= 17 * 60; minutes += 30)
      '${(minutes ~/ 60).toString().padLeft(2, '0')}:${(minutes % 60).toString().padLeft(2, '0')}',
  ];

  @override
  void dispose() {
    _notes.dispose();
    super.dispose();
  }

  String get _end {
    final minutes = minutesOf(_start) + _duration;
    return '${(minutes ~/ 60).toString().padLeft(2, '0')}:${(minutes % 60).toString().padLeft(2, '0')}';
  }

  Future<void> _pickDate() async {
    final picked = await showDatePicker(
      context: context,
      initialDate: _date,
      firstDate: DateTime.now().subtract(const Duration(days: 30)),
      lastDate: DateTime.now().add(const Duration(days: 400)),
      selectableDayPredicate: (day) => day.weekday != DateTime.friday && day.weekday != DateTime.saturday,
      helpText: 'Test date (Sunday–Thursday)',
    );
    if (picked != null) setState(() => _date = picked);
  }

  Future<void> _save() async {
    if (_course == null || _teacher == null || _room == null) {
      setState(() => _error = 'Choose a course, invigilator and room.');
      return;
    }
    setState(() {
      _saving = true;
      _error = null;
    });
    final iso =
        '${_date.year.toString().padLeft(4, '0')}-${_date.month.toString().padLeft(2, '0')}-${_date.day.toString().padLeft(2, '0')}';
    final error = await widget.state.addTest(
      courseCode: _course!,
      assignedTeacher: _teacher!,
      roomId: _room!,
      sectionCode: _section,
      type: _type,
      date: iso,
      start: _start,
      end: _end,
      notes: _notes.text,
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
    return AlertDialog(
      title: const Text('Schedule a test'),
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
                    DropdownMenuItem(value: course.code, child: Text(course.code)),
                ],
                onChanged: (value) => setState(() => _course = value),
              ),
              const SizedBox(height: Insets.md),
              DropdownButtonFormField<String>(
                initialValue: _type,
                decoration: const InputDecoration(labelText: 'Type'),
                items: [
                  for (final type in testTypes)
                    DropdownMenuItem(value: type, child: Text(type)),
                ],
                onChanged: (value) => setState(() => _type = value ?? _type),
              ),
              const SizedBox(height: Insets.md),
              Row(
                children: [
                  Expanded(
                    child: OutlinedButton.icon(
                      onPressed: _pickDate,
                      icon: const Icon(Icons.event_outlined, size: 18),
                      label: Text(formatDate(
                        '${_date.year.toString().padLeft(4, '0')}-'
                        '${_date.month.toString().padLeft(2, '0')}-'
                        '${_date.day.toString().padLeft(2, '0')}',
                      )),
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
              Row(
                children: [
                  Expanded(
                    child: DropdownButtonFormField<String>(
                      initialValue: _start,
                      isExpanded: true,
                      decoration: const InputDecoration(labelText: 'Starts'),
                      items: [
                        for (final time in _times)
                          DropdownMenuItem(value: time, child: Text(formatTime(time))),
                      ],
                      onChanged: (value) => setState(() => _start = value ?? _start),
                    ),
                  ),
                  const SizedBox(width: Insets.md),
                  Expanded(
                    child: DropdownButtonFormField<int>(
                      initialValue: _duration,
                      decoration: const InputDecoration(labelText: 'Minutes'),
                      items: const [
                        DropdownMenuItem(value: 30, child: Text('30')),
                        DropdownMenuItem(value: 45, child: Text('45')),
                        DropdownMenuItem(value: 60, child: Text('60')),
                        DropdownMenuItem(value: 90, child: Text('90')),
                      ],
                      onChanged: (value) => setState(() => _duration = value ?? _duration),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: Insets.md),
              DropdownButtonFormField<String>(
                initialValue: _teacher,
                isExpanded: true,
                decoration: const InputDecoration(labelText: 'Invigilator'),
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
                  for (final room in state.activeRooms)
                    DropdownMenuItem(value: room.id, child: Text(room.code)),
                ],
                onChanged: (value) => setState(() => _room = value),
              ),
              const SizedBox(height: Insets.md),
              TextField(
                controller: _notes,
                minLines: 1,
                maxLines: 3,
                decoration: const InputDecoration(labelText: 'Notes (optional)'),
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
          child: Text(_saving ? 'Saving…' : 'Schedule'),
        ),
      ],
    );
  }
}
