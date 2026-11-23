import 'package:flutter/material.dart';

import '../features/clipboard/clipboard_screen.dart';
import '../features/dashboard/dashboard_screen.dart';
import '../features/devices/devices_screen.dart';
import '../features/files/transfers_screen.dart';
import '../features/notifications/notifications_screen.dart';
import '../features/onboarding/onboarding_screen.dart';
import '../features/settings/settings_screen.dart';
import '../core/net/client.dart';
import 'state.dart';
import 'theme.dart';

class AppScope extends InheritedNotifier<AppState> {
  const AppScope({super.key, required AppState state, required super.child})
      : super(notifier: state);

  static AppState of(BuildContext context) {
    final scope = context.dependOnInheritedWidgetOfExactType<AppScope>();
    assert(scope != null, 'AppScope is missing above this widget');
    return scope!.notifier!;
  }
}

class AubCompanionApp extends StatefulWidget {
  const AubCompanionApp({super.key});

  @override
  State<AubCompanionApp> createState() => _AubCompanionAppState();
}

class _AubCompanionAppState extends State<AubCompanionApp> {
  final AppState _state = AppState();

  @override
  void initState() {
    super.initState();
    _state.init();
  }

  @override
  void dispose() {
    _state.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: _state,
      builder: (context, _) {
        return AppScope(
          state: _state,
          child: MaterialApp(
            title: 'AUB Companion',
            debugShowCheckedModeBanner: false,
            theme: AppTheme.light(),
            darkTheme: AppTheme.dark(),
            themeMode: _state.settings.darkMode ? ThemeMode.dark : ThemeMode.light,
            home: _state.loading
                ? const _LaunchScreen()
                : _state.needsOnboarding
                    ? const OnboardingScreen()
                    : const AppShell(),
          ),
        );
      },
    );
  }
}

class _LaunchScreen extends StatelessWidget {
  const _LaunchScreen();

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return Scaffold(
      body: Center(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Container(
              width: 64,
              height: 64,
              decoration: BoxDecoration(
                color: scheme.primaryContainer,
                borderRadius: BorderRadius.circular(20),
              ),
              child: Icon(Icons.sync_alt, color: scheme.onPrimaryContainer, size: 32),
            ),
            const SizedBox(height: Insets.lg),
            Text('AUB Companion', style: Theme.of(context).textTheme.titleMedium),
          ],
        ),
      ),
    );
  }
}

class _Destination {
  const _Destination(this.label, this.icon, this.selectedIcon);

  final String label;
  final IconData icon;
  final IconData selectedIcon;
}

const List<_Destination> _destinations = <_Destination>[
  _Destination('Home', Icons.space_dashboard_outlined, Icons.space_dashboard),
  _Destination('Devices', Icons.devices_outlined, Icons.devices),
  _Destination('Clipboard', Icons.content_paste_outlined, Icons.content_paste),
  _Destination('Alerts', Icons.notifications_outlined, Icons.notifications),
  _Destination('Files', Icons.swap_vert_outlined, Icons.swap_vert),
  _Destination('Settings', Icons.tune_outlined, Icons.tune),
];

class AppShell extends StatefulWidget {
  const AppShell({super.key});

  @override
  State<AppShell> createState() => _AppShellState();
}

class _AppShellState extends State<AppShell> {
  int _index = 0;

  Widget _screen(int index) {
    switch (index) {
      case 1:
        return const DevicesScreen();
      case 2:
        return const ClipboardScreen();
      case 3:
        return const NotificationsScreen();
      case 4:
        return const TransfersScreen();
      case 5:
        return const SettingsScreen();
      default:
        return DashboardScreen(onOpenTab: (target) => setState(() => _index = target));
    }
  }

