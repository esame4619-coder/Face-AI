import 'dart:typed_data';

import 'package:flutter_test/flutter_test.dart';
import 'package:image/image.dart' as img;

import '../lib/local_image_enhancer.dart';

void main() {
  test('offline enhancement returns a valid enlarged PNG', () {
    final original = img.Image(width: 24, height: 16);
    img.fill(original, color: img.ColorRgb8(90, 100, 110));
    final input = Uint8List.fromList(img.encodePng(original));

    final output = enhanceImageOffline(input);
    final decoded = img.decodeImage(output);

    expect(decoded, isNotNull);
    expect(decoded!.width, 48);
    expect(decoded.height, 32);
  });

  test('offline enhancement rejects invalid image bytes', () {
    expect(
      () => enhanceImageOffline(Uint8List.fromList([1, 2, 3, 4])),
      throwsFormatException,
    );
  });
}
