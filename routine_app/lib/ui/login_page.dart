import 'package:flutter/material.dart';

import '../data/models.dart';
import '../state.dart';
import 'backup_flow.dart';
import 'theme.dart';

/// Logo, title and a narrow column for the sign-in style screens.
class _AuthFrame extends StatelessWidget {
  const _AuthFrame({required this.subtitle, required this.children});

  final String subtitle;
  final List<Widget> children;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Scaffold(
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(24),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 400),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  const Center(child: AubLogo(size: 112)),
                  const SizedBox(height: 16),
                  Text(appShort, textAlign: TextAlign.center, style: theme.textTheme.headlineSmall),
                  const SizedBox(height: 4),
                  Text(subtitle, textAlign: TextAlign.center, style: theme.textTheme.bodySmall),
                  const SizedBox(height: 28),
                  ...children,
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class _PasswordField extends StatefulWidget {
  const _PasswordField({required this.controller, required this.label, this.onSubmitted});

  final TextEditingController controller;
  final String label;
  final ValueChanged<String>? onSubmitted;

  @override
  State<_PasswordField> createState() => _PasswordFieldState();
}

class _PasswordFieldState extends State<_PasswordField> {
  bool _obscure = true;

  @override
  Widget build(BuildContext context) {
    return TextField(
      controller: widget.controller,
      obscureText: _obscure,
      autocorrect: false,
      enableSuggestions: false,
      decoration: InputDecoration(
        labelText: widget.label,
        suffixIcon: IconButton(
          tooltip: _obscure ? 'Show password' : 'Hide password',
          icon: Icon(_obscure ? Icons.visibility_off : Icons.visibility),
          onPressed: () => setState(() => _obscure = !_obscure),
        ),
      ),
      onSubmitted: widget.onSubmitted,
    );
  }
}

Widget _busyLabel(bool busy, String label) => busy
    ? const SizedBox(height: 20, width: 20, child: CircularProgressIndicator(strokeWidth: 2))
    : Text(label);

const String _passwordRule = 'At least 10 characters with a letter and a digit.';

/// Login screen shown before any dashboard. Role comes from the account.
class LoginPage extends StatefulWidget {
  const LoginPage({super.key, required this.state});

  final RoutineState state;

  @override
  State<LoginPage> createState() => _LoginPageState();
}

class _LoginPageState extends State<LoginPage> {
  final _username = TextEditingController();
  final _password = TextEditingController();
  String? _error;
  bool _busy = false;

  @override
  void dispose() {
    _username.dispose();
    _password.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    setState(() {
      _error = null;
      _busy = true;
    });
    final error = await widget.state.login(_username.text, _password.text);
    if (!mounted) return;
    setState(() {
      _busy = false;
      _error = error;
    });
  }

  @override
  Widget build(BuildContext context) {
    return _AuthFrame(
      subtitle: university,
      children: [
        TextField(
          controller: _username,
          autocorrect: false,
          textInputAction: TextInputAction.next,
          decoration: const InputDecoration(labelText: 'Username'),
        ),
        const SizedBox(height: 14),
        _PasswordField(controller: _password, label: 'Password', onSubmitted: (_) => _submit()),
        if (_error != null) ...[
          const SizedBox(height: 12),
          ErrorBanner(_error!),
        ],
        const SizedBox(height: 18),
        FilledButton(onPressed: _busy ? null : _submit, child: _busyLabel(_busy, 'Sign in')),
        const SizedBox(height: 10),
        Text(
          'Forgot your password? Ask an administrator to set a new one.',
          textAlign: TextAlign.center,
          style: Theme.of(context).textTheme.bodySmall,
        ),
      ],
    );
  }
}

/// First run on an empty phone: create the first admin, or restore an existing data set.
class SetupPage extends StatefulWidget {
  const SetupPage({super.key, required this.state});

  final RoutineState state;

