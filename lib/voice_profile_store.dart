import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';

class VoiceProfile {
  final String id;
  final String name;
  final String fileName;
  final String originalFileName;
  final DateTime createdAt;

  const VoiceProfile({
    required this.id,
    required this.name,
    required this.fileName,
    required this.originalFileName,
    required this.createdAt,
  });

  Map<String, Object?> toJson() => {
    'id': id,
    'name': name,
    'file_name': fileName,
    'original_file_name': originalFileName,
    'created_at': createdAt.toUtc().toIso8601String(),
  };

  factory VoiceProfile.fromJson(Map<String, dynamic> json) => VoiceProfile(
    id: json['id'] as String,
    name: json['name'] as String,
    fileName: json['file_name'] as String,
    originalFileName: json['original_file_name'] as String? ?? json['file_name'] as String,
    createdAt: DateTime.parse(json['created_at'] as String),
  );
}

/// Stores voice samples in the app-private documents directory on this device.
/// It deliberately does not upload samples or expose them to a shared backend.
class VoiceProfileStore {
  static const maxSampleBytes = 30 * 1024 * 1024;
  static const _allowedExtensions = {'wav', 'mp3', 'm4a', 'aac', 'ogg', 'flac'};
  final Directory appDocumentsDirectory;

  const VoiceProfileStore(this.appDocumentsDirectory);

  Directory get _directory => Directory(
    '${appDocumentsDirectory.path}${Platform.pathSeparator}voice_profiles',
  );

  File get _manifest => File(
    '${_directory.path}${Platform.pathSeparator}profiles.json',
  );

  Future<List<VoiceProfile>> load() async {
    if (!await _manifest.exists()) return const [];
    final decoded = jsonDecode(await _manifest.readAsString());
    if (decoded is! Map<String, dynamic> || decoded['profiles'] is! List) {
      throw const FormatException('ملف نماذج الصوت المحفوظة غير صالح.');
    }
    final profiles = <VoiceProfile>[];
    for (final item in decoded['profiles'] as List) {
      if (item is! Map<String, dynamic>) continue;
      try {
        final profile = VoiceProfile.fromJson(item);
        // Never trust a path from the manifest; only accept a plain file name.
        if (profile.fileName.isEmpty ||
            profile.fileName.contains('/') ||
            profile.fileName.contains(String.fromCharCode(92)) ||
            !await File('${_directory.path}${Platform.pathSeparator}${profile.fileName}').exists()) {
          continue;
        }
        profiles.add(profile);
      } catch (_) {
        continue;
      }
    }
    profiles.sort((a, b) => b.createdAt.compareTo(a.createdAt));
    return profiles;
  }

  Future<VoiceProfile> save({
    required String name,
    required Uint8List bytes,
    required String originalFileName,
  }) async {
    final cleanName = name.trim();
    if (cleanName.isEmpty || cleanName.length > 40) {
      throw ArgumentError('اسم النموذج مطلوب وبحد أقصى 40 حرفًا.');
    }
    if (bytes.isEmpty || bytes.length > maxSampleBytes) {
      throw ArgumentError('عينة الصوت فارغة أو أكبر من 30 ميجابايت.');
    }
    final extension = originalFileName.contains('.')
        ? originalFileName.split('.').last.toLowerCase()
        : 'wav';
    if (!_allowedExtensions.contains(extension)) {
      throw ArgumentError('صيغة ملف الصوت غير مدعومة.');
    }
    await _directory.create(recursive: true);
    final now = DateTime.now().toUtc();
    final id = now.microsecondsSinceEpoch.toString();
    final fileName = 'voice_$id.$extension';
    final sample = File('${_directory.path}${Platform.pathSeparator}$fileName');
    await sample.writeAsBytes(bytes, flush: true);
    final profile = VoiceProfile(
      id: id,
      name: cleanName,
      fileName: fileName,
      originalFileName: originalFileName.replaceAll(String.fromCharCode(92), '/').split('/').last,
      createdAt: now,
    );
    try {
      final profiles = List<VoiceProfile>.of(await load());
      profiles.insert(0, profile);
      final temp = File('${_manifest.path}.tmp');
      await temp.writeAsString(
        const JsonEncoder.withIndent('  ').convert({
          'version': 1,
          'profiles': profiles.map((item) => item.toJson()).toList(),
        }),
        flush: true,
      );
      await temp.rename(_manifest.path);
      return profile;
    } catch (_) {
      if (await sample.exists()) await sample.delete();
      rethrow;
    }
  }

  Future<Uint8List> readSample(VoiceProfile profile) async {
    if (profile.fileName.isEmpty ||
        profile.fileName.contains('/') ||
        profile.fileName.contains(String.fromCharCode(92))) {
      throw const FormatException('مسار عينة الصوت غير صالح.');
    }
    final file = File('${_directory.path}${Platform.pathSeparator}${profile.fileName}');
    if (!await file.exists()) throw const FileSystemException('عينة الصوت المحفوظة غير موجودة.');
    final size = await file.length();
    if (size == 0 || size > maxSampleBytes) {
      throw const FormatException('عينة الصوت المحفوظة غير صالحة أو أكبر من 30 ميجابايت.');
    }
    final bytes = await file.readAsBytes();
    return bytes;
  }

  Future<void> delete(String id) async {
    final profiles = await load();
    final target = profiles.where((item) => item.id == id).toList();
    if (target.isEmpty) return;
    final sample = File('${_directory.path}${Platform.pathSeparator}${target.first.fileName}');
    if (await sample.exists()) await sample.delete();
    final remaining = profiles.where((item) => item.id != id).toList();
    await _directory.create(recursive: true);
    final temp = File('${_manifest.path}.tmp');
    await temp.writeAsString(
      const JsonEncoder.withIndent('  ').convert({
        'version': 1,
        'profiles': remaining.map((item) => item.toJson()).toList(),
      }),
      flush: true,
    );
    await temp.rename(_manifest.path);
  }
}
