import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/responsive.dart';
import '../../l10n/strings.dart';
import '../../state/providers.dart';
import '../settings_screen.dart';
import '../widgets/common.dart';

/// Caregiver sign-in / registration. With [leavingChildMode] it is the gate out of child mode.
class LoginScreen extends ConsumerStatefulWidget {
  const LoginScreen({super.key, this.leavingChildMode = false});
  final bool leavingChildMode;

  @override
  ConsumerState<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends ConsumerState<LoginScreen> {
  final _form = GlobalKey<FormState>();
  final _email = TextEditingController();
  final _password = TextEditingController();
  final _name = TextEditingController();
  bool _register = false;
  bool _busy = false;
  String? _error;

  @override
  void dispose() {
    _email.dispose();
    _password.dispose();
    _name.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    if (!(_form.currentState?.validate() ?? false)) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    final session = ref.read(sessionProvider.notifier);
    try {
      if (_register) {
        await session.registerCaregiver(_email.text, _password.text, _name.text);
      } else {
        await session.loginCaregiver(_email.text, _password.text);
      }
      if (widget.leavingChildMode) await session.leaveChildMode();
      if (mounted) Navigator.of(context).popUntil((r) => r.isFirst);
    } catch (e) {
      if (mounted) setState(() => _error = errorText(S.of(context), e));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final s = S.of(context);
    return Scaffold(
      appBar: AppBar(
        title: Text(s.t('caregiverLogin')),
        actions: [if (!widget.leavingChildMode) SettingsAction(builder: (_) => const SettingsScreen())],
      ),
      body: PageBody(
        maxWidth: 480,
        child: Form(
          key: _form,
          child: AutofillGroup(
            child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
              if (_register) ...[
                TextFormField(
                  controller: _name,
                  decoration: InputDecoration(labelText: s.t('displayName')),
                  maxLength: 80,
                  textInputAction: TextInputAction.next,
                ),
                const SizedBox(height: 12),
              ],
              TextFormField(
                key: const ValueKey('login-email'),
                controller: _email,
                keyboardType: TextInputType.emailAddress,
                autofillHints: const [AutofillHints.email],
                textInputAction: TextInputAction.next,
                decoration: InputDecoration(labelText: s.t('email')),
                validator: (v) => (v == null || !RegExp(r'^[^@\s]+@[^@\s]+\.[^@\s]+$').hasMatch(v.trim())) ? s.t('emailInvalid') : null,
              ),
              const SizedBox(height: 12),
              TextFormField(
                key: const ValueKey('login-password'),
                controller: _password,
                obscureText: true,
                autofillHints: const [AutofillHints.password],
                decoration: InputDecoration(labelText: s.t('password'), helperText: _register ? s.t('passwordRule') : null),
                validator: (v) => (v == null || v.isEmpty)
                    ? s.t('required')
                    : (_register && v.length < 10)
                        ? s.t('passwordRule')
                        : null,
                onFieldSubmitted: (_) => _submit(),
              ),
              const SizedBox(height: 20),
              if (_error != null)
                Padding(
                  padding: const EdgeInsets.only(bottom: 12),
                  child: Text(_error!, key: const ValueKey('login-error'), style: TextStyle(color: Theme.of(context).colorScheme.error)),
                ),
              FilledButton(
                key: const ValueKey('login-submit'),
                onPressed: _busy ? null : _submit,
                child: _busy ? const SizedBox(width: 22, height: 22, child: CircularProgressIndicator(strokeWidth: 2)) : Text(_register ? s.t('createAccount') : s.t('signIn')),
              ),
              if (!widget.leavingChildMode)
                TextButton(
                  onPressed: () => setState(() => _register = !_register),
                  child: Text(_register ? s.t('haveAccount') : s.t('needAccount')),
                ),
              const SizedBox(height: 16),
              Text(s.t('disclaimer'), style: Theme.of(context).textTheme.bodySmall),
            ]),
          ),
        ),
      ),
    );
  }
}
