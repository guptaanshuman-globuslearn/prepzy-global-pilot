import 'package:url_launcher/url_launcher.dart';

/// Opens a web page outside the app. Injected so tests can record the request.
typedef LinkOpener = Future<bool> Function(Uri uri);

Future<bool> openExternally(Uri uri) =>
    launchUrl(uri, mode: LaunchMode.externalApplication);
