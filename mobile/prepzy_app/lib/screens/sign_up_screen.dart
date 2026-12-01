import 'dart:async';

import 'package:flutter/gestures.dart';
import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../api/api_exception.dart';
import '../config.dart';
import '../state/app_state.dart';
import '../util/countries.dart';
import '../util/links.dart';
import '../util/validators.dart';
import '../widgets/common.dart';
import '../widgets/password_field.dart';

/// Create an account. The Terms and Privacy checkbox is required (the server answers 422 terms_required without
/// it); the research-consent checkbox is optional and starts off; a guardian email is asked for when the student
/// may be under 18.
class SignUpScreen extends StatefulWidget {
  const SignUpScreen({super.key, this.now});

  /// Injected by tests so "under 18" does not depend on today's date.
  final DateTime? now;

  @override
  State<SignUpScreen> createState() => _SignUpScreenState();
}

class _SignUpScreenState extends State<SignUpScreen> {
  final _form = GlobalKey<FormState>();
  final _name = TextEditingController();
  final _email = TextEditingController();
  final _password = TextEditingController();
  final _birthYear = TextEditingController();
  final _guardian = TextEditingController();
  String _country = '';
  bool _acceptTerms = false;
  bool _research = false;
  bool _termsTouched = false;
  bool _busy = false;
  ApiException? _error;

  late final TapGestureRecognizer _termsTap;
  late final TapGestureRecognizer _privacyTap;

  int get _year => (widget.now ?? DateTime.now()).year;

  bool get _minor => Validators.possiblyMinor(
        Validators.parseBirthYear(_birthYear.text),
        currentYear: _year,
      );

  @override
  void initState() {
    super.initState();
    _termsTap = TapGestureRecognizer()
      ..onTap = () => _open(context.read<AppConfig>().termsUri);
    _privacyTap = TapGestureRecognizer()
      ..onTap = () => _open(context.read<AppConfig>().privacyUri);
    _birthYear.addListener(() => setState(() {}));
  }

  void _open(Uri uri) {
    unawaited(context.read<LinkOpener>()(uri));
  }

