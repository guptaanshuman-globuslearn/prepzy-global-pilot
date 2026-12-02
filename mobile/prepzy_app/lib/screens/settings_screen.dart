import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../api/api_exception.dart';
import '../config.dart';
import '../state/app_state.dart';
import '../util/links.dart';
import '../util/validators.dart';
import '../widgets/common.dart';
import 'coming_soon_screen.dart';
import 'today_screen.dart';

/// Settings: account, privacy and terms (website), research choice (adults), account deletion (website), sign out.
class SettingsScreen extends StatefulWidget {
  const SettingsScreen({super.key});

  @override
  State<SettingsScreen> createState() => _SettingsScreenState();
}

class _SettingsScreenState extends State<SettingsScreen> {
  String? _message;
  bool _busy = false;

  Future<void> _research(bool on) async {
    if (_busy) return;
    final app = context.read<AppState>();
    setState(() {
      _busy = true;
      _message = null;
    });
    try {
      await app.setResearchConsent(on);
    } on ApiException catch (e) {
      if (mounted) setState(() => _message = e.message);
    }
    if (mounted) setState(() => _busy = false);
  }

  Future<void> _confirmSignOut() async {
    final app = context.read<AppState>();
    final yes = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Sign out?'),
        content: const Text(
            'Drafts saved on this device for your account are removed when you sign out.'),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(ctx).pop(false),
            child: const Text('Stay signed in'),
          ),
          FilledButton(
            key: const Key('confirm-sign-out'),
            onPressed: () => Navigator.of(ctx).pop(true),
            child: const Text('Sign out'),
          ),
        ],
      ),
    );
    if (yes == true) await app.signOut();
  }

  @override
  Widget build(BuildContext context) {
    final app = context.watch<AppState>();
    final config = context.read<AppConfig>();
    final open = context.read<LinkOpener>();
    final me = app.me;
    final theme = Theme.of(context);
    final adult = me != null &&
        me.birthYear != null &&
        !Validators.possiblyMinor(me.birthYear, currentYear: DateTime.now().year);

    return ReadableColumn(
      child: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          const Heading('Settings'),
          const SizedBox(height: 12),
          if (me != null) ...[
            Text(me.name.isEmpty ? 'Your account' : me.name,
                style: theme.textTheme.titleMedium),
            Text(me.email, style: theme.textTheme.bodyMedium),
            const SizedBox(height: 12),
            GuardianBanner(me: me),
          ],
          if (me != null && adult)
            SwitchListTile(
              key: const Key('research-switch'),
              contentPadding: EdgeInsets.zero,
              title: const Text('Include my practice records in research'),
              subtitle: const Text(
                  'De-identified: no name, email or working. Off unless you turn it on.'),
              value: me.legal.research,
              onChanged: _busy ? null : _research,
            ),
          if (_message != null)
            Padding(
              padding: const EdgeInsets.symmetric(vertical: 8),
              child: Semantics(liveRegion: true, child: Text(_message!)),
            ),
          const Divider(height: 32),
          _LinkTile(
            icon: Icons.description_outlined,
            title: 'Terms of Service',
            subtitle: 'Opens the website',
            onTap: () => open(config.termsUri),
          ),
          _LinkTile(
            icon: Icons.privacy_tip_outlined,
            title: 'Privacy Notice',
            subtitle: 'Opens the website',
            onTap: () => open(config.privacyUri),
          ),
          _LinkTile(
            icon: Icons.hourglass_empty,
            title: 'Coming soon',
            onTap: () => Navigator.of(context).push(
              MaterialPageRoute<void>(builder: (_) => const ComingSoonScreen()),
            ),
          ),
          _LinkTile(
            key: const Key('delete-account'),
            icon: Icons.delete_outline,
            title: 'Delete my account',
            subtitle: 'Permanently erases your account and practice records.',
            onTap: () => showDialog<void>(
              context: context,
              builder: (_) => _DeleteAccountDialog(app: app),
            ),
          ),
          const Divider(height: 32),
          OutlinedButton.icon(
            key: const Key('sign-out'),
            onPressed: _confirmSignOut,
            icon: const Icon(Icons.logout),
            label: const Text('Sign out'),
          ),
          const SizedBox(height: 16),
          Text('Prepzy app 0.1.0', style: theme.textTheme.bodySmall),
        ],
      ),
    );
  }
}

class _LinkTile extends StatelessWidget {
  const _LinkTile({
    super.key,
    required this.icon,
    required this.title,
    required this.onTap,
    this.subtitle,
  });

  final IconData icon;
  final String title;
  final String? subtitle;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) => ListTile(
        minVerticalPadding: 12,
        contentPadding: EdgeInsets.zero,
        leading: Icon(icon),
        title: Text(title),
        subtitle: subtitle == null ? null : Text(subtitle!),
        onTap: onTap,
      );
}

/// In-app account deletion (App Store 5.1.1(v)). Asks for the password and sends POST /v1/me/erase; nothing happens
/// until the student presses the red button. On success the app returns to sign-in by itself.
class _DeleteAccountDialog extends StatefulWidget {
  const _DeleteAccountDialog({required this.app});

  final AppState app;

  @override
  State<_DeleteAccountDialog> createState() => _DeleteAccountDialogState();
}

class _DeleteAccountDialogState extends State<_DeleteAccountDialog> {
  final _password = TextEditingController();
  bool _busy = false;
  String? _error;

  @override
  void dispose() {
    _password.dispose();
    super.dispose();
  }

  Future<void> _delete() async {
    if (_busy || _password.text.isEmpty) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await widget.app.deleteAccount(_password.text);
      if (mounted) Navigator.of(context).pop();
      return;
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    }
    if (mounted) setState(() => _busy = false);
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: const Text('Delete your account?'),
      content: SingleChildScrollView(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text(
                'This permanently erases your account, practice records and mistakes. It cannot be undone. '
                'Enter your password to confirm.'),
            const SizedBox(height: 12),
            TextField(
              key: const Key('delete-password'),
              controller: _password,
              obscureText: true,
              enabled: !_busy,
              autocorrect: false,
              enableSuggestions: false,
              onSubmitted: (_) => _delete(),
              decoration: const InputDecoration(labelText: 'Password'),
            ),
            if (_error != null)
              Padding(
                padding: const EdgeInsets.only(top: 8),
                child: Semantics(
                  liveRegion: true,
                  child: Text(_error!,
                      style: TextStyle(color: Theme.of(context).colorScheme.error)),
                ),
              ),
          ],
        ),
      ),
      actions: [
        TextButton(
          onPressed: _busy ? null : () => Navigator.of(context).pop(),
          child: const Text('Keep my account'),
        ),
        FilledButton(
          key: const Key('confirm-delete-account'),
          style: FilledButton.styleFrom(
            backgroundColor: Theme.of(context).colorScheme.error,
            foregroundColor: Theme.of(context).colorScheme.onError,
          ),
          onPressed: _busy ? null : _delete,
          child: Text(_busy ? 'Deleting...' : 'Delete everything'),
        ),
      ],
    );
  }
}
