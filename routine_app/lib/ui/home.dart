import 'package:flutter/material.dart';

import '../data/models.dart';
import '../state.dart';
import 'manage_page.dart';
import 'routine_page.dart';
import 'settings_page.dart';
import 'tests_page.dart';
import 'theme.dart';

class HomeScreen extends StatefulWidget {
  const HomeScreen({super.key, required this.state});

  final RoutineState state;

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  int _index = 0;

  static const _destinations = <(String, IconData, IconData)>[
    ('Routine', Icons.calendar_view_week_outlined, Icons.calendar_view_week),
    ('Tests', Icons.assignment_outlined, Icons.assignment),
    ('Manage', Icons.tune_outlined, Icons.tune),
    ('More', Icons.info_outline, Icons.info),
  ];

  Widget _page(int index) {
    switch (index) {
      case 1:
        return TestsPage(state: widget.state);
      case 2:
        return ManagePage(state: widget.state);
      case 3:
        return SettingsPage(state: widget.state);
      default:
        return RoutinePage(state: widget.state);
    }
  }

  @override
  Widget build(BuildContext context) {
    final wide = MediaQuery.sizeOf(context).width >= 900;
    final body = IndexedStack(index: _index, children: List.generate(4, _page));
    final scheme = Theme.of(context).colorScheme;

    final appBar = AppBar(
      title: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        mainAxisSize: MainAxisSize.min,
        children: [
          const Text(appShort),
          Text(
            '$defaultSemester · CSE',
            style: Theme.of(context).textTheme.bodySmall?.copyWith(
                  color: scheme.onSurfaceVariant,
                ),
          ),
        ],
      ),
      actions: [
        IconButton(
          tooltip: 'Theme: ${widget.state.themeLabel} (tap to switch)',
          icon: Icon(switch (widget.state.themeMode) {
            ThemeMode.light => Icons.light_mode_outlined,
            ThemeMode.dark => Icons.dark_mode_outlined,
            _ => Icons.brightness_auto_outlined,
          }),
          onPressed: widget.state.cycleTheme,
        ),
        IconButton(
          tooltip: 'Log out',
          icon: const Icon(Icons.logout),
          onPressed: () => widget.state.logout(),
        ),
        Padding(
          padding: const EdgeInsets.only(right: Insets.md),
          child: Center(
            child: Container(
              padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
              decoration: BoxDecoration(
                color: scheme.secondaryContainer,
                borderRadius: BorderRadius.circular(999),
              ),
              child: Text(
                widget.state.role.label,
                style: Theme.of(context).textTheme.labelSmall?.copyWith(
                      color: scheme.onSecondaryContainer,
                      fontWeight: FontWeight.w600,
                    ),
              ),
            ),
          ),
        ),
      ],
    );

    if (wide) {
      return Scaffold(
        appBar: appBar,
        body: Row(
          children: [
            NavigationRail(
              selectedIndex: _index,
              onDestinationSelected: (value) => setState(() => _index = value),
              leading: Padding(
                padding: const EdgeInsets.symmetric(vertical: Insets.lg),
                child: Icon(Icons.menu_book_outlined, color: scheme.primary),
              ),
              destinations: [
                for (final (label, icon, selected) in _destinations)
                  NavigationRailDestination(
                    icon: Icon(icon),
                    selectedIcon: Icon(selected),
                    label: Text(label),
                  ),
              ],
            ),
            VerticalDivider(width: 1, color: scheme.outlineVariant.withValues(alpha: 0.4)),
            Expanded(child: body),
          ],
        ),
      );
    }

    return Scaffold(
      appBar: appBar,
      body: body,
      bottomNavigationBar: NavigationBar(
        selectedIndex: _index,
        onDestinationSelected: (value) => setState(() => _index = value),
        destinations: [
          for (final (label, icon, selected) in _destinations)
            NavigationDestination(icon: Icon(icon), selectedIcon: Icon(selected), label: label),
        ],
      ),
    );
  }
}

/// Shared page wrapper so every tab has the same readable measure and padding.
class TabBody extends StatelessWidget {
  const TabBody({super.key, required this.children, this.maxWidth = 980});

  final List<Widget> children;
  final double maxWidth;

  @override
  Widget build(BuildContext context) {
    return Center(
      child: ConstrainedBox(
        constraints: BoxConstraints(maxWidth: maxWidth),
        child: ListView(
          padding: const EdgeInsets.fromLTRB(Insets.lg, Insets.md, Insets.lg, Insets.xxl),
          children: children,
        ),
      ),
    );
  }
}
