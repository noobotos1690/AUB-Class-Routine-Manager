import 'package:flutter/material.dart';

import '../data/models.dart';
import '../state.dart';
import 'backup_flow.dart';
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
        const SizedBox(height: Insets.lg),
        SurfaceCard(
          padding: EdgeInsets.zero,
          child: ListTile(
            leading: Icon(switch (state.themeMode) {
              ThemeMode.light => Icons.light_mode_outlined,
              ThemeMode.dark => Icons.dark_mode_outlined,
              _ => Icons.brightness_auto_outlined,
            }),
            title: const Text('Theme'),
            subtitle: Text('${state.themeLabel} (tap to switch)'),
            onTap: state.cycleTheme,
          ),
        ),
        const SizedBox(height: Insets.xl),
        const SectionLabel('Google Drive backup'),
        _BackupCard(state: state, muted: muted, confirm: _confirm),
        if (state.isAdmin) ...[
          const SizedBox(height: Insets.xl),
          const SectionLabel('Data file'),
          Text(
            'Export saves an encrypted copy anywhere the file picker offers. Import replaces '
            'everything on this phone with a data file, such as the demo database, and turns '
            'off automatic backups so the backup in Google Drive is not overwritten.',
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
                      'this phone is replaced with the file\'s contents. Automatic backups are '
                      'turned off.',
                  'Choose file',
                  () => openDataFile(context, state),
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
            'yourself. Automatic backups are turned off first, so the backup in Google Drive '
            'is kept.',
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
                text: 'The database lives on this phone. Backups go to a hidden app folder in '
                    'your Google Drive that only this app can open, and only the latest is kept.',
              ),
              const SizedBox(height: Insets.md),
              _Point(
                icon: Icons.lock_outline,
                text: 'Backups and exported files are sealed with AES-256-GCM. The key is '
                    'unlocked only by a username and password stored in the file.',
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

typedef _Confirm = Future<void> Function(
    BuildContext context, String title, String body, String action, Future<void> Function() onConfirm);

/// Google account, Back up now, Restore, automatic frequency, Wi-Fi only and the last result.
class _BackupCard extends StatelessWidget {
  const _BackupCard({required this.state, required this.muted, required this.confirm});

  final RoutineState state;
  final TextStyle? muted;
  final _Confirm confirm;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final backup = state.backup;
    final signedIn = backup.email != null;
    final at = backup.lastBackupAt;
    return SurfaceCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Icon(signedIn ? Icons.cloud_done_outlined : Icons.cloud_off_outlined,
                  color: theme.colorScheme.primary),
              const SizedBox(width: Insets.md),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(backup.email ?? 'Not signed in', style: theme.textTheme.titleSmall),
                    Text(
                      at == null
                          ? 'No backup yet'
                          : 'Last backup ${formatStamp(at)} · ${formatSize(backup.lastBackupSize)}',
                      style: muted,
                    ),
                  ],
                ),
              ),
            ],
          ),
          if (backup.lastError != null && !state.backupBusy) ...[
            const SizedBox(height: Insets.sm),
            ErrorBanner(backup.lastError!),
          ],
          if (state.backupBusy) ...[
            const SizedBox(height: Insets.md),
            LinearProgressIndicator(value: state.backupProgress),
            const SizedBox(height: Insets.xs),
            Text(backupPhaseLabel(state), style: muted),
          ],
          const SizedBox(height: Insets.md),
          if (!backup.configured)
            Text(
              'Google sign-in is not set up in this build yet. See "Google Drive backup setup" '
              'in the README.',
              style: muted,
            )
          else if (!state.isAdmin)
            Text('An admin manages backups for this phone.', style: muted)
          else if (!signedIn)
            FilledButton.tonalIcon(
              onPressed: () => connectGoogleDrive(context, state),
              icon: const Icon(Icons.login, size: 18),
              label: const Text('Sign in with Google'),
            )
          else ...[
            Wrap(
              spacing: Insets.sm,
              runSpacing: Insets.sm,
              children: [
                FilledButton.tonalIcon(
                  onPressed: state.backupBusy ? null : () => backUpNow(context, state),
                  icon: const Icon(Icons.backup_outlined, size: 18),
                  label: const Text('Back up now'),
                ),
                OutlinedButton(
                  onPressed: state.backupBusy
                      ? null
                      : () => confirm(
                            context,
                            'Restore from Google Drive?',
                            'Every record and account on this phone is replaced with the backup. '
                                'You sign in with an account from the backup, then the app restarts.',
                            'Continue',
                            () => checkForBackup(context, state),
                          ),
                  child: const Text('Restore'),
                ),
                TextButton(
                  onPressed: state.backupBusy ? null : state.googleSignOut,
                  child: const Text('Sign out'),
                ),
              ],
            ),
            const SizedBox(height: Insets.lg),
            Text('Automatic backup', style: theme.textTheme.labelLarge),
            const SizedBox(height: Insets.sm),
            SegmentedButton<String>(
              segments: const [
                ButtonSegment(value: 'off', label: Text('Off')),
                ButtonSegment(value: 'daily', label: Text('Daily')),
                ButtonSegment(value: 'weekly', label: Text('Weekly')),
              ],
              selected: {backup.frequency},
              onSelectionChanged: (value) => state.setBackupSchedule(value.first, backup.wifiOnly),
            ),
            SwitchListTile(
              contentPadding: EdgeInsets.zero,
              title: const Text('Wi-Fi only'),
              subtitle: const Text('Automatic backups wait for Wi-Fi'),
              value: backup.wifiOnly,
              onChanged: (value) => state.setBackupSchedule(backup.frequency, value),
            ),
          ],
          const SizedBox(height: Insets.sm),
          Text(
            'Backups are encrypted and only the latest one is kept, in a hidden app folder of '
            'your Google Drive. Restoring needs a username and password from the backup.',
            style: muted,
          ),
        ],
      ),
    );
  }
}