  @override
  State<SetupPage> createState() => _SetupPageState();
}

class _SetupPageState extends State<SetupPage> {
  final _username = TextEditingController();
  final _password = TextEditingController();
  final _confirm = TextEditingController();
  String? _error;
  bool _busy = false;

  @override
  void dispose() {
    _username.dispose();
    _password.dispose();
    _confirm.dispose();
    super.dispose();
  }

  Future<void> _create() async {
    setState(() {
      _error = null;
      _busy = true;
    });
    final error = await widget.state.setup(_username.text, _password.text, _confirm.text);
    if (!mounted) return;
    setState(() {
      _busy = false;
      _error = error;
    });
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return _AuthFrame(
      subtitle: 'Welcome. This phone has no data yet.',
      children: [
        Text('Create the administrator account', style: theme.textTheme.titleSmall),
        const SizedBox(height: 12),
        TextField(
          controller: _username,
          autocorrect: false,
          decoration: const InputDecoration(labelText: 'Admin username'),
        ),
        const SizedBox(height: 14),
        _PasswordField(controller: _password, label: 'Password'),
        const SizedBox(height: 14),
        _PasswordField(controller: _confirm, label: 'Confirm password', onSubmitted: (_) => _create()),
        const SizedBox(height: 6),
        Text(_passwordRule, style: theme.textTheme.bodySmall),
        if (_error != null) ...[
          const SizedBox(height: 12),
          ErrorBanner(_error!),
        ],
        const SizedBox(height: 18),
        FilledButton(
          onPressed: _busy ? null : _create,
          child: _busyLabel(_busy, 'Create admin and start empty'),
        ),
        const SizedBox(height: 28),
        Text('Already using the app on another phone?', style: theme.textTheme.titleSmall),
        const SizedBox(height: 6),
        Text(
          'Sign in with Google to restore your encrypted backup, or import a data file such '
          'as the demo database. Either way you then sign in with an account stored in it.',
          style: theme.textTheme.bodySmall,
        ),
        const SizedBox(height: 12),
        OutlinedButton.icon(
          onPressed: _busy ? null : () => connectGoogleDrive(context, widget.state),
          icon: const Icon(Icons.add_to_drive_outlined),
          label: const Text('Restore from Google Drive'),
        ),
        const SizedBox(height: 8),
        TextButton.icon(
          onPressed: _busy ? null : () => openDataFile(context, widget.state),
          icon: const Icon(Icons.file_open_outlined),
          label: const Text('Import a data file'),
        ),
      ],
    );
  }
}

/// Change the signed-in user's password. [forced] after an admin set a temporary one.
class ChangePasswordPage extends StatefulWidget {
  const ChangePasswordPage({super.key, required this.state, this.forced = false});

  final RoutineState state;
  final bool forced;

  @override
  State<ChangePasswordPage> createState() => _ChangePasswordPageState();
}

class _ChangePasswordPageState extends State<ChangePasswordPage> {
  final _current = TextEditingController();
  final _next = TextEditingController();
  final _confirm = TextEditingController();
  String? _error;
  bool _busy = false;

  @override
  void dispose() {
    _current.dispose();
    _next.dispose();
    _confirm.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    setState(() {
      _error = null;
      _busy = true;
    });
    final error = await widget.state.changeOwnPassword(_current.text, _next.text, _confirm.text);
    if (!mounted) return;
    setState(() {
      _busy = false;
      _error = error;
    });
    if (error == null && !widget.forced) {
      Navigator.pop(context);
      ScaffoldMessenger.of(context)
          .showSnackBar(const SnackBar(content: Text('Password changed')));
    }
  }

