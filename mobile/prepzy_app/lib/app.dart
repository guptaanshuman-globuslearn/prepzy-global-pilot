import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import 'config.dart';
import 'screens/accept_terms_screen.dart';
import 'screens/home_shell.dart';
import 'screens/sign_in_screen.dart';
import 'state/app_state.dart';
import 'theme.dart';

/// The root widget. Dependencies (AppConfig, AppState, Repository, DraftStore, LinkOpener) are provided above it
/// by main.dart (or by a test).
class PrepzyApp extends StatelessWidget {
  const PrepzyApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Prepzy',
      debugShowCheckedModeBanner: false,
      theme: buildTheme(Brightness.light),
      darkTheme: buildTheme(Brightness.dark),
      themeMode: ThemeMode.system,
      home: const AuthGate(),
    );
  }
}

/// Chooses the screen from the account state:
///   signed out            -> sign-in (401 from any call lands here)
///   needs updated terms   -> accept-updated-terms (403 legal_reaccept_required from any call lands here)
///   signed in             -> the app
class AuthGate extends StatefulWidget {
  const AuthGate({super.key});

  @override
  State<AuthGate> createState() => _AuthGateState();
}

class _AuthGateState extends State<AuthGate> {
  AuthStatus? _last;

  @override
  Widget build(BuildContext context) {
    final config = context.read<AppConfig>();
    final status = context.select<AppState, AuthStatus>((a) => a.status);

    if (config.missing) return const _MissingConfig();

    // Anything pushed on top (Coming soon, a mistake) must not hide the sign-in or terms screen.
    if (_last != null && _last != status && status != AuthStatus.signedIn) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted) Navigator.of(context).popUntil((r) => r.isFirst);
      });
    }
    _last = status;

    switch (status) {
      case AuthStatus.starting:
        return const Scaffold(
          body: Center(child: CircularProgressIndicator()),
        );
      case AuthStatus.signedOut:
        return const SignInScreen();
      case AuthStatus.needsLegal:
        return const AcceptTermsScreen();
      case AuthStatus.signedIn:
        return const SignedInScope();
    }
  }
}

class _MissingConfig extends StatelessWidget {
  const _MissingConfig();

  @override
  Widget build(BuildContext context) => const Scaffold(
        body: SafeArea(
          child: Padding(
            padding: EdgeInsets.all(24),
            child: Center(
              child: Text(
                'This build has no server address. Build the app with '
                '--dart-define=PREPZY_API_BASE=https://your-server.',
              ),
            ),
          ),
        ),
      );
}
