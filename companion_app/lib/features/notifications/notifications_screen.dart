import 'package:flutter/material.dart';

import '../../app/app.dart';
import '../../app/theme.dart';
import '../../shared/format.dart';

class NotificationsScreen extends StatelessWidget {
  const NotificationsScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final state = AppScope.of(context);
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;

    return PageScaffold(
      title: 'Notifications',
      subtitle: state.settings.notificationsEnabled ? 'Forwarding to PC' : 'Not forwarding',
      child: ListView(
        padding: const EdgeInsets.fromLTRB(Insets.lg, Insets.sm, Insets.lg, Insets.xxl),
        children: [
          SurfaceCard(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Icon(
                      state.notificationAccess ? Icons.verified_user_outlined : Icons.lock_outline,
                      color: state.notificationAccess ? scheme.primary : scheme.error,
                    ),
                    const SizedBox(width: Insets.md),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            state.notificationAccess ? 'Access granted' : 'Access required',
                            style: theme.textTheme.titleSmall
                                ?.copyWith(fontWeight: FontWeight.w600),
                          ),
                          Text(
                            'Granted by you in Android settings; revocable at any time.',
                            style: theme.textTheme.bodySmall
                                ?.copyWith(color: scheme.onSurfaceVariant),
                          ),
                        ],
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: Insets.md),
                Row(
                  children: [
                    FilledButton.tonal(
                      onPressed: () async {
                        await state.openNotificationSettings();
                        await Future<void>.delayed(const Duration(seconds: 1));
                        await state.refreshNotificationAccess();
                      },
                      child: Text(state.notificationAccess ? 'Manage access' : 'Grant access'),
                    ),
                    const SizedBox(width: Insets.sm),
                    TextButton(
                      onPressed: () => state.refreshNotificationAccess(),
                      child: const Text('Refresh'),
                    ),
                  ],
                ),
              ],
            ),
          ),
          const SizedBox(height: Insets.lg),
          SurfaceCard(
            padding: EdgeInsets.zero,
            child: Column(
              children: [
                SwitchListTile(
                  value: state.settings.notificationsEnabled,
                  onChanged: (value) => state.setNotificationsEnabled(value),
                  title: const Text('Forward notifications'),
                  subtitle: const Text('Send a copy of each new notification to the desktop.'),
                ),
                Divider(height: 1, color: scheme.outlineVariant.withValues(alpha: 0.4)),
                SwitchListTile(
                  value: state.settings.redactNotificationText,
                  onChanged: (value) => state.setRedactNotifications(value),
                  title: const Text('Hide notification content'),
                  subtitle: const Text('Share which app posted, but never the title or body.'),
                ),
              ],
            ),
          ),
          if (state.settings.redactNotificationText) ...[
            const SizedBox(height: Insets.sm),
            Row(
              children: [
                Icon(Icons.visibility_off_outlined, size: 16, color: scheme.onSurfaceVariant),
                const SizedBox(width: Insets.sm),
                Expanded(
                  child: Text(
                    'Content is stripped before it leaves the phone. Replies are disabled while '
                    'this is on, because the desktop never sees the message.',
                    style: theme.textTheme.bodySmall?.copyWith(color: scheme.onSurfaceVariant),
                  ),
                ),
              ],
            ),
          ],
          const SizedBox(height: Insets.xl),
          const SectionTitle('Blocked apps'),
          if (state.settings.blockedPackages.isEmpty)
            Text(
              'No apps blocked. Long-press an app below to stop its notifications.',
              style: theme.textTheme.bodySmall?.copyWith(color: scheme.onSurfaceVariant),
            )
          else
            Wrap(
              spacing: Insets.sm,
              runSpacing: Insets.sm,
              children: [
                for (final package in state.settings.blockedPackages)
                  InputChip(
                    label: Text(package),
                    onDeleted: () => state.toggleBlockedPackage(package),
                  ),
              ],
            ),
          const SizedBox(height: Insets.xl),
          const SectionTitle('Recent notifications'),
          if (state.notificationLog.isEmpty)
            const EmptyState(
              icon: Icons.notifications_off_outlined,
              title: 'Nothing forwarded yet',
              message: 'Notifications arriving while forwarding is on show up here. '
                  'Only the latest 50 are kept in memory.',
            )
          else
            ...state.notificationLog.take(20).map(
                  (entry) => Padding(
                    padding: const EdgeInsets.only(bottom: Insets.sm),
                    child: SurfaceCard(
                      padding: const EdgeInsets.all(Insets.md),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Row(
                            children: [
                              Expanded(
                                child: Text(
                                  entry.app,
                                  style: theme.textTheme.labelMedium
                                      ?.copyWith(fontWeight: FontWeight.w700),
                                ),
                              ),
                              Text(
                                formatRelative(entry.at),
                                style: theme.textTheme.labelSmall
                                    ?.copyWith(color: scheme.onSurfaceVariant),
                              ),
                              const SizedBox(width: Insets.xs),
                              InkWell(
                                onTap: () => state.toggleBlockedPackage(entry.package),
                                child: Icon(
                                  state.settings.blockedPackages.contains(entry.package)
                                      ? Icons.notifications_off_outlined
                                      : Icons.notifications_active_outlined,
                                  size: 18,
                                  color: scheme.onSurfaceVariant,
                                ),
                              ),
                            ],
                          ),
                          if (entry.title.isNotEmpty || entry.text.isNotEmpty) ...[
                            const SizedBox(height: 4),
                            Text(
                              [entry.title, entry.text].where((s) => s.isNotEmpty).join(' — '),
                              maxLines: 2,
                              overflow: TextOverflow.ellipsis,
                              style: theme.textTheme.bodySmall,
                            ),
                          ],
                        ],
                      ),
                    ),
                  ),
                ),
          const SizedBox(height: Insets.lg),
          Text(
            'Replies are offered only when the original notification exposes a reply action. '
            'Chat apps usually do; most other notifications do not.',
            style: theme.textTheme.bodySmall?.copyWith(color: scheme.onSurfaceVariant),
          ),
        ],
      ),
    );
  }
}
