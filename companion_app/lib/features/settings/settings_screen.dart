import 'package:flutter/material.dart';

import '../../app/app.dart';
import '../../app/state.dart';
import '../../app/theme.dart';
import '../../core/net/protocol.dart';
import '../../shared/format.dart';

class SettingsScreen extends StatelessWidget {
  const SettingsScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final state = AppScope.of(context);
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;
    final device = state.activeDevice;

    return PageScaffold(
      title: 'Settings',
      child: ListView(
        padding: const EdgeInsets.fromLTRB(Insets.lg, Insets.sm, Insets.lg, Insets.xxl),
        children: [
          const SectionTitle('Connection'),
          SurfaceCard(
            padding: EdgeInsets.zero,
            child: Column(
              children: [
                SwitchListTile(
                  value: state.settings.autoReconnect,
                  onChanged: (value) => state.setAutoReconnect(value),
                  title: const Text('Reconnect automatically'),
                  subtitle: const Text('Retries with backoff while the app is open.'),
                ),
                Divider(height: 1, color: scheme.outlineVariant.withValues(alpha: 0.4)),
                ListTile(
                  title: const Text('Desktop'),
                  subtitle: Text(
                    device == null
                        ? 'None paired'
                        : '${device.name} · ${device.host}:${device.port}',
                  ),
                  trailing: device == null
                      ? null
                      : TextButton(
                          onPressed: state.connected ? () => state.disconnect() : () => state.connectActive(),
                          child: Text(state.connected ? 'Disconnect' : 'Connect'),
                        ),
                ),
                if (device != null) ...[
                  Divider(height: 1, color: scheme.outlineVariant.withValues(alpha: 0.4)),
                  ListTile(
                    title: const Text('Pinned certificate'),
                    subtitle: Text(
                      shortFingerprint(device.fingerprint),
                      style: const TextStyle(fontFamily: 'monospace'),
                    ),
                    trailing: IconButton(
                      tooltip: 'Copy full fingerprint',
                      onPressed: () => state.copyToClipboard(device.fingerprint),
                      icon: const Icon(Icons.copy_outlined),
                    ),
                  ),
                ],
              ],
            ),
          ),
          const SizedBox(height: Insets.xl),
          const SectionTitle('Synchronisation'),
          SurfaceCard(
            padding: EdgeInsets.zero,
            child: Column(
              children: [
                SwitchListTile(
                  value: state.settings.clipboardEnabled,
                  onChanged: (value) => state.setClipboardEnabled(value),
                  title: const Text('Clipboard'),
                  subtitle: const Text('Apply text received from the desktop.'),
                ),
                Divider(height: 1, color: scheme.outlineVariant.withValues(alpha: 0.4)),
                SwitchListTile(
                  value: state.settings.notificationsEnabled,
                  onChanged: (value) => state.setNotificationsEnabled(value),
                  title: const Text('Notifications'),
                  subtitle: Text(
                    state.notificationAccess
                        ? 'Forward new notifications to the desktop.'
                        : 'Needs notification access in Android settings.',
                  ),
                ),
                Divider(height: 1, color: scheme.outlineVariant.withValues(alpha: 0.4)),
                ListTile(
                  title: const Text('Notification access'),
                  subtitle: Text(state.notificationAccess ? 'Granted' : 'Not granted'),
                  trailing: TextButton(
                    onPressed: () async {
                      await state.openNotificationSettings();
                      await Future<void>.delayed(const Duration(seconds: 1));
                      await state.refreshNotificationAccess();
                    },
                    child: const Text('Open'),
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(height: Insets.xl),
          const SectionTitle('Privacy'),
          SurfaceCard(
            padding: EdgeInsets.zero,
            child: Column(
              children: [
                SwitchListTile(
                  value: state.settings.redactNotificationText,
                  onChanged: (value) => state.setRedactNotifications(value),
                  title: const Text('Hide notification content'),
                  subtitle: const Text('Share the app name only; replies are disabled.'),
                ),
                Divider(height: 1, color: scheme.outlineVariant.withValues(alpha: 0.4)),
                ListTile(
                  leading: const Icon(Icons.block_outlined),
                  title: const Text('Blocked apps'),
                  subtitle: Text('${state.settings.blockedPackages.length} blocked'),
                  trailing: const Icon(Icons.chevron_right),
                  onTap: () => _showBlocked(context),
                ),
              ],
            ),
          ),
          const SizedBox(height: Insets.xl),
          const SectionTitle('Appearance'),
          SurfaceCard(
            padding: EdgeInsets.zero,
            child: SwitchListTile(
              value: state.settings.darkMode,
              onChanged: (value) => state.setDarkMode(value),
              title: const Text('Dark theme'),
              subtitle: const Text('Follows a Material 3 contrast-checked palette.'),
            ),
          ),
          const SizedBox(height: Insets.xl),
          const SectionTitle('About'),
          SurfaceCard(
            padding: EdgeInsets.zero,
            child: Column(
              children: [
                ListTile(
                  title: const Text('AUB Companion'),
                  subtitle: Text('Version ${AppState.appVersion} · protocol v$protocolVersion'),
                ),
                Divider(height: 1, color: scheme.outlineVariant.withValues(alpha: 0.4)),
                ListTile(
                  leading: const Icon(Icons.description_outlined),
                  title: const Text('Protocol'),
                  subtitle: const Text('docs/NETWORK_PROTOCOL.md in the desktop project'),
                ),
                Divider(height: 1, color: scheme.outlineVariant.withValues(alpha: 0.4)),
                ListTile(
                  leading: const Icon(Icons.lock_outline),
                  title: const Text('Transport'),
                  subtitle: const Text('TLS 1.2+ with a pinned certificate, token authentication'),
                ),
              ],
            ),
          ),
          if (state.activeDevice != null) ...[
            const SizedBox(height: Insets.xl),
            OutlinedButton(
              onPressed: () => state.forgetDevice(state.activeDevice!.clientId),
              style: OutlinedButton.styleFrom(
                foregroundColor: scheme.error,
                side: BorderSide(color: scheme.error.withValues(alpha: 0.5)),
              ),
              child: const Text('Unpair this desktop'),
            ),
            const SizedBox(height: Insets.sm),
            Text(
              'Unpairing removes the saved token from this phone. The desktop keeps its own '
              'record until you revoke the device there.',
              style: theme.textTheme.bodySmall?.copyWith(color: scheme.onSurfaceVariant),
            ),
          ],
        ],
      ),
    );
  }

  void _showBlocked(BuildContext context) {
    final state = AppScope.of(context);
    showModalBottomSheet<void>(
      context: context,
      showDragHandle: true,
      builder: (context) => Padding(
        padding: const EdgeInsets.all(Insets.lg),
        child: state.settings.blockedPackages.isEmpty
            ? const EmptyState(
                icon: Icons.notifications_active_outlined,
                title: 'No blocked apps',
                message: 'Block an app from the Notifications screen by tapping its bell icon.',
              )
            : Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text('Blocked apps', style: Theme.of(context).textTheme.titleMedium),
                  const SizedBox(height: Insets.md),
                  for (final package in state.settings.blockedPackages)
                    ListTile(
                      contentPadding: EdgeInsets.zero,
                      title: Text(package),
                      trailing: TextButton(
                        onPressed: () => state.toggleBlockedPackage(package),
                        child: const Text('Unblock'),
                      ),
                    ),
                ],
              ),
      ),
    );
  }
}
