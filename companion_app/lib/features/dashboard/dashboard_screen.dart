import 'package:flutter/material.dart';

import '../../app/app.dart';
import '../../app/state.dart';
import '../../app/theme.dart';
import '../../shared/format.dart';

class DashboardScreen extends StatelessWidget {
  const DashboardScreen({super.key, required this.onOpenTab});

  final void Function(int index) onOpenTab;

  @override
  Widget build(BuildContext context) {
    final state = AppScope.of(context);
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;
    final activeTransfers = state.transfers.where((t) => t.status == TransferStatus.active).length;

    return PageScaffold(
      title: 'AUB Companion',
      subtitle: state.connected ? 'Connected to ${state.desktopName ?? 'your PC'}' : 'Not connected',
      child: ListView(
        padding: const EdgeInsets.fromLTRB(Insets.lg, Insets.sm, Insets.lg, Insets.xxl),
        children: [
          const ConnectionBanner(),
          if (state.connectionError != null) ...[
            const SizedBox(height: Insets.md),
            SurfaceCard(
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Icon(Icons.wifi_off_outlined, color: scheme.error),
                  const SizedBox(width: Insets.md),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          'Troubleshooting',
                          style: theme.textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w600),
                        ),
                        const SizedBox(height: 4),
                        Text(
                          state.connectionError!,
                          style: theme.textTheme.bodySmall?.copyWith(color: scheme.onSurfaceVariant),
                        ),
                        const SizedBox(height: Insets.sm),
                        Text(
                          'Both devices must be on the same Wi-Fi, the desktop agent must be '
                          'running, and the port must not be blocked by Windows Firewall.',
                          style: theme.textTheme.bodySmall?.copyWith(color: scheme.onSurfaceVariant),
                        ),
                      ],
                    ),
                  ),
                  TextButton(
                    onPressed: state.activeDevice == null ? null : () => state.connectActive(),
                    child: const Text('Retry'),
                  ),
                ],
              ),
            ),
          ],
          const SizedBox(height: Insets.xl),
          const SectionTitle('Status'),
          Row(
            children: [
              Expanded(
                child: _StatusTile(
                  label: 'Clipboard',
                  value: state.clipboardSyncing ? 'Syncing' : 'Off',
                  icon: Icons.content_paste,
                  active: state.clipboardSyncing,
                ),
              ),
              const SizedBox(width: Insets.md),
              Expanded(
                child: _StatusTile(
                  label: 'Alerts',
                  value: state.settings.notificationsEnabled ? 'Forwarding' : 'Off',
                  icon: Icons.notifications,
                  active: state.settings.notificationsEnabled && state.notificationAccess,
                ),
              ),
              const SizedBox(width: Insets.md),
              Expanded(
                child: _StatusTile(
                  label: 'Files',
                  value: '$activeTransfers active',
                  icon: Icons.swap_vert,
                  active: activeTransfers > 0,
                ),
              ),
            ],
          ),
          const SizedBox(height: Insets.xl),
          const SectionTitle('Quick actions'),
          LayoutBuilder(
            builder: (context, constraints) {
              final width = constraints.maxWidth;
              final columns = width > 700 ? 4 : 2;
              final itemWidth = (width - Insets.md * (columns - 1)) / columns;
              return Wrap(
                spacing: Insets.md,
                runSpacing: Insets.md,
                children: [
                  _ActionTile(
                    width: itemWidth,
                    icon: Icons.content_paste_go,
                    label: 'Send clipboard',
                    onTap: state.connected ? () => state.sendClipboardNow() : null,
                  ),
                  _ActionTile(
                    width: itemWidth,
                    icon: Icons.link,
                    label: 'Share a link',
                    onTap: state.connected ? () => _urlDialog(context, state) : null,
                  ),
                  _ActionTile(
                    width: itemWidth,
                    icon: Icons.file_upload_outlined,
                    label: 'Send files',
                    onTap: () => state.pickAndSendFiles(),
                  ),
                  _ActionTile(
                    width: itemWidth,
                    icon: Icons.devices_other,
                    label: 'Manage devices',
                    onTap: () => onOpenTab(1),
                  ),
                ],
              );
            },
          ),
          const SizedBox(height: Insets.xl),
          SectionTitle(
            'Recent transfers',
            trailing: TextButton(
              onPressed: () => onOpenTab(4),
              child: const Text('All'),
            ),
          ),
          if (state.transfers.isEmpty)
            const EmptyState(
              icon: Icons.inbox_outlined,
              title: 'Nothing transferred yet',
              message: 'Files you send or receive appear here with their progress and result.',
            )
          else
            ...state.transfers.take(3).map((transfer) => Padding(
                  padding: const EdgeInsets.only(bottom: Insets.sm),
                  child: _RecentTransfer(transfer: transfer),
                )),
          const SizedBox(height: Insets.lg),
          SurfaceCard(
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Icon(Icons.shield_outlined, color: scheme.primary, size: 20),
                const SizedBox(width: Insets.md),
                Expanded(
                  child: Text(
                    'Traffic stays on your network inside a TLS channel pinned to the desktop '
                    'certificate you paired with. No account, no cloud relay, no usage tracking.',
                    style: theme.textTheme.bodySmall?.copyWith(
                      color: scheme.onSurfaceVariant,
                      height: 1.45,
                    ),
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }

  Future<void> _urlDialog(BuildContext context, AppState state) async {
    final controller = TextEditingController();
    final url = await showDialog<String>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Send a link'),
        content: TextField(
          controller: controller,
          autofocus: true,
          keyboardType: TextInputType.url,
          decoration: const InputDecoration(hintText: 'https://example.com'),
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(context), child: const Text('Cancel')),
          FilledButton(
            onPressed: () => Navigator.pop(context, controller.text.trim()),
            child: const Text('Send'),
          ),
        ],
      ),
    );
    controller.dispose();
    if (url == null || url.isEmpty) return;
    await state.sendText(url);
  }
}

