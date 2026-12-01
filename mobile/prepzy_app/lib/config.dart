/// Build-time configuration. Nothing is hard-coded: pass
///   --dart-define=PREPZY_API_BASE=https://your-host
/// and optionally
///   --dart-define=PREPZY_WEB_BASE=https://your-website   (defaults to the API base)
class AppConfig {
  const AppConfig({required this.apiBase, required this.webBase});

  final String apiBase;
  final String webBase;

  static const String _api = String.fromEnvironment('PREPZY_API_BASE');
  static const String _web = String.fromEnvironment('PREPZY_WEB_BASE');

  factory AppConfig.fromEnvironment() {
    final api = _trimSlash(_api);
    final web = _web.isEmpty ? api : _trimSlash(_web);
    return AppConfig(apiBase: api, webBase: web);
  }

  /// True when the app was built without PREPZY_API_BASE.
  bool get missing => apiBase.isEmpty;

  Uri webUri(String path) => Uri.parse('$webBase$path');

  Uri get termsUri => webUri('/legal/terms');
  Uri get privacyUri => webUri('/legal/privacy');

  /// The website's Settings page holds the account-erasure flow.
  Uri get accountDeletionUri => webUri('/#settings');

  static String _trimSlash(String s) {
    var out = s.trim();
    while (out.endsWith('/')) {
      out = out.substring(0, out.length - 1);
    }
    return out;
  }
}
