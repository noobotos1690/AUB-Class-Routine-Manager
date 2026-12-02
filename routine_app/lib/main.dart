import 'package:flutter/material.dart';

import 'state.dart';
import 'ui/home.dart';
import 'ui/login_page.dart';
import 'data/models.dart';
import 'ui/theme.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  runApp(const AubRoutineApp());
}

class AubRoutineApp extends StatefulWidget {
  const AubRoutineApp({super.key});

  @override
  State<AubRoutineApp> createState() => _AubRoutineAppState();
}

class _AubRoutineAppState extends State<AubRoutineApp> {
  final RoutineState _state = RoutineState();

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
      builder: (context, _) => MaterialApp(
        title: 'AUB Routine',
        debugShowCheckedModeBanner: false,
        theme: AppTheme.light(),
        darkTheme: AppTheme.dark(),
        themeMode: _state.themeMode,
        home: _state.loading
            ? Scaffold(
                body: Center(
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      const AubLogo(size: 120),
                      const SizedBox(height: 16),
                      Text(appName, style: Theme.of(context).textTheme.titleMedium),
                    ],
                  ),
                ),
              )
            : _state.needsSetup
                ? SetupPage(state: _state)
                : _state.currentUser == null
                    ? LoginPage(state: _state)
                    : _state.currentUser!.mustChangePassword
                        ? ChangePasswordPage(state: _state, forced: true)
                        : HomeScreen(state: _state),
      ),
    );
  }
}
