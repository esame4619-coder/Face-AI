import 'dart:convert';
import 'package:http/http.dart' as http;
import 'package:shared_preferences/shared_preferences.dart';

/// The app discovers its manager from the repository's public discovery
/// document. A previously verified URL is retained only as an offline fallback.
const String _discoveryUrl =
    'https://raw.githubusercontent.com/esame4619-coder/Face-AI/feature/shorts-studio-research/backend-discovery.json';

String? _verifiedBackendUrl;

bool isValidBackendUrl(String value) {
  final uri = Uri.tryParse(value.trim());
  return uri != null &&
      (uri.scheme == 'http' || uri.scheme == 'https') &&
      uri.host.isNotEmpty &&
      uri.userInfo.isEmpty &&
      uri.query.isEmpty &&
      uri.fragment.isEmpty;
}

Future<String> resolveBackendUrl({bool forceRefresh = false}) async {
  if (!forceRefresh && _verifiedBackendUrl != null) {
    return _verifiedBackendUrl!;
  }

  final prefs = await SharedPreferences.getInstance();
  final savedUrl = (prefs.getString('backend_url') ?? '').trim();
  String discoveredUrl = '';

  try {
    final response = await http
        .get(Uri.parse(_discoveryUrl), headers: const {'Cache-Control': 'no-cache'})
        .timeout(const Duration(seconds: 8));
    if (response.statusCode == 200) {
      final data = jsonDecode(response.body);
      if (data is Map<String, dynamic> &&
          data['status'] == 'online' &&
          data['manager_url'] is String) {
        discoveredUrl = (data['manager_url'] as String).trim();
      }
    }
  } catch (_) {
    // Discovery may be temporarily unavailable; try the last saved URL.
  }

  final candidates = <String>[];
  for (final value in [discoveredUrl, savedUrl]) {
    final normalized = value.replaceFirst(RegExp(r'/+$'), '');
    if (normalized.isNotEmpty &&
        isValidBackendUrl(normalized) &&
        !candidates.contains(normalized)) {
      candidates.add(normalized);
    }
  }

  for (final candidate in candidates) {
    try {
      final response = await http
          .get(Uri.parse('$candidate/health'))
          .timeout(const Duration(seconds: 8));
      if (response.statusCode != 200) continue;
      final data = jsonDecode(response.body);
      if (data is Map<String, dynamic> && data['status'] == 'online') {
        _verifiedBackendUrl = candidate;
        await prefs.setString('backend_url', candidate);
        return candidate;
      }
    } catch (_) {
      // Move to the next candidate rather than pinning a dead manager.
    }
  }

  _verifiedBackendUrl = null;
  return '';
}
