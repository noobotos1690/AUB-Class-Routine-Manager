import 'package:flutter/material.dart';

import '../data/models.dart';
import '../state.dart';
import 'home.dart';
import 'theme.dart';

class SettingsPage extends StatelessWidget {
  const SettingsPage({super.key, required this.state});

  final RoutineState state;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;

    return TabBody(
      children: [
        Text('About & data', style: theme.textTheme.titleLarge?.copyWith(fontWeight: FontWeight.w700)),
        const SizedBox(height: Insets.lg),
        SurfaceCard(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Container(
                    width: 44,
                    height: 44,
                    decoration: BoxDecoration(
                      color: scheme.primaryContainer,
                      borderRadius: BorderRadius.circular(14),
                    ),
                    child: Icon(Icons.menu_book_outlined, color: scheme.onPrimaryContainer),
                  ),
                  const SizedBox(width: Insets.md),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          appShort,
                          style: theme.textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w700),
                        ),
                        Text(
                          'Version $appVersion · $defaultSemester',
                          style: theme.textTheme.bodySmall?.copyWith(color: scheme.onSurfaceVariant),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
              const SizedBox(height: Insets.md),
              Text(
                '$university\n$departmentName',
                style: theme.textTheme.bodySmall?.copyWith(
                  color: scheme.onSurfaceVariant,
                  height: 1.45,
                ),
              ),
            ],
          ),
        ),
        const SizedBox(height: Insets.lg),
        SurfaceCard(
          padding: EdgeInsets.zero,
          child: Column(
            children: [
              ListTile(
                leading: const Icon(Icons.storage_outlined),
                title: const Text('Local database'),
                subtitle: const Text('SQLite · on this device only'),
              ),
              Divider(height: 1, color: scheme.outlineVariant.withValues(alpha: 0.4)),
              Padding(
                padding: const EdgeInsets.fromLTRB(Insets.lg, Insets.sm, Insets.lg, Insets.md),
                child: SelectableText(
                  state.databasePath ?? 'Opening…',
                  style: theme.textTheme.bodySmall?.copyWith(
                    fontFamily: 'monospace',
                    color: scheme.onSurfaceVariant,
                  ),
                ),
              ),
            ],
          ),
        ),
        const SizedBox(height: Insets.lg),
        Row(
          children: [
            Expanded(child: _Stat(label: 'Teachers', value: state.teachers.length)),
            const SizedBox(width: Insets.sm),
            Expanded(child: _Stat(label: 'Rooms', value: state.rooms.length)),
            const SizedBox(width: Insets.sm),
            Expanded(child: _Stat(label: 'Courses', value: state.courses.length)),
          ],
        ),
        const SizedBox(height: Insets.sm),
        Row(
          children: [
            Expanded(child: _Stat(label: 'Classes', value: state.sessions.length)),
            const SizedBox(width: Insets.sm),
            Expanded(child: _Stat(label: 'Tests', value: state.tests.length)),
            const SizedBox(width: Insets.sm),
            Expanded(
              child: _Stat(label: 'Labs', value: state.rooms.where((room) => room.isLab).length),
            ),
          ],
        ),
        const SizedBox(height: Insets.xl),
        const SectionLabel('Demo data'),
        Text(
          'Restores the original Fall 2026 sample semester: 8 teachers, 7 rooms, '
          '10 courses, 33 classes and 5 tests. Anything you added is removed.',
          style: theme.textTheme.bodySmall?.copyWith(color: scheme.onSurfaceVariant, height: 1.45),
        ),
        const SizedBox(height: Insets.md),
        OutlinedButton.icon(
          onPressed: () => _reset(context),
          icon: const Icon(Icons.restart_alt, size: 20),
          label: const Text('Reset to demo data'),
        ),
        const SizedBox(height: Insets.xl),
        const SectionLabel('How this works'),
        SurfaceCard(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              _Point(
                icon: Icons.cloud_off_outlined,
                text: 'No network access at all. The app never leaves the device.',
              ),
              const SizedBox(height: Insets.md),
              _Point(
                icon: Icons.shield_outlined,
                text: 'Classes, tests, teachers, rooms and courses are written to SQLite '
                    'the moment you save them.',
              ),
              const SizedBox(height: Insets.md),
              _Point(
                icon: Icons.rule_outlined,
                text: 'The same rules as the desktop app: Sunday–Thursday week, six fixed '
                    'slots, no double-booked teacher or room, no tests in a maintenance room.',
              ),
            ],
          ),
        ),
      ],
    );
  }

  Future<void> _reset(BuildContext context) async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Reset all data?'),
        content: const Text(
          'Every class, test, teacher, room and course on this phone is replaced with the '
          'original demo semester. This cannot be undone.',
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(context, false), child: const Text('Cancel')),
          FilledButton(onPressed: () => Navigator.pop(context, true), child: const Text('Reset')),
        ],
      ),
    );
    if (confirmed != true) return;
    await state.resetDemoData();
    if (!context.mounted) return;
    ScaffoldMessenger.of(context)
        .showSnackBar(const SnackBar(content: Text('Demo data restored')));
  }
}

class _Stat extends StatelessWidget {
  const _Stat({required this.label, required this.value});

  final String label;
  final int value;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return SurfaceCard(
      padding: const EdgeInsets.all(Insets.md),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            '$value',
            style: theme.textTheme.titleLarge?.copyWith(fontWeight: FontWeight.w700),
          ),
          Text(
            label,
            style: theme.textTheme.labelSmall?.copyWith(
              color: theme.colorScheme.onSurfaceVariant,
            ),
          ),
        ],
      ),
    );
  }
}

class _Point extends StatelessWidget {
  const _Point({required this.icon, required this.text});

  final IconData icon;
  final String text;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Icon(icon, size: 18, color: theme.colorScheme.primary),
        const SizedBox(width: Insets.md),
        Expanded(
          child: Text(
            text,
            style: theme.textTheme.bodySmall?.copyWith(
              color: theme.colorScheme.onSurfaceVariant,
              height: 1.45,
            ),
          ),
        ),
      ],
    );
  }
}