class _StatusTile extends StatelessWidget {
  const _StatusTile({
    required this.label,
    required this.value,
    required this.icon,
    required this.active,
  });

  final String label;
  final String value;
  final IconData icon;
  final bool active;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;
    return SurfaceCard(
      padding: const EdgeInsets.all(Insets.md),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(icon, size: 18, color: active ? scheme.primary : scheme.onSurfaceVariant),
          const SizedBox(height: Insets.sm),
          Text(
            value,
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            style: theme.textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w700),
          ),
          Text(
            label,
            style: theme.textTheme.labelSmall?.copyWith(color: scheme.onSurfaceVariant),
          ),
        ],
      ),
    );
  }
}

class _ActionTile extends StatelessWidget {
  const _ActionTile({
    required this.width,
    required this.icon,
    required this.label,
    required this.onTap,
  });

  final double width;
  final IconData icon;
  final String label;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;
    final enabled = onTap != null;
    return SizedBox(
      width: width,
      child: Material(
        color: scheme.surfaceContainerLow,
        borderRadius: BorderRadius.circular(18),
        child: InkWell(
          onTap: onTap,
          borderRadius: BorderRadius.circular(18),
          child: Padding(
            padding: const EdgeInsets.all(Insets.lg),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Icon(icon, color: enabled ? scheme.primary : scheme.onSurfaceVariant),
                const SizedBox(height: Insets.md),
                Text(
                  label,
                  style: theme.textTheme.bodyMedium?.copyWith(
                    fontWeight: FontWeight.w600,
                    color: enabled ? scheme.onSurface : scheme.onSurfaceVariant,
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class _RecentTransfer extends StatelessWidget {
  const _RecentTransfer({required this.transfer});

  final TransferRecord transfer;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;
    final incoming = transfer.direction == TransferDirection.incoming;
    return SurfaceCard(
      padding: const EdgeInsets.symmetric(horizontal: Insets.lg, vertical: Insets.md),
      child: Row(
        children: [
          Icon(
            incoming ? Icons.download_outlined : Icons.upload_outlined,
            size: 20,
            color: scheme.onSurfaceVariant,
          ),
          const SizedBox(width: Insets.md),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  transfer.name,
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: theme.textTheme.bodyMedium?.copyWith(fontWeight: FontWeight.w600),
                ),
                Text(
                  '${formatBytes(transfer.size)} · ${incoming ? 'from PC' : 'to PC'}',
                  style: theme.textTheme.bodySmall?.copyWith(color: scheme.onSurfaceVariant),
                ),
              ],
            ),
          ),
          Text(
            switch (transfer.status) {
              TransferStatus.active => '${(transfer.progress * 100).round()}%',
              TransferStatus.completed => 'Done',
              TransferStatus.failed => 'Failed',
            },
            style: theme.textTheme.labelMedium?.copyWith(
              color: transfer.status == TransferStatus.failed ? scheme.error : scheme.onSurfaceVariant,
            ),
          ),
        ],
      ),
    );
  }
}
