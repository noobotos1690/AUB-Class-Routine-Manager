import 'package:flutter/material.dart';

import '../../app/app.dart';
import '../../app/state.dart';
import '../../app/theme.dart';
import '../../shared/format.dart';

class TransfersScreen extends StatelessWidget {
  const TransfersScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final state = AppScope.of(context);
    final active = state.transfers.where((t) => t.status == TransferStatus.active).toList();
    final failed = state.transfers.where((t) => t.status == TransferStatus.failed).toList();
    final done = state.transfers.where((t) => t.status == TransferStatus.completed).toList();

    return PageScaffold(
      title: 'Files',
      subtitle: '${state.transfers.length} this session',
      actions: [
        IconButton(
          tooltip: 'Send files',
          onPressed: () => state.pickAndSendFiles(),
          icon: const Icon(Icons.add),
        ),
      ],
      child: ListView(
        padding: const EdgeInsets.fromLTRB(Insets.lg, Insets.sm, Insets.lg, Insets.xxl),
        children: [
          Row(
            children: [
              Expanded(
                child: FilledButton.tonal(
                  onPressed: () => state.pickAndSendFiles(),
                  child: const Text('Send files from this phone'),
                ),
              ),
            ],
          ),
          const SizedBox(height: Insets.sm),
          Text(
            'Files are streamed in 64 KiB chunks, verified with SHA-256, and only appear as '
            'complete once the checksum matches. A dropped connection deletes the partial file.',
            style: Theme.of(context).textTheme.bodySmall?.copyWith(
                  color: Theme.of(context).colorScheme.onSurfaceVariant,
                ),
          ),
          if (active.isNotEmpty) ...[
            const SizedBox(height: Insets.xl),
            const SectionTitle('In progress'),
            ...active.map((transfer) => _TransferCard(transfer: transfer)),
          ],
          if (failed.isNotEmpty) ...[
            const SizedBox(height: Insets.xl),
            const SectionTitle('Failed'),
            ...failed.map((transfer) => _TransferCard(transfer: transfer)),
          ],
          if (done.isNotEmpty) ...[
            const SizedBox(height: Insets.xl),
            const SectionTitle('Completed'),
            ...done.map((transfer) => _TransferCard(transfer: transfer)),
          ],
          if (state.transfers.isEmpty)
            const EmptyState(
              icon: Icons.folder_open_outlined,
              title: 'No transfers yet',
              message: 'Send a file from this phone, or wait for the desktop to offer one. '
                  'Received files stay in the app folder until you save them.',
            ),
        ],
      ),
    );
  }
}

class _TransferCard extends StatelessWidget {
  const _TransferCard({required this.transfer});

  final TransferRecord transfer;

  @override
  Widget build(BuildContext context) {
    final state = AppScope.of(context);
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;
    final incoming = transfer.direction == TransferDirection.incoming;
    final failed = transfer.status == TransferStatus.failed;

    return Padding(
      padding: const EdgeInsets.only(bottom: Insets.sm),
      child: SurfaceCard(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Icon(
                  incoming ? Icons.download_outlined : Icons.upload_outlined,
                  size: 20,
                  color: failed ? scheme.error : scheme.onSurfaceVariant,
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
                        style: theme.textTheme.bodySmall
                            ?.copyWith(color: scheme.onSurfaceVariant),
                      ),
                    ],
                  ),
                ),
                if (transfer.status == TransferStatus.active && !incoming)
                  TextButton(
                    onPressed: () => state.cancelTransfer(transfer),
                    child: const Text('Cancel'),
                  ),
              ],
            ),
            if (transfer.status == TransferStatus.active) ...[
              const SizedBox(height: Insets.md),
              ClipRRect(
                borderRadius: BorderRadius.circular(999),
                child: LinearProgressIndicator(value: transfer.progress),
              ),
              const SizedBox(height: Insets.xs),
              Text(
                '${(transfer.progress * 100).round()}%',
                style: theme.textTheme.labelSmall?.copyWith(color: scheme.onSurfaceVariant),
              ),
            ],
            if (failed) ...[
              const SizedBox(height: Insets.sm),
              Text(
                transfer.failure ?? 'Transfer failed',
                style: theme.textTheme.bodySmall?.copyWith(color: scheme.error),
              ),
            ],
            if (transfer.status != TransferStatus.active) ...[
              const SizedBox(height: Insets.sm),
              Row(
                mainAxisAlignment: MainAxisAlignment.end,
                children: [
                  if (incoming && transfer.status == TransferStatus.completed)
                    TextButton(
                      onPressed: () => state.saveReceivedFile(transfer),
                      child: const Text('Save to Downloads'),
                    ),
                  if (!incoming && failed)
                    TextButton(
                      onPressed: transfer.path == null ? null : () => state.retryTransfer(transfer),
                      child: const Text('Retry'),
                    ),
                ],
              ),
            ],
          ],
        ),
      ),
    );
  }
}
