import 'package:flutter/material.dart';

import '../data/models.dart';
import '../state.dart';
import 'login_page.dart';
import 'theme.dart';

/// Sign in with Google, then offer to restore the backup in Drive or to create the first one.
Future<void> connectGoogleDrive(BuildContext context, RoutineState state) async {
  final messenger = ScaffoldMessenger.of(context);
  final error = await state.googleSignIn();
  if (error != null) {
    messenger.showSnackBar(SnackBar(content: Text(error)));
    return;
  }
  if (state.backup.email == null || !context.mounted) return; // sign-in cancelled
  await checkForBackup(context, state);
}

/// Backup found: show its date and size, then Restore or Skip. None yet: offer to create one.
Future<void> checkForBackup(BuildContext context, RoutineState state) async {
  final messenger = ScaffoldMessenger.of(context);
  final (remote, error) = await state.findBackup();
  if (!context.mounted) return;
  if (error != null) {
    messenger.showSnackBar(SnackBar(content: Text(error)));
    return;
  }
  final email = state.backup.email ?? 'this account';
  if (remote != null) {
    final when = remote.modified == null ? 'an unknown date' : formatStamp(remote.modified!);
    final restore = await _ask(
      context,
      title: 'Backup found',
      body: 'Google Drive of $email has a backup from $when (${formatSize(remote.size)}).\n\n'
          'Restoring replaces all data on this phone.',
      no: 'Skip',
      yes: 'Restore',
    );
    if (restore && context.mounted) await restoreFromDrive(context, state);
  } else if (state.needsSetup) {
    messenger.showSnackBar(SnackBar(
      content: Text('No backup found for $email. Create the admin account to start.'),
    ));
  } else if (state.isAdmin) {
    final create = await _ask(
      context,
      title: 'Create backup now?',
      body: 'There is no backup in the Google Drive of $email yet.',
      no: 'Not now',
      yes: 'Back up',
    );
    if (create && context.mounted) await backUpNow(context, state);
  }
}

Future<void> backUpNow(BuildContext context, RoutineState state) async {
  final messenger = ScaffoldMessenger.of(context);
  final error = await state.backupNow();
  messenger.showSnackBar(SnackBar(content: Text(error ?? 'Backup saved to Google Drive')));
}

/// Downloads the backup with a progress dialog, then asks for an account in it. On success
/// the database is replaced and the app restarts.
Future<void> restoreFromDrive(BuildContext context, RoutineState state) async {
  final messenger = ScaffoldMessenger.of(context);
  final error = await _withProgress(context, state, 'Downloading backup', state.downloadBackup);
  if (!context.mounted) return;
  if (error != null) {
    messenger.showSnackBar(SnackBar(content: Text(error)));
    return;
  }
  await askCredentials(
    context,
    title: 'Unlock backup',
    subtitle: 'Google Drive backup',
    message: 'The backup is encrypted. Sign in with an account stored in it. '
        'The app restarts when the restore is done.',
    submit: state.restoreBackup,
  );
}

String backupPhaseLabel(RoutineState state) {
  final percent = state.backupProgress == null ? '' : ' ${(state.backupProgress! * 100).round()}%';
  return switch (state.backupPhase) {
    'uploading' => 'Uploading$percent',
    'downloading' => 'Downloading$percent',
    _ => 'Preparing the database...',
  };
}

Future<T> _withProgress<T>(
  BuildContext context,
  RoutineState state,
  String title,
  Future<T> Function() work,
) async {
  final navigator = Navigator.of(context, rootNavigator: true);
  showDialog<void>(
    context: context,
    barrierDismissible: false,
    builder: (context) => PopScope(
      canPop: false,
      child: AnimatedBuilder(
        animation: state,
        builder: (context, _) => AlertDialog(
          title: Text(title),
          content: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              LinearProgressIndicator(value: state.backupProgress),
              const SizedBox(height: Insets.md),
              Text(backupPhaseLabel(state)),
            ],
          ),
        ),
      ),
    ),
  );
  try {
    return await work();
  } finally {
    navigator.pop();
  }
}

Future<bool> _ask(
  BuildContext context, {
  required String title,
  required String body,
  required String no,
  required String yes,
}) async =>
    await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: Text(title),
        content: Text(body),
        actions: [
          TextButton(onPressed: () => Navigator.pop(context, false), child: Text(no)),
          FilledButton(onPressed: () => Navigator.pop(context, true), child: Text(yes)),
        ],
      ),
    ) ==
    true;
