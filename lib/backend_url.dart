import 'dart:convert';

import 'package:http/http.dart' as http;

/// Public, read-only discovery document. It contains no secrets; it only points
/// the app at the currently deployed General AI control plane.
const String backendDiscoveryUrl =
    'https://api.github.com/repos/esame4619-coder/Face-AI/contents/backend-discovery.json?ref=agent%2Fgeneral-ai-branding-release-20261220';

/// Validation for a backend base URL.
bool isValidBackendUrl(String value) {
  final uri = Uri.tryParse(value.trim());
  return uri != null &&
      (uri.scheme == 'http' || uri.scheme == 'https') &&
      uri.host.isNotEmpty &&
      uri.userInfo.isEmpty &&
      uri.query.isEmpty &&
      uri.fragment.isEmpty;
}

/// Resolves the backend from the public discovery document. A previously
/// saved URL is retained only as a backwards-compatible fallback for existing
/// installs; new installs never need to enter a manager URL manually.
Future<String> resolveBackendUrl({
  String? fallbackUrl,
  http.Client? client,
}) async {
  final httpClient = client ?? http.Client();
  try {
    final response = await httpClient
        .get(
          Uri.parse(backendDiscoveryUrl),
          headers: const {
            'Accept': 'application/vnd.github+json',
            'X-GitHub-Api-Version': '2022-11-28',
          },
        )
        .timeout(const Duration(seconds: 8));
    if (response.statusCode == 200) {
      final envelope = jsonDecode(response.body) as Map<String, dynamic>;
      final encoded = envelope['content'];
      if (encoded is String && encoded.trim().isNotEmpty) {
        final normalized = encoded.replaceAll(RegExp(r'\s'), '');
        final document = jsonDecode(utf8.decode(base64.decode(normalized)))
            as Map<String, dynamic>;
        final discovered = (document['manager_url'] ?? '').toString().trim();
        if (discovered.isNotEmpty && isValidBackendUrl(discovered)) {
          return discovered.replaceFirst(RegExp(r'/+$'), '');
        }
      }
    }
  } catch (_) {
    // Keep old installs working if discovery is temporarily unreachable.
  } finally {
    if (client == null) httpClient.close();
  }

  final fallback = (fallbackUrl ?? '').trim().replaceFirst(RegExp(r'/+$'), '');
  if (fallback.isNotEmpty && isValidBackendUrl(fallback)) return fallback;
  throw Exception(
    'خدمة المعالجة المركزية غير متاحة حاليًا. لم يتم نشر عنوان خادم عام بعد؛ '
    'حاول لاحقًا.',
  );
}
