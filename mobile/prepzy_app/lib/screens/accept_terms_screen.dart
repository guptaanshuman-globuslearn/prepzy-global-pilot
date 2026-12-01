import 'package:flutter/gestures.dart';
import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../api/api_exception.dart';
import '../config.dart';
import '../state/app_state.dart';
import '../util/links.dart';
import '../widgets/common.dart';

/// Shown when the server answers 403 `legal_reaccept_required` from any signed-in route, or when GET /v1/me lists
/// documents in `legal.required`. The student reads the documents on the website and accepts with
/// POST /v1/me/legal; nothing else in the app works until then.
class AcceptTermsScreen extends StatefulWidget {
  const AcceptTermsScreen({super.key});

  @override
  State<AcceptTermsScreen> createState() => _AcceptTermsScreenState();
}

class _AcceptTermsScreenState extends State<AcceptTermsScreen> {
  bool _checked = false;
  bool _busy = false;
  ApiException? _error;
  late final TapGestureRecognizer _termsTap;
  late final TapGestureRecognizer _privacyTap;

  @override
  void initState() {
    super.initState();
    _termsTap = TapGestureRecognizer()
      ..onTap = () => context.read<LinkOpener>()(context.read<AppConfig>().termsUri);
    _privacyTap = TapGestureRecognizer()
      ..onTap =
          () => context.read<LinkOpener>()(context.read<AppConfig>().privacyUri);
  }

  @override
  void dispose() {
    _termsTap.dispose();
    _privacyTap.dispose();
    super.dispose();
  }

  Future<void> _accept() async {
    if (!_checked || _busy) return;
    final app = context.read<AppState>();
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await app.acceptUpdatedTerms();
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e);
    }
    if (mounted) setState(() => _busy = false);
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final first = context.select<AppState, bool>(
        (a) => a.me?.legal.firstTime ?? false);
    final linkStyle = TextStyle(
      color: theme.colorScheme.primary,
      decoration: TextDecoration.underline,
      fontWeight: FontWeight.w600,
    );
    return Scaffold(
      appBar: AppBar(
        title: Text(first ? 'Terms and Privacy' : 'Updated terms'),
        automaticallyImplyLeading: false,
      ),
      body: SafeArea(
        child: ReadableColumn(
          child: ListView(
            padding: const EdgeInsets.all(20),
            children: [
              Text(
                first
                    ? 'Before you start, please read and accept our Terms and Privacy Notice.'
                    : 'We have updated our Terms of Service and Privacy Notice. '
                        'Please read and accept them to keep using Prepzy.',
                style: theme.textTheme.bodyLarge,
              ),
              const SizedBox(height: 20),
              Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Checkbox(
                    key: const Key('accept-checkbox'),
                    value: _checked,
                    semanticLabel: 'Accept the Terms of Service and the Privacy Notice',
                    onChanged: (v) => setState(() => _checked = v ?? false),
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
              const SizedBox(height: 16),
              if (_error != null) ...[
                ErrorPanel(error: _error!, onRetry: _accept),
                const SizedBox(height: 12),
              ],
              FilledButton(
                key: const Key('accept-button'),
                onPressed: (_checked && !_busy) ? _accept : null,
                child: Text(_busy ? 'Saving...' : 'I accept'),
              ),
              const SizedBox(height: 8),
              TextButton(
                onPressed: _busy ? null : () => context.read<AppState>().signOut(),
                child: const Text('Sign out instead'),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
