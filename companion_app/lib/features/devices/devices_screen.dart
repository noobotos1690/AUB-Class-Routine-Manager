import 'package:flutter/material.dart';

import '../../app/app.dart';
import '../../app/state.dart';
import '../../app/theme.dart';
import '../../core/net/client.dart';
import '../../shared/format.dart';
import '../../shared/pair_form.dart';

class DevicesScreen extends StatelessWidget {
  const DevicesScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final state = AppScope.of(context);
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;
    final active = state.activeDevice;

    return PageScaffold(
      title: 'Devices',
      subtitle: '${state.settings.devices.length} paired',
      actions: [
        IconButton(
          tooltip: 'Pair a desktop',
          onPressed: () => showPairDialog(context),
          icon: const Icon(Icons.add_link),
        ),
      ],
      child: ListView(
        padding: const EdgeInsets.fromLTRB(Insets.lg, Insets.sm, Insets.lg, Insets.xxl),
        children: [
          const ConnectionBanner(),
          const SizedBox(height: Insets.xl),
          if (active == null)
            EmptyState(
              icon: Icons.devices_other,
              title: 'No desktop paired',
              message: 'Pair the companion on your Windows PC to start syncing.',
              action: FilledButton(
                onPressed: () => showPairDialog(context),
                child: const Text('Pair a desktop'),
              ),
            )
          else ...[
            const SectionTitle('This desktop'),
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
                          color: scheme.secondaryContainer,
                          borderRadius: BorderRadius.circular(14),
                        ),
                        child: Icon(Icons.desktop_windows_outlined, color: scheme.onSecondaryContainer),
                      ),
                      const SizedBox(width: Insets.md),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              active.name,
                              style: theme.textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w700),
                            ),
                            Text(
                              '${active.host}:${active.port}',
                              style: theme.textTheme.bodySmall?.copyWith(color: scheme.onSurfaceVariant),
                            ),
                          ],
                        ),
                      ),
                      StatusPill(
                        label: state.connected ? 'Online' : 'Offline',
                        active: state.connected,
                      ),
                    ],
                  ),
                  const SizedBox(height: Insets.lg),
                  _DetailRow(label: 'Certificate', value: shortFingerprint(active.fingerprint)),
                  _DetailRow(label: 'Last seen', value: formatRelative(active.lastSeen)),
                  _DetailRow(label: 'Protocol', value: 'AUB Companion v1 · TLS pinned'),
                  const SizedBox(height: Insets.lg),
                  Row(
                    children: [
                      FilledButton.tonal(
                        onPressed: state.connected
                            ? () => state.disconnect()
                            : () => state.connectActive(),
                        child: Text(state.connected ? 'Disconnect' : 'Connect'),
                      ),
                      const SizedBox(width: Insets.sm),
                      TextButton(
                        onPressed: () => _forget(context, state, active.clientId),
                        style: TextButton.styleFrom(foregroundColor: scheme.error),
                        child: const Text('Forget'),
                      ),
                    ],
                  ),
                ],
              ),
            ),
            const SizedBox(height: Insets.xl),
            SectionTitle(
              'Other paired desktops',
              trailing: TextButton(
                onPressed: () => showPairDialog(context),
                child: const Text('Pair new'),
              ),
            ),
            if (state.settings.devices.length <= 1)
              Text(
                'Only this desktop is paired. Pairing another PC adds a separate certificate and token.',
                style: theme.textTheme.bodySmall?.copyWith(color: scheme.onSurfaceVariant),
              )
            else
              ...state.settings.devices.where((d) => d.clientId != active.clientId).map(
                    (device) => Padding(
                      padding: const EdgeInsets.only(bottom: Insets.sm),
                      child: SurfaceCard(
                        padding: const EdgeInsets.symmetric(
                          horizontal: Insets.lg,
                          vertical: Insets.md,
                        ),
                        child: Row(
                          children: [
                            Icon(Icons.desktop_windows_outlined, color: scheme.onSurfaceVariant),
                            const SizedBox(width: Insets.md),
                            Expanded(
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Text(device.name, style: theme.textTheme.bodyMedium),
                                  Text(
                                    '${device.host}:${device.port}',
                                    style: theme.textTheme.bodySmall
                                        ?.copyWith(color: scheme.onSurfaceVariant),
                                  ),
                                ],
                              ),
                            ),
                            IconButton(
                              tooltip: 'Forget',
                              onPressed: () => _forget(context, state, device.clientId),
                              icon: const Icon(Icons.delete_outline),
                            ),
                          ],
                        ),
                      ),
                    ),
                  ),
          ],
        ],
      ),
    );
  }

  Future<void> _forget(BuildContext context, AppState state, String clientId) async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Forget this desktop?'),
        content: const Text(
          'The pairing token is deleted from this phone and the desktop must approve a new code '
          'before this phone can connect again.',
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(context, false), child: const Text('Cancel')),
          FilledButton(onPressed: () => Navigator.pop(context, true), child: const Text('Forget')),
        ],
      ),
    );
    if (confirmed == true) await state.forgetDevice(clientId);
  }
}

class _DetailRow extends StatelessWidget {
  const _DetailRow({required this.label, required this.value});

  final String label;
  final String value;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Padding(
      padding: const EdgeInsets.only(bottom: Insets.sm),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          SizedBox(
            width: 108,
            child: Text(
              label,
              style: theme.textTheme.bodySmall?.copyWith(
                color: theme.colorScheme.onSurfaceVariant,
              ),
            ),
          ),
          Expanded(
            child: Text(
              value,
              style: theme.textTheme.bodySmall?.copyWith(fontWeight: FontWeight.w600),
            ),
          ),
        ],
      ),
    );
  }
}

Future<void> showPairDialog(BuildContext context) async {
  final state = AppScope.of(context);
  await showModalBottomSheet<void>(
    context: context,
    isScrollControlled: true,
    showDragHandle: true,
    builder: (sheetContext) {
      return Padding(
        padding: EdgeInsets.only(
          left: Insets.lg,
          right: Insets.lg,
          bottom: MediaQuery.viewInsetsOf(sheetContext).bottom + Insets.lg,
          top: Insets.sm,
        ),
        child: SingleChildScrollView(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            mainAxisSize: MainAxisSize.min,
            children: [
              Text(
                'Pair a desktop',
                style: Theme.of(sheetContext).textTheme.titleLarge?.copyWith(
                      fontWeight: FontWeight.w700,
                    ),
              ),
              const SizedBox(height: Insets.lg),
              PairingForm(
                onSubmit: (host, port, code) async {
                  await state.pair(host: host, port: port, code: code);
                  if (sheetContext.mounted) Navigator.pop(sheetContext);
                  if (state.phase == ConnectionPhase.connected) {
                    state.finishOnboarding();
                  }
                },
              ),
            ],
          ),
        ),
      );
    },
  );
}
