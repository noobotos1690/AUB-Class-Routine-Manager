import 'package:flutter/material.dart';

import '../data/models.dart';
import '../state.dart';
import 'home.dart';
import 'login_page.dart';
import 'theme.dart';

class SettingsPage extends StatelessWidget {
  const SettingsPage({super.key, required this.state});

  final RoutineState state;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;
    final user = state.currentUser;
    final muted = theme.textTheme.bodySmall?.copyWith(color: scheme.onSurfaceVariant, height: 1.45);

    return TabBody(
      children: [
        Text('About & data', style: theme.textTheme.titleLarge?.copyWith(fontWeight: FontWeight.w700)),
        const SizedBox(height: Insets.lg),
        SurfaceCard(
          child: Row(
            children: [
              const AubLogo(size: 64),
              const SizedBox(width: Insets.lg),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(appName,
                        style: theme.textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w700)),
                    Text('Version $appVersion · $defaultSemester', style: muted),
                    Text(university, style: muted),
                  ],
                ),
              ),
            ],
          ),
        ),
        const SizedBox(height: Insets.lg),
        SurfaceCard(
          padding: EdgeInsets.zero,
          child: ListTile(
            leading: const Icon(Icons.account_circle_outlined),
            title: Text(user?.username ?? ''),
            subtitle: Text([
              state.role.label,
              if (user != null && user.departmentId.isNotEmpty) state.deptCode(user.departmentId),
            ].join(' · ')),
            trailing: TextButton(
              onPressed: () => Navigator.push(
                context,
                MaterialPageRoute<void>(builder: (_) => ChangePasswordPage(state: state)),
              ),
              child: const Text('Change password'),
            ),
          ),
        ),
        const SizedBox(height: Insets.xl),
        const SectionLabel('Google Drive sync'),
        SurfaceCard(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Icon(
                    state.syncUri == null ? Icons.cloud_off_outlined : Icons.cloud_done_outlined,
                    color: scheme.primary,
                  ),
                  const SizedBox(width: Insets.md),
                  Expanded(
                    child: Text(
                      state.syncUri == null ? 'Not linked' : 'Linked to ${state.syncName ?? 'a file'}',
                      style: theme.textTheme.titleSmall,
                    ),
                  ),
                  if (state.syncing)
                    const SizedBox(
                      width: 18,
                      height: 18,
                      child: CircularProgressIndicator(strokeWidth: 2),
                    ),
                ],
              ),
              const SizedBox(height: Insets.sm),
              Text(
                state.syncStatus.isNotEmpty
                    ? state.syncStatus
                    : 'The database stays on this phone. A linked file in Google Drive gets an '
                        'encrypted copy after every change, so other phones can sign in and sync. '
                        'Without an account and password from the app the file cannot be read.',
                style: muted,
              ),
              const SizedBox(height: Insets.md),
              Wrap(
                spacing: Insets.sm,
                runSpacing: Insets.sm,
                children: [
                  if (state.syncUri != null) ...[
                    FilledButton.tonalIcon(
                      onPressed: state.syncing ? null : state.syncNow,
                      icon: const Icon(Icons.sync, size: 18),
                      label: const Text('Sync now'),
                    ),
                    if (state.isAdmin)
                      OutlinedButton(onPressed: state.unlinkSync, child: const Text('Unlink')),
                  ] else if (state.isAdmin) ...[
                    FilledButton.tonalIcon(
                      onPressed: () => _report(context, state.createSyncFile()),
                      icon: const Icon(Icons.add_to_drive_outlined, size: 18),
                      label: const Text('Create sync file'),
                    ),
                    OutlinedButton(
                      onPressed: () => _confirm(
                        context,
                        'Open an existing sync file?',
                        'All data on this phone is replaced with the file\'s contents.',
                        'Choose file',
                        () => openDataFile(context, state, link: true),
                      ),
                      child: const Text('Open existing sync file'),
                    ),
                  ] else
                    Text('Ask an admin to link this phone.', style: muted),
                ],
              ),
            ],
          ),
        ),
        if (state.isAdmin) ...[
          const SizedBox(height: Insets.xl),
          const SectionLabel('Data file'),
          Text(
            'Export saves an encrypted copy anywhere, including Google Drive. Import replaces '
            'everything on this phone with a data file, such as the demo database, and '
            'unlinks Drive sync so the synced copy is not overwritten.',
            style: muted,
          ),
          const SizedBox(height: Insets.md),
          Wrap(
            spacing: Insets.sm,
            runSpacing: Insets.sm,
            children: [
              OutlinedButton.icon(
                onPressed: () => _report(context, state.exportData()),
                icon: const Icon(Icons.upload_file, size: 18),
                label: const Text('Export'),
              ),
              OutlinedButton.icon(
                onPressed: () => _confirm(
                  context,
                  'Import a data file?',
                  'Every department, faculty member, room, course, class, test and account on '
                      'this phone is replaced with the file\'s contents. Drive sync is unlinked.',
                  'Choose file',
                  () => openDataFile(context, state, link: false),
                ),
                icon: const Icon(Icons.download, size: 18),
                label: const Text('Import'),
              ),
            ],
          ),
          const SizedBox(height: Insets.xl),
          const SectionLabel('Erase everything'),
          Text(
            'Deletes all departments, faculty, rooms, courses, classes, tests and every other '
            'account. Only your admin account stays, so you can start empty and add everything '
            'yourself. Drive sync is unlinked first, so the copy in Drive is kept.',
            style: muted,
          ),
          const SizedBox(height: Insets.md),
          OutlinedButton.icon(
            style: OutlinedButton.styleFrom(foregroundColor: scheme.error),
            onPressed: () => _confirm(
              context,
              'Erase all data?',
              'This cannot be undone. Export a copy first if you may need it.',
              'Erase everything',
              () => _report(context, state.eraseAll(), done: 'All data erased'),
            ),
            icon: const Icon(Icons.delete_forever_outlined, size: 20),
            label: const Text('Erase all data'),
          ),
        ],
        const SizedBox(height: Insets.xl),
        Row(
          children: [
            Expanded(child: _Stat(label: 'Departments', value: state.departments.length)),
            const SizedBox(width: Insets.sm),
            Expanded(child: _Stat(label: 'Faculty', value: state.teachers.length)),
            const SizedBox(width: Insets.sm),
            Expanded(child: _Stat(label: 'Accounts', value: state.users.length)),
          ],
        ),
        const SizedBox(height: Insets.sm),
        Row(
          children: [
            Expanded(child: _Stat(label: 'Rooms', value: state.rooms.length)),
            const SizedBox(width: Insets.sm),
            Expanded(child: _Stat(label: 'Courses', value: state.courses.length)),
            const SizedBox(width: Insets.sm),
            Expanded(child: _Stat(label: 'Classes', value: state.sessions.length)),
          ],
        ),
        const SizedBox(height: Insets.xl),
        const SectionLabel('How this works'),
        SurfaceCard(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              _Point(
                icon: Icons.phone_android_outlined,
                text: 'The database lives on this phone. The app has no internet permission; '
                    'Google Drive sync goes through Android\'s file picker and the Drive app.',
              ),
              const SizedBox(height: Insets.md),
              _Point(
                icon: Icons.lock_outline,
                text: 'Synced and exported files are sealed with AES-256-GCM. The key is unlocked '
                    'only by a username and password stored in the file.',
              ),
              const SizedBox(height: Insets.md),
              _Point(
                icon: Icons.rule_outlined,
                text: 'Sunday to Friday teaching week, Saturday off, six fixed slots. No '
                    'double-booked faculty member, room or section, and nothing in a room under '
                    'maintenance.',
              ),
            ],
          ),
        ),
        const SizedBox(height: Insets.lg),
        Text('Stored at ${state.databasePath ?? '...'}', style: muted),
      ],
    );
  }

  Future<void> _report(BuildContext context, Future<String?> action, {String? done}) async {
    final message = await action ?? done;
    if (message != null && message.isNotEmpty && context.mounted) {
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(message)));
    }
  }

  Future<void> _confirm(
    BuildContext context,
    String title,
    String body,
    String action,
    Future<void> Function() onConfirm,
  ) async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: Text(title),
        content: Text(body),
        actions: [
          TextButton(onPressed: () => Navigator.pop(context, false), child: const Text('Cancel')),
          FilledButton(onPressed: () => Navigator.pop(context, true), child: Text(action)),
        ],
      ),
    );
    if (confirmed == true && context.mounted) await onConfirm();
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
