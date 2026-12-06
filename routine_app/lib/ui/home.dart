import 'package:flutter/material.dart';

import '../data/models.dart';
import '../report.dart';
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

    final state = widget.state;
    final dept = state.deptId == null ? null : state.department(state.deptId!);
    final appBar = AppBar(
      leading: const Padding(padding: EdgeInsets.all(8), child: AubLogo()),
      title: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        mainAxisSize: MainAxisSize.min,
        children: [
          const Text(appShort),
          Text(
            '$defaultSemester · ${dept?.code ?? 'All departments'}',
            style: Theme.of(context).textTheme.bodySmall?.copyWith(
                  color: scheme.onSurfaceVariant,
                ),
          ),
        ],
      ),
      actions: [
        PopupMenuButton<String>(
          tooltip: 'Department',
          icon: const Icon(Icons.apartment_outlined),
          initialValue: state.deptId ?? '',
          onSelected: (value) => state.setDepartment(value.isEmpty ? null : value),
          itemBuilder: (context) => [
            if (state.role != Role.coordinator)
              const PopupMenuItem(value: '', child: Text('All departments')),
            for (final entry in state.selectableDepartments)
              PopupMenuItem(value: entry.id, child: Text('${entry.code} · ${entry.name}')),
          ],
        ),
        PopupMenuButton<ReportKind>(
          tooltip: 'Print',
          icon: const Icon(Icons.print_outlined),
          onSelected: (kind) async {
            final messenger = ScaffoldMessenger.of(context);
            final error = await state.printReport(kind);
            if (error != null) messenger.showSnackBar(SnackBar(content: Text(error)));
          },
          itemBuilder: (context) => [
            for (final kind in ReportKind.values)
              PopupMenuItem(value: kind, child: Text('Print ${kind.label.toLowerCase()}')),
          ],
        ),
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
              leading: const Padding(
                padding: EdgeInsets.symmetric(vertical: Insets.lg),
                child: AubLogo(size: 48),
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
