import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';

import 'package:flutter_test/flutter_test.dart';
import 'package:face_ai/voice_profile_store.dart';

void main() {
  late Directory temporaryDirectory;
  late VoiceProfileStore store;

  setUp(() async {
    temporaryDirectory = await Directory.systemTemp.createTemp('general-ai-voice-profiles-');
    store = VoiceProfileStore(temporaryDirectory);
  });

  tearDown(() async {
    if (await temporaryDirectory.exists()) {
      await temporaryDirectory.delete(recursive: true);
    }
  });

  test('saves a profile privately and restores its original sample bytes', () async {
    final source = Uint8List.fromList([1, 2, 3, 4, 5]);
    final saved = await store.save(
      name: 'صوتي الأساسي',
      bytes: source,
      originalFileName: 'reference.wav',
    );

    final profiles = await store.load();
    expect(profiles, hasLength(1));
    expect(profiles.single.id, saved.id);
    expect(profiles.single.name, 'صوتي الأساسي');
    expect(await store.readSample(profiles.single), orderedEquals(source));
    expect(saved.fileName, isNot(contains('/')));
  });

  test('deletes the selected profile and its sample file', () async {
    final saved = await store.save(
      name: 'تجربة',
      bytes: Uint8List.fromList([7, 8, 9]),
      originalFileName: 'sample.mp3',
    );
    final sample = File('${temporaryDirectory.path}${Platform.pathSeparator}voice_profiles${Platform.pathSeparator}${saved.fileName}');
    expect(await sample.exists(), isTrue);

    await store.delete(saved.id);

    expect(await store.load(), isEmpty);
    expect(await sample.exists(), isFalse);
  });

  test('ignores manifest entries that try to escape the profile directory', () async {
    final profileDirectory = Directory('${temporaryDirectory.path}${Platform.pathSeparator}voice_profiles');
    await profileDirectory.create(recursive: true);
    await File('${temporaryDirectory.path}${Platform.pathSeparator}outside.wav').writeAsBytes([1, 2]);
    await File('${profileDirectory.path}${Platform.pathSeparator}profiles.json').writeAsString(
      jsonEncode({
        'version': 1,
        'profiles': [{
          'id': 'unsafe',
          'name': 'unsafe',
          'file_name': '../outside.wav',
          'original_file_name': 'outside.wav',
          'created_at': DateTime.now().toUtc().toIso8601String(),
        }],
      }),
    );

    expect(await store.load(), isEmpty);
    await expectLater(
      store.readSample(VoiceProfile(
        id: 'unsafe',
        name: 'unsafe',
        fileName: r'..\\outside.wav',
        originalFileName: 'outside.wav',
        createdAt: DateTime.now().toUtc(),
      )),
      throwsFormatException,
    );
  });

  test('rejects empty names, unsupported formats and oversized samples', () async {
    await expectLater(
      store.save(name: ' ', bytes: Uint8List.fromList([1]), originalFileName: 'a.wav'),
      throwsArgumentError,
    );
    await expectLater(
      store.save(name: 'valid', bytes: Uint8List.fromList([1]), originalFileName: 'a.exe'),
      throwsArgumentError,
    );
    await expectLater(
      store.save(name: 'valid', bytes: Uint8List(VoiceProfileStore.maxSampleBytes + 1), originalFileName: 'a.wav'),
      throwsArgumentError,
    );
  });
}