  void _showNotice(AppState state) {
    final notice = state.notice;
    if (notice == null) return;
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) return;
      ScaffoldMessenger.of(context)
        ..hideCurrentSnackBar()
        ..showSnackBar(SnackBar(content: Text(notice)));
      state.clearNotice();
    });
  }

  @override
  Widget build(BuildContext context) {
    final state = AppScope.of(context);
    _showNotice(state);

    final compact = MediaQuery.sizeOf(context).width < 840;
    final body = IndexedStack(index: _index, children: List.generate(6, _screen));

    if (compact) {
      return Scaffold(
        body: SafeArea(child: body),
        bottomNavigationBar: NavigationBar(
          selectedIndex: _index,
          onDestinationSelected: (value) => setState(() => _index = value),
          destinations: [
            for (final destination in _destinations)
              NavigationDestination(
                icon: Icon(destination.icon),
                selectedIcon: Icon(destination.selectedIcon),
                label: destination.label,
              ),
          ],
        ),
      );
    }

    return Scaffold(
      body: SafeArea(
        child: Row(
          children: [
            NavigationRail(
              selectedIndex: _index,
              onDestinationSelected: (value) => setState(() => _index = value),
              leading: Padding(
                padding: const EdgeInsets.symmetric(vertical: Insets.lg),
                child: Icon(Icons.sync_alt, color: Theme.of(context).colorScheme.primary),
              ),
              destinations: [
                for (final destination in _destinations)
                  NavigationRailDestination(
                    icon: Icon(destination.icon),
                    selectedIcon: Icon(destination.selectedIcon),
                    label: Text(destination.label),
                  ),
              ],
            ),
            VerticalDivider(
              width: 1,
              color: Theme.of(context).colorScheme.outlineVariant.withValues(alpha: 0.4),
            ),
            Expanded(child: body),
          ],
        ),
      ),
    );
  }
}

/// Shared page chrome: title, optional status line, and a width-limited body.
class PageScaffold extends StatelessWidget {
  const PageScaffold({
    super.key,
    required this.title,
    required this.child,
    this.subtitle,
    this.actions,
    this.maxWidth = 920,
  });

  final String title;
  final String? subtitle;
  final List<Widget>? actions;
  final Widget child;
  final double maxWidth;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Scaffold(
      backgroundColor: Colors.transparent,
      appBar: AppBar(
        title: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          mainAxisSize: MainAxisSize.min,
          children: [
            Text(title),
            if (subtitle != null)
              Text(
                subtitle!,
                style: theme.textTheme.bodySmall?.copyWith(
                  color: theme.colorScheme.onSurfaceVariant,
                ),
              ),
          ],
        ),
        actions: actions,
      ),
      body: Center(
        child: ConstrainedBox(
          constraints: BoxConstraints(maxWidth: maxWidth),
          child: child,
        ),
      ),
    );
  }
}

/// Connection banner reused by several screens.
class ConnectionBanner extends StatelessWidget {
  const ConnectionBanner({super.key});

  @override
  Widget build(BuildContext context) {
    final state = AppScope.of(context);
    final scheme = Theme.of(context).colorScheme;
    final connected = state.phase == ConnectionPhase.connected;
    final label = switch (state.phase) {
      ConnectionPhase.connected => 'Connected',
      ConnectionPhase.connecting => 'Connecting',
      ConnectionPhase.error => 'Connection problem',
      ConnectionPhase.idle => 'Not connected',
    };

    return SurfaceCard(
      padding: const EdgeInsets.symmetric(horizontal: Insets.lg, vertical: Insets.md),
      child: Row(
        children: [
          Container(
            width: 10,
            height: 10,
            decoration: BoxDecoration(
              shape: BoxShape.circle,
              color: connected ? scheme.primary : scheme.error,
            ),
          ),
          const SizedBox(width: Insets.md),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  state.desktopName ?? state.activeDevice?.name ?? 'No desktop paired',
                  style: Theme.of(context).textTheme.titleSmall?.copyWith(
                        fontWeight: FontWeight.w600,
                      ),
                ),
                Text(
                  connected
                      ? 'Local network · encrypted'
                      : state.connectionError ?? label,
                  maxLines: 2,
                  overflow: TextOverflow.ellipsis,
                  style: Theme.of(context).textTheme.bodySmall?.copyWith(
                        color: scheme.onSurfaceVariant,
                      ),
                ),
              ],
            ),
          ),
          if (connected)
            TextButton(
              onPressed: () => state.disconnect(),
              child: const Text('Disconnect'),
            )
          else
            TextButton(
              onPressed: state.activeDevice == null ? null : () => state.connectActive(),
              child: const Text('Connect'),
            ),
        ],
      ),
    );
  }
}
