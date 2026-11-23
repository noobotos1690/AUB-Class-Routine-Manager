import 'package:flutter/material.dart';

import '../../app/app.dart';
import '../../app/theme.dart';
import '../../shared/format.dart';

class ClipboardScreen extends StatefulWidget {
  const ClipboardScreen({super.key});

  @override
  State<ClipboardScreen> createState() => _ClipboardScreenState();
}

class _ClipboardScreenState extends State<ClipboardScreen> {
  final TextEditingController _controller = TextEditingController();

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final state = AppScope.of(context);
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;

    return PageScaffold(
      title: 'Clipboard',
      subtitle: state.clipboardSyncing ? 'Syncing with ${state.desktopName ?? 'your PC'}' : 'Paused',
      actions: [
        Switch(
          value: state.settings.clipboardEnabled,
          onChanged: (value) => state.setClipboardEnabled(value),
        ),
      ],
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
                      state.clipboardSyncing ? Icons.sync : Icons.sync_disabled,
                      color: state.clipboardSyncing ? scheme.primary : scheme.onSurfaceVariant,
                    ),
                    const SizedBox(width: Insets.md),
                    Expanded(
                      child: Text(
                        state.clipboardSyncing ? 'Connected' : 'Not syncing',
                        style: theme.textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w600),
                      ),
                    ),
                    StatusPill(
                      label: state.settings.clipboardEnabled ? 'Enabled' : 'Off',
                      active: state.settings.clipboardEnabled,
                    ),
                  ],
                ),
                const SizedBox(height: Insets.sm),
                Text(
                  'Text copied on the PC arrives here automatically and replaces the phone '
                  'clipboard. Sending from the phone is deliberate: Android 10 and later block '
                  'background clipboard reads, so use the button below or the share sheet.',
                  style: theme.textTheme.bodySmall?.copyWith(
                    color: scheme.onSurfaceVariant,
                    height: 1.45,
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(height: Insets.xl),
          const SectionTitle('Send to the desktop'),
          TextField(
            controller: _controller,
            minLines: 3,
            maxLines: 8,
            keyboardType: TextInputType.multiline,
            decoration: const InputDecoration(
              hintText: 'Paste or type something to send…',
              alignLabelWithHint: true,
            ),
          ),
          const SizedBox(height: Insets.md),
          Row(
            children: [
              Expanded(
                child: FilledButton(
                  onPressed: state.connected
                      ? () async {
                          final text = _controller.text;
                          if (text.isEmpty) return;
                          await state.sendText(text);
                          _controller.clear();
                        }
                      : null,
                  child: const Text('Send text'),
                ),
              ),
              const SizedBox(width: Insets.sm),
              Expanded(
                child: OutlinedButton(
                  onPressed: state.connected ? () => state.sendClipboardNow() : null,
                  child: const Text('Use phone clipboard'),
                ),
              ),
            ],
          ),
          if (!state.connected) ...[
            const SizedBox(height: Insets.sm),
            Text(
              'Connect a desktop to send. Anything you send has to be accepted by that desktop.',
              style: theme.textTheme.bodySmall?.copyWith(color: scheme.onSurfaceVariant),
            ),
          ],
          const SizedBox(height: Insets.xl),
          const SectionTitle('Recent items'),
          if (state.clipboardHistory.isEmpty)
            const EmptyState(
              icon: Icons.content_paste_off_outlined,
              title: 'Nothing yet',
              message: 'Items you send or receive while the app is open appear here. '
                  'They are kept in memory only and never written to storage.',
            )
          else
            ...state.clipboardHistory.map(
              (entry) => Padding(
                padding: const EdgeInsets.only(bottom: Insets.sm),
                child: SurfaceCard(
                  padding: const EdgeInsets.all(Insets.md),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        children: [
                          Icon(
                            entry.fromDesktop ? Icons.download_outlined : Icons.upload_outlined,
                            size: 16,
                            color: scheme.onSurfaceVariant,
                          ),
                          const SizedBox(width: Insets.sm),
                          Text(
                            entry.fromDesktop ? 'From PC' : 'From phone',
                            style: theme.textTheme.labelSmall
                                ?.copyWith(color: scheme.onSurfaceVariant),
                          ),
                          const Spacer(),
                          Text(
                            formatRelative(entry.at),
                            style: theme.textTheme.labelSmall
                                ?.copyWith(color: scheme.onSurfaceVariant),
                          ),
                        ],
                      ),
                      const SizedBox(height: Insets.sm),
                      Text(
                        previewOf(entry.text),
                        style: theme.textTheme.bodySmall?.copyWith(height: 1.4),
                      ),
                      const SizedBox(height: Insets.xs),
                      Row(
                        mainAxisAlignment: MainAxisAlignment.end,
                        children: [
                          TextButton(
                            onPressed: () => state.copyToClipboard(entry.text),
                            child: const Text('Copy'),
                          ),
                          TextButton(
                            onPressed: () => state.sendText(entry.text),
                            child: const Text('Send again'),
                          ),
                        ],
                      ),
                    ],
                  ),
                ),
              ),
            ),
        ],
      ),
    );
  }
}
