import 'dart:typed_data';

import 'package:image/image.dart' as img;

/// Offline, deterministic photo enhancement for devices without a reachable
/// inference worker. This is classical image processing, not an AI model.
Uint8List enhanceImageOffline(Uint8List input) {
  final decoded = img.decodeImage(input);
  if (decoded == null) {
    throw const FormatException('Unsupported or corrupted image.');
  }

  final pixels = decoded.width * decoded.height;
  if (pixels > 24000000) {
    throw const FormatException('Image exceeds the offline processing limit.');
  }

  final adjusted = img.adjustColor(
    decoded,
    contrast: 1.08,
    saturation: 1.05,
    brightness: 1.02,
  );

  // Enlarge by up to 2x while keeping the longest edge at or below 3000px.
  final scale = [
    2.0,
    3000 / adjusted.width,
    3000 / adjusted.height,
  ].reduce((a, b) => a < b ? a : b);
  final width = (adjusted.width * scale).round().clamp(1, 3000).toInt();
  final height = (adjusted.height * scale).round().clamp(1, 3000).toInt();
  final output = (width == adjusted.width && height == adjusted.height)
      ? adjusted
      : img.copyResize(adjusted, width: width, height: height);

  return Uint8List.fromList(img.encodePng(output));
}
