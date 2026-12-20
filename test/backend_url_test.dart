import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:face_ai/backend_url.dart';

void main() {
  group('isValidBackendUrl', () {
    test('accepts HTTP and HTTPS backend base URLs', () {
      expect(isValidBackendUrl('http://192.168.1.5:8000'), isTrue);
      expect(isValidBackendUrl('https://api.example.com'), isTrue);
      expect(isValidBackendUrl(' https://api.example.com/backend/ '), isTrue);
    });

    test('rejects unsupported schemes and missing hosts', () {
      expect(isValidBackendUrl('ftp://api.example.com'), isFalse);
      expect(isValidBackendUrl('file:///tmp/backend'), isFalse);
      expect(isValidBackendUrl('http:///health'), isFalse);
      expect(isValidBackendUrl('not-a-url'), isFalse);
      expect(isValidBackendUrl(''), isFalse);
    });

    test('rejects embedded credentials, query strings, and fragments', () {
      expect(isValidBackendUrl('https://user:password@api.example.com'), isFalse);
      expect(isValidBackendUrl('https://api.example.com?token=secret'), isFalse);
      expect(isValidBackendUrl('https://api.example.com#health'), isFalse);
    });
  });

  group('resolveBackendUrl', () {
    test('discovers the manager URL from the public registry', () async {
      final document = base64Encode(utf8.encode(
        '{"manager_url":"https://manager.example.com/"}',
      ));
      final client = MockClient((request) async => http.Response(
            utf8.decode(base64.decode(document)),
            200,
          ));

      final resolved = await resolveBackendUrl(client: client);

      expect(resolved, 'https://manager.example.com');
    });

    test('uses the saved legacy URL while registry has no deployment yet', () async {
      final document = base64Encode(utf8.encode('{"manager_url":""}'));
      final client = MockClient((request) async => http.Response(
            utf8.decode(base64.decode(document)),
            200,
          ));

      final resolved = await resolveBackendUrl(
        client: client,
        fallbackUrl: 'https://legacy.example.com/',
      );

      expect(resolved, 'https://legacy.example.com');
    });

    test('fails clearly when neither discovery nor legacy fallback exists', () async {
      final document = base64Encode(utf8.encode('{"manager_url":""}'));
      final client = MockClient((request) async => http.Response(
            utf8.decode(base64.decode(document)),
            200,
          ));

      await expectLater(
        resolveBackendUrl(client: client),
        throwsA(isA<Exception>()),
      );
    });
  });

}