  @override
  void dispose() {
    _termsTap.dispose();
    _privacyTap.dispose();
    _name.dispose();
    _email.dispose();
    _password.dispose();
    _birthYear.dispose();
    _guardian.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    if (_busy) return;
    setState(() => _termsTouched = true);
    final valid = _form.currentState?.validate() ?? false;
    if (!valid || Validators.terms(_acceptTerms) != null) return;
    final app = context.read<AppState>();
    final navigator = Navigator.of(context);
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final message = await app.signUp(
        name: _name.text,
        email: _email.text,
        password: _password.text,
        birthYear: Validators.parseBirthYear(_birthYear.text)!,
        country: _country,
        acceptTerms: _acceptTerms,
        researchConsent: _research && !_minor,
        guardianEmail: _minor ? _guardian.text : null,
      );
      if (message != null) {
        // The server wants the address confirmed first: back to sign-in with its message.
        navigator.pop(message);
        return;
      }
      // Signed in: the app's gate now shows the next screen; drop this one.
      navigator.popUntil((route) => route.isFirst);
      return;
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e);
    }
    if (mounted) setState(() => _busy = false);
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final termsError = _termsTouched ? Validators.terms(_acceptTerms) : null;
    final linkStyle = TextStyle(
      color: theme.colorScheme.primary,
      decoration: TextDecoration.underline,
      fontWeight: FontWeight.w600,
    );
    return Scaffold(
      appBar: AppBar(title: const Text('Create your account')),
      body: SafeArea(
        child: ReadableColumn(
          child: ListView(
            padding: const EdgeInsets.all(20),
            children: [
              Form(
                key: _form,
                autovalidateMode: AutovalidateMode.onUserInteraction,
                child: AutofillGroup(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      TextFormField(
                        key: const Key('signup-name'),
                        controller: _name,
                        autofillHints: const [AutofillHints.name],
                        textCapitalization: TextCapitalization.words,
                        textInputAction: TextInputAction.next,
                        validator: Validators.name,
                        decoration:
                            const InputDecoration(labelText: 'Your name'),
                      ),
                      const SizedBox(height: 12),
                      TextFormField(
                        key: const Key('signup-email'),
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
                        key: const Key('signup-password'),
                        controller: _password,
                        label: 'Password',
                        helper: 'At least 8 characters.',
                        autofillHints: const [AutofillHints.newPassword],
                        textInputAction: TextInputAction.next,
                        validator: Validators.password,
                      ),
                      const SizedBox(height: 12),
                      TextFormField(
                        key: const Key('signup-birth-year'),
                        controller: _birthYear,
                        keyboardType: TextInputType.number,
                        textInputAction: TextInputAction.next,
                        validator: (v) =>
                            Validators.birthYear(v, currentYear: _year),
                        decoration: const InputDecoration(
                          labelText: 'Birth year',
                          helperText:
                              'Your birth year decides which features are open to you.',
                          helperMaxLines: 3,
                        ),
                      ),
                      const SizedBox(height: 12),
                      DropdownButtonFormField<String>(
                        key: const Key('signup-country'),
                        // ignore: deprecated_member_use
                        value: _country,
                        isExpanded: true,
                        decoration: const InputDecoration(
                          labelText: 'Country (optional)',
                        ),
                        items: [
                          const DropdownMenuItem<String>(
                            value: '',
                            child: Text('Prefer not to say'),
                          ),
                          for (final c in signUpCountries)
                            DropdownMenuItem<String>(
                              value: c[0],
                              child: Text(c[1]),
                            ),
                        ],
                        onChanged: (v) => setState(() => _country = v ?? ''),
                      ),
                      if (_minor) ...[
                        const SizedBox(height: 12),
                        TextFormField(
                          key: const Key('signup-guardian-email'),
                          controller: _guardian,
                          keyboardType: TextInputType.emailAddress,
                          autocorrect: false,
                          enableSuggestions: false,
                          validator: (v) => Validators.guardianEmail(
                            v,
                            required: true,
                            ownEmail: _email.text,
                          ),
                          decoration: const InputDecoration(
                            labelText: 'Parent or guardian email',
                            helperText:
                                'Students under 18 need a parent or guardian. '
                                'The AI features stay off until your guardian approves them. '
                                'Practice works straight away. After you sign up you can send '
                                'the approval email from Today or Settings.',
                            helperMaxLines: 6,
                          ),
                        ),
                      ],
                    ],
                  ),
                ),
              ),
              const SizedBox(height: 16),
              // Required: ONE wrapped sentence with tappable links.
              Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Checkbox(
                    key: const Key('signup-terms'),
                    value: _acceptTerms,
                    semanticLabel: 'Accept the Terms of Service and the Privacy Notice',
                    onChanged: (v) => setState(() {
                      _acceptTerms = v ?? false;
                      _termsTouched = true;
                    }),
                  ),
                  Expanded(
                    child: Padding(
                      padding: const EdgeInsets.only(top: 12),
                      child: Text.rich(
                        TextSpan(
                          style: theme.textTheme.bodyLarge,
                          children: [
                            const TextSpan(text: 'I accept the '),
                            TextSpan(
                              text: 'Terms of Service',
                              style: linkStyle,
                              recognizer: _termsTap,
                              semanticsLabel: 'Terms of Service, opens the website',
                            ),
                            const TextSpan(text: ' and the '),
                            TextSpan(
                              text: 'Privacy Notice',
                              style: linkStyle,
                              recognizer: _privacyTap,
                              semanticsLabel: 'Privacy Notice, opens the website',
                            ),
                            const TextSpan(text: '.'),
                          ],
                        ),
                      ),
                    ),
                  ),
                ],
              ),
              if (termsError != null)
                Padding(
                  padding: const EdgeInsets.only(left: 12, bottom: 4),
                  child: Semantics(
                    liveRegion: true,
                    child: Text(
                      termsError,
                      key: const Key('signup-terms-error'),
                      style: TextStyle(color: theme.colorScheme.error),
                    ),
                  ),
                ),
              const SizedBox(height: 8),
              // Optional, off by default. Adults only: the server refuses research consent for a possible minor.
              if (!_minor)
                Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Checkbox(
                      key: const Key('signup-research'),
                      value: _research,
                      semanticLabel: 'Optional: include my practice records in research',
                      onChanged: (v) => setState(() => _research = v ?? false),
                    ),
                    Expanded(
                      child: Padding(
                        padding: const EdgeInsets.only(top: 12),
                        child: Text(
                          'Optional: include my de-identified practice records '
                          '(no name, email or working) in research on how students '
                          'fix mistakes. You can turn this off in Settings.',
                          style: theme.textTheme.bodyMedium,
                        ),
                      ),
                    ),
                  ],
                ),
              const SizedBox(height: 16),
              if (_error != null) ...[
                ErrorPanel(error: _error!, onRetry: _submit),
                const SizedBox(height: 12),
              ],
              FilledButton(
                key: const Key('signup-submit'),
                onPressed: _busy ? null : _submit,
                child: Text(_busy ? 'Creating account...' : 'Create account'),
              ),
              const SizedBox(height: 24),
            ],
          ),
        ),
      ),
    );
  }
}
