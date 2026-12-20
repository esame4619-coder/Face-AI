import 'package:flutter_test/flutter_test.dart';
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
}