  @override
  Widget build(BuildContext context) {
    final user = widget.state.currentUser;
    final form = <Widget>[
      if (widget.forced)
        Text(
          'Hi ${user?.username}. Your password was set by an administrator. '
          'Choose your own password to continue.',
          style: Theme.of(context).textTheme.bodyMedium,
        ),
      if (widget.forced) const SizedBox(height: 16),
      _PasswordField(controller: _current, label: 'Current password'),
      const SizedBox(height: 14),
      _PasswordField(controller: _next, label: 'New password'),
      const SizedBox(height: 14),
      _PasswordField(controller: _confirm, label: 'Confirm new password', onSubmitted: (_) => _save()),
      const SizedBox(height: 6),
      Text(_passwordRule, style: Theme.of(context).textTheme.bodySmall),
      if (_error != null) ...[
        const SizedBox(height: 12),
        ErrorBanner(_error!),
      ],
      const SizedBox(height: 18),
      FilledButton(onPressed: _busy ? null : _save, child: _busyLabel(_busy, 'Save password')),
      if (widget.forced) ...[
        const SizedBox(height: 8),
        TextButton(onPressed: widget.state.logout, child: const Text('Sign out')),
      ],
    ];
    if (widget.forced) return _AuthFrame(subtitle: 'New password required', children: form);
    return Scaffold(
      appBar: AppBar(title: const Text('Change password')),
      body: ListView(padding: const EdgeInsets.all(Insets.lg), children: form),
    );
  }
}

/// Pick an encrypted data file, unlock it with an account stored inside it and replace the
/// data on this phone.
Future<void> openDataFile(BuildContext context, RoutineState state) async {
  final messenger = ScaffoldMessenger.of(context);
  final PickedFile? picked;
  try {
    picked = await state.pickDataFile();
  } catch (error) {
    messenger.showSnackBar(SnackBar(content: Text('Could not open the file: $error')));
    return;
  }
  if (picked == null || !context.mounted) return;
  final file = picked;
  final imported = await askCredentials(
    context,
    title: 'Unlock data file',
    subtitle: file.name,
    message: 'The file is encrypted. Sign in with an account stored in it. '
        'All data on this phone will be replaced.',
    submit: (username, password) => state.importData(file, username, password),
  );
  if (imported) messenger.showSnackBar(SnackBar(content: Text('Imported ${file.name}')));
}

/// Asks for a username and password and keeps the dialog open, showing the error, until
/// [submit] returns null. Returns true on success.
Future<bool> askCredentials(
  BuildContext context, {
  required String title,
  required String subtitle,
  required String message,
  required Future<String?> Function(String username, String password) submit,
}) async {
  final username = TextEditingController();
  final password = TextEditingController();
  String? error;
  var busy = false;
  final ok = await showDialog<bool>(
    context: context,
    barrierDismissible: false,
    builder: (context) => StatefulBuilder(
      builder: (context, setLocal) {
        Future<void> unlock() async {
          setLocal(() {
            busy = true;
            error = null;
          });
          final problem = await submit(username.text, password.text);
          if (!context.mounted) return;
          if (problem == null) {
            Navigator.pop(context, true);
          } else {
            setLocal(() {
              busy = false;
              error = problem;
            });
          }
        }

        return AlertDialog(
          title: Text(title),
          content: SizedBox(
            width: 400,
            child: SingleChildScrollView(
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Text(subtitle, style: Theme.of(context).textTheme.titleSmall),
                  const SizedBox(height: 6),
                  Text(message, style: Theme.of(context).textTheme.bodySmall),
                  const SizedBox(height: Insets.md),
                  TextField(
                    controller: username,
                    autocorrect: false,
                    decoration: const InputDecoration(labelText: 'Username'),
                  ),
                  const SizedBox(height: Insets.md),
                  _PasswordField(controller: password, label: 'Password', onSubmitted: (_) => unlock()),
                  if (error != null) ...[
                    const SizedBox(height: Insets.md),
                    ErrorBanner(error!),
                  ],
                ],
              ),
            ),
          ),
          actions: [
            TextButton(
              onPressed: busy ? null : () => Navigator.pop(context, false),
              child: const Text('Cancel'),
            ),
            FilledButton(onPressed: busy ? null : unlock, child: _busyLabel(busy, 'Unlock')),
          ],
        );
      },
    ),
  );
  username.dispose();
  password.dispose();
  return ok == true;
}
