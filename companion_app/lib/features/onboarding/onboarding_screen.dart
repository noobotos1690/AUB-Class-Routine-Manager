import 'package:flutter/material.dart';

import '../../app/app.dart';
import '../../app/theme.dart';
import '../../shared/pair_form.dart';

class OnboardingScreen extends StatefulWidget {
  const OnboardingScreen({super.key});

  @override
  State<OnboardingScreen> createState() => _OnboardingScreenState();
}

class _OnboardingScreenState extends State<OnboardingScreen> {
  int _step = 0;

  @override
  Widget build(BuildContext context) {
    final state = AppScope.of(context);
    final scheme = Theme.of(context).colorScheme;

    return Scaffold(
      body: SafeArea(
        child: Center(
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 560),
            child: SingleChildScrollView(
              padding: const EdgeInsets.all(Insets.xl),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Row(
                    children: [
                      Container(
                        width: 40,
                        height: 40,
                        decoration: BoxDecoration(
                          color: scheme.primaryContainer,
                          borderRadius: BorderRadius.circular(12),
                        ),
                        child: Icon(Icons.sync_alt, color: scheme.onPrimaryContainer, size: 22),
                      ),
                      const SizedBox(width: Insets.md),
                      Text(
                        'AUB Companion',
                        style: Theme.of(context).textTheme.titleMedium?.copyWith(
                              fontWeight: FontWeight.w700,
                            ),
                      ),
                      const Spacer(),
                      Text(
                        'Step ${_step + 1} of 3',
                        style: Theme.of(context).textTheme.labelMedium?.copyWith(
                              color: scheme.onSurfaceVariant,
                            ),
                      ),
                    ],
                  ),
                  const SizedBox(height: Insets.xl),
                  AnimatedSwitcher(
                    duration: const Duration(milliseconds: 220),
                    child: switch (_step) {
                      0 => _Welcome(onContinue: () => setState(() => _step = 1)),
                      1 => _Pair(
                          onSubmit: (host, port, code) async {
                            await state.pair(host: host, port: port, code: code);
                            if (mounted) setState(() => _step = 2);
                          },
                        ),
                      _ => _Permissions(
                          onFinish: () {
                            state.finishOnboarding();
                          },
                        ),
                    },
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class _Welcome extends StatelessWidget {
  const _Welcome({required this.onContinue});

  final VoidCallback onContinue;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Column(
      key: const ValueKey('welcome'),
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Text(
          'Your phone and PC,\nside by side.',
          style: theme.textTheme.headlineMedium?.copyWith(
            fontWeight: FontWeight.w700,
            height: 1.15,
            letterSpacing: -0.6,
          ),
        ),
        const SizedBox(height: Insets.md),
        Text(
          'AUB Companion connects this phone directly to the class routine manager on your '
          'Windows PC. Both devices stay on your own network; nothing passes through a server.',
          style: theme.textTheme.bodyLarge?.copyWith(
            color: theme.colorScheme.onSurfaceVariant,
            height: 1.5,
          ),
        ),
        const SizedBox(height: Insets.xl),
        const _Feature(
          icon: Icons.content_paste_go,
          title: 'Clipboard',
          body: 'Send copied text and links in either direction while the app is open.',
        ),
        const _Feature(
          icon: Icons.notifications_active_outlined,
          title: 'Notifications',
          body: 'See phone notifications on the PC and reply where the app supports it.',
        ),
        const _Feature(
          icon: Icons.swap_vert_circle_outlined,
          title: 'Files',
          body: 'Move files both ways with checksums, progress and clear failures.',
        ),
        const SizedBox(height: Insets.xl),
        FilledButton(onPressed: onContinue, child: const Text('Continue')),
        const SizedBox(height: Insets.sm),
        Text(
          'Android keeps clipboard reading, notifications and file access under your control. '
          'The next steps explain each permission before asking for it.',
          style: theme.textTheme.bodySmall?.copyWith(color: theme.colorScheme.onSurfaceVariant),
          textAlign: TextAlign.center,
        ),
      ],
    );
  }
}

class _Feature extends StatelessWidget {
  const _Feature({required this.icon, required this.title, required this.body});

  final IconData icon;
  final String title;
  final String body;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Padding(
      padding: const EdgeInsets.only(bottom: Insets.lg),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(icon, size: 22, color: theme.colorScheme.primary),
          const SizedBox(width: Insets.md),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(title, style: theme.textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w600)),
                const SizedBox(height: 2),
                Text(
                  body,
                  style: theme.textTheme.bodySmall?.copyWith(
                    color: theme.colorScheme.onSurfaceVariant,
                    height: 1.4,
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class _Pair extends StatelessWidget {
  const _Pair({required this.onSubmit});

  final Future<void> Function(String host, int port, String code) onSubmit;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Column(
      key: const ValueKey('pair'),
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Text(
          'Pair with your PC',
          style: theme.textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w700),
        ),
        const SizedBox(height: Insets.sm),
        Text(
          'Start the companion on the desktop, then enter the details it shows. '
          'Pairing exchanges a key once; after that the two devices recognise each other.',
          style: theme.textTheme.bodyMedium?.copyWith(color: theme.colorScheme.onSurfaceVariant),
        ),
        const SizedBox(height: Insets.xl),
        PairingForm(onSubmit: onSubmit),
      ],
    );
  }
}

class _Permissions extends StatelessWidget {
  const _Permissions({required this.onFinish});

  final VoidCallback onFinish;

  @override
  Widget build(BuildContext context) {
    final state = AppScope.of(context);
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;

    return Column(
      key: const ValueKey('permissions'),
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Text(
          'What this app can and cannot do',
          style: theme.textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w700),
        ),
        const SizedBox(height: Insets.md),
        SurfaceCard(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Icon(
                    state.notificationAccess ? Icons.check_circle : Icons.info_outline,
                    color: state.notificationAccess ? scheme.primary : scheme.error,
                    size: 20,
                  ),
                  const SizedBox(width: Insets.sm),
                  Expanded(
                    child: Text(
                      state.notificationAccess
                          ? 'Notification access granted'
                          : 'Notification access not granted',
                      style: theme.textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w600),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: Insets.sm),
              Text(
                'Forwarding notifications needs a system grant. Android does not allow an app '
                'to read notifications any other way, and you can revoke it at any time.',
                style: theme.textTheme.bodySmall?.copyWith(color: scheme.onSurfaceVariant),
              ),
              const SizedBox(height: Insets.md),
              Row(
                children: [
                  TextButton(
                    onPressed: () async {
                      await state.openNotificationSettings();
                      await Future<void>.delayed(const Duration(seconds: 1));
                      await state.refreshNotificationAccess();
                    },
                    child: const Text('Open settings'),
                  ),
                  TextButton(
                    onPressed: () => state.refreshNotificationAccess(),
                    child: const Text('Check again'),
                  ),
                ],
              ),
            ],
          ),
        ),
        const SizedBox(height: Insets.md),
        SurfaceCard(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Icon(Icons.content_paste_off_outlined, size: 20, color: scheme.tertiary),
                  const SizedBox(width: Insets.sm),
                  Text(
                    'Clipboard is send-when-you-tap',
                    style: theme.textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w600),
                  ),
                ],
              ),
              const SizedBox(height: Insets.sm),
              Text(
                'Since Android 10, apps cannot watch the clipboard in the background. Copying '
                'on the PC still lands here automatically; copying on the phone is sent from the '
                'Clipboard screen or the share sheet, by your action.',
                style: theme.textTheme.bodySmall?.copyWith(color: scheme.onSurfaceVariant, height: 1.45),
              ),
            ],
          ),
        ),
        const SizedBox(height: Insets.lg),
        FilledButton(onPressed: onFinish, child: const Text('Open the app')),
        const SizedBox(height: Insets.sm),
        TextButton(
          onPressed: () async {
            await state.refreshNotificationAccess();
          },
          child: const Text('Refresh permission status'),
        ),
      ],
    );
  }
}
