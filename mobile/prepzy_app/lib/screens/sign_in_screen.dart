import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../api/api_exception.dart';
import '../config.dart';
import '../state/app_state.dart';
import '../util/links.dart';
import '../util/validators.dart';
import '../widgets/common.dart';
import '../widgets/password_field.dart';
import 'sign_up_screen.dart';

class SignInScreen extends StatefulWidget {
  const SignInScreen({super.key});

  @override
  State<SignInScreen> createState() => _SignInScreenState();
}

class _SignInScreenState extends State<SignInScreen> {
  final _form = GlobalKey<FormState>();
  final _email = TextEditingController();
  final _password = TextEditingController();
  bool _busy = false;
  ApiException? _error;
  String? _notice;

  @override
  void dispose() {
    _email.dispose();
    _password.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    if (_busy) return;
    if (!(_form.currentState?.validate() ?? false)) return;
    final app = context.read<AppState>();
    setState(() {
      _busy = true;
      _error = null;
      _notice = null;
    });
    try {
      await app.signIn(_email.text, _password.text);
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e);
    }
    if (mounted) setState(() => _busy = false);
  }

  Future<void> _openSignUp() async {
    final message = await Navigator.of(context).push<String>(
      MaterialPageRoute<String>(builder: (_) => const SignUpScreen()),
    );
    if (message != null && mounted) setState(() => _notice = message);
  }

  @override
  Widget build(BuildContext context) {
    final expired = context.select<AppState, bool>((a) => a.sessionExpired);
    final deleted = context.select<AppState, bool>((a) => a.accountDeleted);
    return Scaffold(
      body: SafeArea(
        child: ReadableColumn(
          child: ListView(
            padding: const EdgeInsets.all(20),
            children: [
              const SizedBox(height: 24),
              Semantics(
                header: true,
                child: Text('Prepzy',
                    style: Theme.of(context).textTheme.displaySmall),
              ),
              const SizedBox(height: 4),
              Text('Welcome back. Sign in to pick up where you left off.',
                  style: Theme.of(context).textTheme.bodyLarge),
              const SizedBox(height: 20),
              if (expired)
                const Padding(
                  padding: EdgeInsets.only(bottom: 12),
                  child: Text('Your session ended. Please sign in again.'),
                ),
              if (deleted)
                Padding(
                  padding: const EdgeInsets.only(bottom: 12),
                  child: Semantics(
                    liveRegion: true,
                    child: const Text(
                        'Your account and its data have been deleted from this device and from Prepzy.'),
                  ),
                ),
              if (_notice != null)
                Padding(
                  padding: const EdgeInsets.only(bottom: 12),
                  child: Semantics(liveRegion: true, child: Text(_notice!)),
                ),
              Form(
                key: _form,
                child: AutofillGroup(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      TextFormField(
                        controller: _email,
                        keyboardType: TextInputType.emailAddress,
                        autofillHints: const [AutofillHints.email],
                        autocorrect: false,
                        enableSuggestions: false,
                        textInputAction: TextInputAction.next,
                        validator: Validators.email,
                        decoration: const InputDecoration(labelText: 'Email'),
                      ),
                      const SizedBox(height: 12),
                      PasswordField(
                        controller: _password,
                        validator: (v) => (v == null || v.isEmpty)
                            ? 'Enter your password.'
                            : null,
                        onSubmitted: (_) => _submit(),
                      ),
                    ],
                  ),
                ),
              ),
              const SizedBox(height: 16),
              if (_error != null) ...[
                ErrorPanel(error: _error!, onRetry: _submit),
                const SizedBox(height: 12),
              ],
              FilledButton(
                onPressed: _busy ? null : _submit,
                child: Text(_busy ? 'Signing in...' : 'Sign in'),
              ),
              const SizedBox(height: 8),
              TextButton(
                onPressed: () => context
                    .read<LinkOpener>()(context.read<AppConfig>().webUri('/#forgot')),
                child: const Text('Forgot your password? (opens the website)'),
              ),
              TextButton(
                onPressed: _busy ? null : _openSignUp,
                child: const Text('New here? Create an account'),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
