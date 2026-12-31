import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';
// ignore: deprecated_member_use
import 'package:flutter/material.dart';
import 'package:image_picker/image_picker.dart';
import 'package:file_picker/file_picker.dart';
import 'package:video_player/video_player.dart';
import 'package:http/http.dart' as http;
import 'package:path_provider/path_provider.dart';
import 'package:share_plus/share_plus.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'video_planner.dart';
import 'voice_profile_store.dart';
import 'backend_url.dart';
import 'local_image_enhancer.dart';

void main() {
  runApp(const GeneralAI());
}

class GeneralAI extends StatelessWidget {
  const GeneralAI({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      debugShowCheckedModeBanner: false,
      title: 'General AI',
      theme: ThemeData(
        brightness: Brightness.dark,
        scaffoldBackgroundColor: const Color(0xFF10121D),
        colorScheme: ColorScheme.fromSeed(
          seedColor: const Color(0xFF8B5CF6),
          brightness: Brightness.dark,
        ),
        useMaterial3: true,
      ),
      home: const HomeScreen(),
    );
  }
}

// الشاشة الرئيسية

class HomeScreen extends StatefulWidget {
  const HomeScreen({super.key});

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  int selectedIndex = 0;

  final List<Widget> pages = const [
    HomePage(),
    MyWorksPage(),
    SettingsPage(),
  ];

  @override
  Widget build(BuildContext context) {
    return Directionality(
      textDirection: TextDirection.rtl,
      child: Scaffold(
        body: pages[selectedIndex],
        bottomNavigationBar: NavigationBar(
          selectedIndex: selectedIndex,
          backgroundColor: const Color(0xFF191B2B),
          indicatorColor: const Color(0xFF7048C8),
          onDestinationSelected: (index) {
            setState(() => selectedIndex = index);
          },
          destinations: const [
            NavigationDestination(
              icon: Icon(Icons.home_outlined),
              selectedIcon: Icon(Icons.home),
              label: 'الرئيسية',
            ),
            NavigationDestination(
              icon: Icon(Icons.folder_outlined),
              selectedIcon: Icon(Icons.folder),
              label: 'أعمالي',
            ),
            NavigationDestination(
              icon: Icon(Icons.settings_outlined),
              selectedIcon: Icon(Icons.settings),
              label: 'الإعدادات',
            ),
          ],
        ),
      ),
    );
  }
}

// الصفحة الرئيسية

class HomePage extends StatelessWidget {
  const HomePage({super.key});

  final List<Map<String, dynamic>> tools = const [
    {
      'name': 'مساعد صناعة الفيديو',
      'description': 'فكرة وسيناريو ومشاهد وبرومبتات وTimeline',
      'icon': Icons.video_settings,
      'color': Color(0xFF14B8A6),
      'type': 'planner',
    },
    {
      'name': 'تبديل الوجوه',
      'description': 'تبديل الوجوه في الصور',
      'icon': Icons.face_retouching_natural,
      'color': Color(0xFF8B5CF6),
      'type': 'faceswap',
    },
    {
      'name': 'استوديو الفيديو',
      'description': 'تبديل الوجه داخل فيديو MP4 أو MOV',
      'icon': Icons.movie_creation,
      'color': Color(0xFFEC4899),
      'type': 'video',
    },
    {
      'name': 'استنساخ الأصوات',
      'description': 'استنساخ صوت من عينة تملك إذن استخدامها',
      'status': 'يتطلب محركًا متصلًا',
      'icon': Icons.record_voice_over,
      'color': Color(0xFF06B6D4),
      'type': 'voice',
    },
    {
      'name': 'تغيير الأصوات',
      'description': 'حوّل التسجيل إلى فئة صوت رجل أو امرأة أو طفل مع اختيار الطابع الصوتي',
      'icon': Icons.graphic_eq,
      'color': Color(0xFF10B981),
      'type': 'changevoice',
    },
    {
      'name': 'صناعة الأغاني',
      'description': 'توليد أغنية كاملة من وصفك وكلماتك',
      'status': 'يتطلب محركًا متصلًا',
      'icon': Icons.music_note,
      'color': Color(0xFFF59E0B),
      'type': 'music',
    },
    {
      'name': 'تحسين الصور',
      'description': 'تحسين أساسي أو EDSR AI x2 عند توفر النموذج',
      'icon': Icons.auto_awesome,
      'color': Color(0xFF3B82F6),
      'type': 'enhance',
    },
  ];

  @override
  Widget build(BuildContext context) {
    return SafeArea(
      child: CustomScrollView(
        slivers: [
          SliverToBoxAdapter(
            child: Padding(
              padding: const EdgeInsets.all(20),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Text(
                    'General AI',
                    style: TextStyle(
                      fontSize: 28,
                      fontWeight: FontWeight.bold,
                    ),
                  ),
                  const SizedBox(height: 8),
                  const Text(
                    'عالمك الإبداعي بين إيديك',
                    style: TextStyle(
                      color: Colors.white60,
                      fontSize: 16,
                    ),
                  ),
                  const SizedBox(height: 25),
                  Container(
                    width: double.infinity,
                    padding: const EdgeInsets.all(22),
                    decoration: BoxDecoration(
                      borderRadius: BorderRadius.circular(22),
                      gradient: const LinearGradient(
                        colors: [
                          Color(0xFF7048C8),
                          Color(0xFF252A55),
                        ],
                      ),
                    ),
                    child: const Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Icon(Icons.auto_awesome, size: 35),
                        SizedBox(height: 12),
                        Text(
                          'General AI',
                          style: TextStyle(
                            fontSize: 21,
                            fontWeight: FontWeight.bold,
                          ),
                        ),
                        SizedBox(height: 7),
                        Text(
                          'اصنع صورك وفيديوهاتك وأصواتك بطريقتك.',
                          style: TextStyle(fontSize: 14),
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(height: 28),
                  const Text(
                    'أدواتك الإبداعية',
                    style: TextStyle(
                      fontSize: 21,
                      fontWeight: FontWeight.bold,
                    ),
                  ),
                  const SizedBox(height: 16),
                ],
              ),
            ),
          ),
          SliverPadding(
            padding: const EdgeInsets.symmetric(horizontal: 16),
            sliver: SliverGrid(
              delegate: SliverChildBuilderDelegate(
                (context, index) {
                  final tool = tools[index];

                  return InkWell(
                    borderRadius: BorderRadius.circular(20),
                    onTap: () {
                      openTool(context, tool['type']);
                    },
                    child: Container(
                      padding: const EdgeInsets.all(16),
                      decoration: BoxDecoration(
                        color: const Color(0xFF1B1E2E),
                        borderRadius: BorderRadius.circular(20),
                        border: Border.all(color: Colors.white10),
                      ),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Icon(
                            tool['icon'],
                            color: tool['color'],
                            size: 35,
                          ),
                          const Spacer(),
                          if (tool['status'] != null) ...[
                            Align(
                              alignment: Alignment.centerLeft,
                              child: Container(
                                padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 4),
                                decoration: BoxDecoration(
                                  color: Colors.amber.withValues(alpha: 0.14),
                                  borderRadius: BorderRadius.circular(20),
                                  border: Border.all(color: Colors.amber.withValues(alpha: 0.35)),
                                ),
                                child: Text(
                                  tool['status'],
                                  style: const TextStyle(color: Colors.amber, fontSize: 10, fontWeight: FontWeight.bold),
                                ),
                              ),
                            ),
                            const SizedBox(height: 6),
                          ],
                          Text(
                            tool['name'],
                            style: const TextStyle(
                              fontWeight: FontWeight.bold,
                              fontSize: 16,
                            ),
                          ),
                          const SizedBox(height: 6),
                          Text(
                            tool['description'],
                            style: const TextStyle(
                              color: Colors.white54,
                              fontSize: 11,
                            ),
                          ),
                        ],
                      ),
                    ),
                  );
                },
                childCount: tools.length,
              ),
              gridDelegate:
                  const SliverGridDelegateWithFixedCrossAxisCount(
                crossAxisCount: 2,
                mainAxisSpacing: 14,
                crossAxisSpacing: 14,
                childAspectRatio: 1.12,
              ),
            ),
          ),
          const SliverToBoxAdapter(
            child: SizedBox(height: 30),
          ),
        ],
      ),
    );
  }

  void openTool(BuildContext context, String type) {
    if (type == 'planner') {
      Navigator.push(context, MaterialPageRoute(builder: (_) => const VideoPlannerPage()));
    } else if (type == 'faceswap') {
      Navigator.push(
        context,
        MaterialPageRoute(
          builder: (_) => const FaceSwapStudio(),
        ),
      );
    } else if (type == 'enhance') {
      Navigator.push(
        context,
        MaterialPageRoute(
          builder: (_) => const ImageStudio(enhance: true),
        ),
      );
    } else if (type == 'video') {
      Navigator.push(
        context,
        MaterialPageRoute(
          builder: (_) => const VideoFaceSwapStudio(),
        ),
      );
    } else {
      final names = {
        'voice': 'استنساخ الأصوات',
        'changevoice': 'تغيير الأصوات',
        'music': 'صناعة الأغاني',
      };

      Navigator.push(
        context,
        MaterialPageRoute(
          builder: (_) => AudioStudioPage(mode: type, title: names[type]!),
        ),
      );
    }
  }
}

// استوديو تبديل الوجوه

class FaceSwapStudio extends StatefulWidget {
  const FaceSwapStudio({super.key});

  @override
  State<FaceSwapStudio> createState() => _FaceSwapStudioState();
}

class _FaceSwapStudioState extends State<FaceSwapStudio> {
  final ImagePicker picker = ImagePicker();

  File? sourceFace;
  File? targetImage;
  File? resultImage;
  bool isProcessing = false;

  Future<void> runFaceSwap() async {
    if (sourceFace == null || targetImage == null || isProcessing) return;
    setState(() => isProcessing = true);
    try {
      final baseUrl = await resolveBackendUrl();
      if (baseUrl.isEmpty) {
        throw Exception('لم يتم العثور على خادم معالجة متاح؛ سيتم الاتصال تلقائيًا عند نشر المدير.');
      }
      final prefs = await SharedPreferences.getInstance();
      final apiKey = (prefs.getString('backend_api_key') ?? '').trim();
      final request = http.MultipartRequest('POST', Uri.parse('$baseUrl/api/faceswap'));
      if (apiKey.isNotEmpty) request.headers['Authorization'] = 'Bearer $apiKey';
      request.files.add(await http.MultipartFile.fromPath('source', sourceFace!.path));
      request.files.add(await http.MultipartFile.fromPath('target', targetImage!.path));
      final streamed = await request.send().timeout(const Duration(minutes: 15));
      final response = await http.Response.fromStream(streamed);
      if (response.statusCode != 200) {
        var detail = 'الخادم رد برمز ${response.statusCode}.';
        try {
          final body = jsonDecode(response.body);
          if (body is Map && body['detail'] != null) detail = body['detail'].toString();
        } catch (_) {}
        throw Exception(detail);
      }
      if (response.bodyBytes.isEmpty || !response.headers['content-type'].toString().contains('image/')) {
        throw Exception('الخادم لم يُرجع صورة صالحة. راجع سجل الخادم.');
      }
      final directory = await getApplicationDocumentsDirectory();
      final output = File('${directory.path}/faceswap_${DateTime.now().millisecondsSinceEpoch}.png');
      await output.writeAsBytes(response.bodyBytes, flush: true);
      if (!mounted) return;
      setState(() => resultImage = output);
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('تم تبديل الوجه وحفظ النتيجة داخل التطبيق.')),
      );
    } catch (error) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('تعذر تبديل الوجه: $error')),
      );
    } finally {
      if (mounted) setState(() => isProcessing = false);
    }
  }

  Future<void> selectImage(bool isFace) async {
    try {
      final XFile? file = await picker.pickImage(
        source: ImageSource.gallery,
        imageQuality: 100,
      );

      if (file == null) return;

      setState(() {
        if (isFace) {
          sourceFace = File(file.path);
        } else {
          targetImage = File(file.path);
        }
      });
    } catch (e) {
      if (!mounted) return;

      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('تعذر اختيار الصورة'),
        ),
      );
    }
  }

  Widget imageBox({
    required String title,
    required File? image,
    required VoidCallback onTap,
  }) {
    return Expanded(
      child: InkWell(
        onTap: onTap,
        borderRadius: BorderRadius.circular(20),
        child: Container(
          height: 230,
          decoration: BoxDecoration(
            color: const Color(0xFF1B1E2E),
            borderRadius: BorderRadius.circular(20),
            border: Border.all(color: Colors.white24),
          ),
          child: Column(
            children: [
              Expanded(
                child: image == null
                    ? const Center(
                        child: Icon(
                          Icons.add_photo_alternate,
                          size: 55,
                          color: Color(0xFF9B7BFA),
                        ),
                      )
                    : ClipRRect(
                        borderRadius: BorderRadius.circular(20),
                        child: Image.file(
                          image,
                          width: double.infinity,
                          fit: BoxFit.cover,
                        ),
                      ),
              ),
              Padding(
                padding: const EdgeInsets.all(12),
                child: Text(
                  title,
                  style: const TextStyle(
                    fontWeight: FontWeight.bold,
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('استوديو تبديل الوجوه'),
      ),
      body: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          children: [
            const Text(
              'اختر الوجه والصورة المستهدفة',
              style: TextStyle(
                fontSize: 20,
                fontWeight: FontWeight.bold,
              ),
            ),
            const SizedBox(height: 10),
            const Text(
              'حدد الصورتين لتجهيز عملية التبديل',
              style: TextStyle(color: Colors.white60),
            ),
            const SizedBox(height: 25),
            Row(
              children: [
                imageBox(
                  title: 'الوجه الأصلي',
                  image: sourceFace,
                  onTap: () => selectImage(true),
                ),
                const SizedBox(width: 12),
                imageBox(
                  title: 'الصورة المستهدفة',
                  image: targetImage,
                  onTap: () => selectImage(false),
                ),
              ],
            ),
            const SizedBox(height: 25),
            SizedBox(
              width: double.infinity,
              child: ElevatedButton.icon(
                onPressed: sourceFace != null && targetImage != null && !isProcessing
                    ? runFaceSwap
                    : null,
                icon: isProcessing
                    ? const SizedBox(width: 18, height: 18, child: CircularProgressIndicator(strokeWidth: 2))
                    : const Icon(Icons.auto_awesome),
                label: Text(isProcessing ? 'جاري تنفيذ تبديل الوجه...' : 'ابدأ تبديل الوجه'),
                style: ElevatedButton.styleFrom(
                  backgroundColor: const Color(0xFF7048C8),
                  foregroundColor: Colors.white,
                  padding: const EdgeInsets.all(18),
                ),
              ),
            ),
            if (resultImage != null) ...[
              const SizedBox(height: 16),
              const Text('النتيجة', style: TextStyle(fontWeight: FontWeight.bold, fontSize: 18)),
              const SizedBox(height: 8),
              ClipRRect(
                borderRadius: BorderRadius.circular(16),
                child: Image.file(resultImage!, height: 220, fit: BoxFit.contain),
              ),
            ],
            const SizedBox(height: 15),
            const Text(
              'يمكنك تغيير أي صورة وإعادة اختيارها في أي وقت.',
              style: TextStyle(color: Colors.white54),
            ),
          ],
        ),
      ),
    );
  }
}


class VideoFaceSwapStudio extends StatefulWidget {
  const VideoFaceSwapStudio({super.key});
  @override
  State<VideoFaceSwapStudio> createState() => _VideoFaceSwapStudioState();
}
class _VideoFaceSwapStudioState extends State<VideoFaceSwapStudio> {
  final ImagePicker picker = ImagePicker();
  File? sourceFace, targetVideo, resultVideo;
  VideoPlayerController? player;
  List<Map<String, dynamic>> detectedFaces = [];
  int referenceFrameNumber = 0;
  double referenceTimeSeconds = 0;
  int selectedFaceIndex = 0;
  bool processing = false;
  bool detecting = false;

  Future<String> _baseUrl() async {
    final base = await resolveBackendUrl();
    if (base.isEmpty) throw Exception('احفظ رابط خادم المعالجة من الإعدادات أولاً.');
    return base;
  }

  Future<Map<String, String>> _headers() async {
    final prefs = await SharedPreferences.getInstance();
    final key = (prefs.getString('backend_api_key') ?? '').trim();
    return key.isEmpty ? {} : {'Authorization': 'Bearer $key'};
  }

  Future<void> chooseFace() async {
    final file = await picker.pickImage(source: ImageSource.gallery, imageQuality: 100);
    if (file != null && mounted) setState(() => sourceFace = File(file.path));
  }

  Future<void> chooseVideo() async {
    final file = await picker.pickVideo(source: ImageSource.gallery, maxDuration: const Duration(seconds: 60));
    if (file == null) return;
    final selected = File(file.path);
    if (await selected.length() > 100 * 1024 * 1024) {
      if (mounted) ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('حجم الفيديو أكبر من 100 ميجابايت.')));
      return;
    }
    if (mounted) {
      setState(() {
        targetVideo = selected;
        detectedFaces = [];
        selectedFaceIndex = 0;
        referenceFrameNumber = 0;
        referenceTimeSeconds = 0;
        resultVideo = null;
      });
    }
  }

  Future<void> detectFaces() async {
    if (targetVideo == null || detecting || processing) return;
    setState(() => detecting = true);
    try {
      final request = http.MultipartRequest('POST', Uri.parse('${await _baseUrl()}/api/video-faces'));
      request.headers.addAll(await _headers());
      request.files.add(await http.MultipartFile.fromPath('target_video', targetVideo!.path));
      final streamed = await request.send().timeout(const Duration(minutes: 15));
      final response = await http.Response.fromStream(streamed);
      if (response.statusCode != 200) {
        var detail = 'الخادم رد برمز ${response.statusCode}.';
        try { final body = jsonDecode(response.body); if (body is Map && body['detail'] != null) detail = body['detail'].toString(); } catch (_) {}
        throw Exception(detail);
      }
      final body = jsonDecode(response.body) as Map<String, dynamic>;
      final faces = (body['faces'] as List? ?? []).cast<Map<String, dynamic>>();
      if (faces.isEmpty) throw Exception('لم يتم العثور على وجوه في الفيديو.');
      if (!mounted) return;
      setState(() {
        detectedFaces = faces;
        referenceFrameNumber = (body['reference_frame_number'] as num?)?.toInt() ?? 0;
        referenceTimeSeconds = (body['reference_time_seconds'] as num?)?.toDouble() ?? 0;
        selectedFaceIndex = 0;
      });
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('تم اكتشاف ${faces.length} وجه في لقطة من الفيديو. اختار الشخص المطلوب.')));
    } catch (e) {
      if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('تعذر اكتشاف الوجوه: $e')));
    } finally {
      if (mounted) setState(() => detecting = false);
    }
  }

  Future<void> processVideo() async {
    if (sourceFace == null || targetVideo == null || detectedFaces.isEmpty || processing) return;
    setState(() => processing = true);
    try {
      final request = http.MultipartRequest('POST', Uri.parse('${await _baseUrl()}/api/faceswap-video'));
      request.headers.addAll(await _headers());
      request.fields['reference_frame_number'] = referenceFrameNumber.toString();
      request.fields['reference_face_position'] = selectedFaceIndex.toString();
      request.files.add(await http.MultipartFile.fromPath('source', sourceFace!.path));
      request.files.add(await http.MultipartFile.fromPath('target_video', targetVideo!.path));
      final streamed = await request.send().timeout(const Duration(minutes: 65));
      final response = await http.Response.fromStream(streamed);
      if (response.statusCode != 200 || !response.headers['content-type'].toString().contains('video/')) {
        var detail = 'الخادم رد برمز ${response.statusCode}.';
        try { final body = jsonDecode(response.body); if (body is Map && body['detail'] != null) detail = body['detail'].toString(); } catch (_) {}
        throw Exception(detail);
      }
      final dir = await getApplicationDocumentsDirectory();
      final output = File('${dir.path}/faceswap_video_${DateTime.now().millisecondsSinceEpoch}.mp4');
      await output.writeAsBytes(response.bodyBytes, flush: true);
      await player?.dispose();
      player = VideoPlayerController.file(output);
      await player!.initialize();
      if (!mounted) return;
      setState(() => resultVideo = output);
      ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('تم تجهيز الفيديو وحفظه داخل أعمالي.')));
    } catch (e) {
      if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('تعذرت معالجة الفيديو: $e')));
    } finally {
      if (mounted) setState(() => processing = false);
    }
  }

  @override
  void dispose() { player?.dispose(); super.dispose(); }

  Widget selectionCard(String title, String subtitle, IconData icon, VoidCallback action, {String? filename}) {
    return Card(child: ListTile(
      leading: Icon(icon, color: const Color(0xFF9B7BFA), size: 32),
      title: Text(title), subtitle: Text(filename ?? subtitle, maxLines: 2, overflow: TextOverflow.ellipsis),
      trailing: const Icon(Icons.upload_file), onTap: action,
    ));
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('استوديو الفيديو'),
        actions: [
          IconButton(
            tooltip: 'صناعة الشورتس',
            icon: const Icon(Icons.video_library_outlined),
            onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const ShortsStudioPage())),
          ),
        ],
      ),
      body: ListView(padding: const EdgeInsets.all(16), children: [
        const Text('اختار صورة الوجه البديل والفيديو اللي عايز تبدّل فيه وجه شخص محدد.', style: TextStyle(fontSize: 16)),
        const SizedBox(height: 12),
        selectionCard('صورة الوجه البديل', 'اختار صورة واضحة للوجه', Icons.face, chooseFace, filename: sourceFace?.path.split('/').last),
        selectionCard('الفيديو المستهدف', 'MP4 أو MOV • من ثانية إلى 60 ثانية • حتى 100MB', Icons.video_file, chooseVideo, filename: targetVideo?.path.split('/').last),
        const SizedBox(height: 8),
        OutlinedButton.icon(
          onPressed: targetVideo != null && !detecting && !processing ? detectFaces : null,
          icon: detecting ? const SizedBox(width: 18, height: 18, child: CircularProgressIndicator(strokeWidth: 2)) : const Icon(Icons.face_retouching_natural),
          label: Text(detecting ? 'جاري اكتشاف الوجوه...' : 'اكتشاف الوجوه في الفيديو'),
        ),
        if (detectedFaces.isNotEmpty) ...[
          const SizedBox(height: 12),
          Text('اختار الشخص اللي عايز تبدّل وجهه • لقطة مرجعية عند الثانية ${referenceTimeSeconds.toStringAsFixed(1)}', style: const TextStyle(fontWeight: FontWeight.bold)),
          const SizedBox(height: 10),
          GridView.builder(
            shrinkWrap: true,
            physics: const NeverScrollableScrollPhysics(),
            itemCount: detectedFaces.length,
            gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(crossAxisCount: 3, crossAxisSpacing: 10, mainAxisSpacing: 10, childAspectRatio: 0.82),
            itemBuilder: (context, index) {
              final selected = selectedFaceIndex == index;
              final bytes = base64Decode(detectedFaces[index]['image'] as String);
              return InkWell(
                onTap: () => setState(() => selectedFaceIndex = index),
                borderRadius: BorderRadius.circular(14),
                child: Container(
                  decoration: BoxDecoration(
                    borderRadius: BorderRadius.circular(14),
                    border: Border.all(color: selected ? const Color(0xFF9B7BFA) : Colors.white24, width: selected ? 3 : 1),
                    color: const Color(0xFF1B1E2E),
                  ),
                  padding: const EdgeInsets.all(6),
                  child: Column(children: [
                    Expanded(child: ClipRRect(borderRadius: BorderRadius.circular(10), child: Image.memory(bytes, fit: BoxFit.cover, width: double.infinity))),
                    const SizedBox(height: 5),
                    Text(selected ? '✓ الشخص المحدد' : 'الشخص ${index + 1}', style: const TextStyle(fontSize: 12)),
                  ]),
                ),
              );
            },
          ),
        ],
        const SizedBox(height: 12),
        FilledButton.icon(
          onPressed: sourceFace != null && targetVideo != null && detectedFaces.isNotEmpty && !processing ? processVideo : null,
          icon: processing ? const SizedBox(width: 18, height: 18, child: CircularProgressIndicator(strokeWidth: 2)) : const Icon(Icons.auto_awesome),
          label: Text(processing ? 'جاري معالجة الفيديو...' : 'ابدأ تبديل وجه الشخص المحدد'),
        ),
        if (processing) const Padding(padding: EdgeInsets.all(16), child: Text('قد تستغرق المعالجة وقتًا حسب طول الفيديو وقدرة السيرفر.', textAlign: TextAlign.center, style: TextStyle(color: Colors.white60))),
        if (resultVideo != null && player != null) ...[
          const SizedBox(height: 24), const Text('النتيجة', style: TextStyle(fontWeight: FontWeight.bold, fontSize: 20)),
          const SizedBox(height: 10),
          AspectRatio(aspectRatio: player!.value.aspectRatio, child: ClipRRect(borderRadius: BorderRadius.circular(14), child: VideoPlayer(player!))),
          VideoProgressIndicator(player!, allowScrubbing: true),
          IconButton(onPressed: () => setState(() => player!.value.isPlaying ? player!.pause() : player!.play()), icon: Icon(player!.value.isPlaying ? Icons.pause_circle : Icons.play_circle, size: 42)),
        ],
      ]),
    );
  }
}


class ShortsStudioPage extends StatefulWidget {
  const ShortsStudioPage({super.key});

  @override
  State<ShortsStudioPage> createState() => _ShortsStudioPageState();
}

class _ShortsStudioPageState extends State<ShortsStudioPage> {
  List<File> images = [];
  File? audioFile;
  File? subtitleFile;
  String aspect = '9:16';
  double secondsPerImage = 3;
  bool rendering = false;

  Future<void> pickImages() async {
    final result = await FilePicker.platform.pickFiles(type: FileType.image, allowMultiple: true);
    if (result == null) return;
    final files = result.paths.whereType<String>().map(File.new).toList();
    if (files.isEmpty) return;
    if (files.length > 30) {
      if (mounted) ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('الحد الأقصى 30 صورة.')));
      return;
    }
    setState(() {
      images = files;
      final maxSeconds = (90 / files.length).clamp(1.0, 8.0);
      if (secondsPerImage > maxSeconds) secondsPerImage = maxSeconds;
    });
  }

  Future<File?> pickOne(FileType type, List<String> extensions) async {
    final result = await FilePicker.platform.pickFiles(type: type, allowedExtensions: extensions);
    final path = result?.files.single.path;
    return path == null ? null : File(path);
  }

  Future<void> render() async {
    if (images.isEmpty || rendering) return;
    setState(() => rendering = true);
    try {
      final base = await resolveBackendUrl();
      if (base.isEmpty) throw Exception('لم يتم العثور على خادم معالجة متاح؛ تحقق من نشر المدير.');
      final prefs = await SharedPreferences.getInstance();
      final key = (prefs.getString('backend_api_key') ?? '').trim();
      final request = http.MultipartRequest('POST', Uri.parse('$base/api/shorts/render'));
      if (key.isNotEmpty) request.headers['Authorization'] = 'Bearer $key';
      request.fields['aspect'] = aspect;
      request.fields['seconds_per_image'] = secondsPerImage.toStringAsFixed(1);
      for (final file in images) {
        request.files.add(await http.MultipartFile.fromPath('images', file.path));
      }
      if (audioFile != null) request.files.add(await http.MultipartFile.fromPath('audio', audioFile!.path));
      if (subtitleFile != null) request.files.add(await http.MultipartFile.fromPath('subtitles', subtitleFile!.path));
      final streamed = await request.send().timeout(const Duration(minutes: 6));
      final response = await http.Response.fromStream(streamed);
      if (response.statusCode != 200 || !response.headers['content-type'].toString().contains('video/')) {
        var detail = 'الخادم رد برمز ${response.statusCode}.';
        try { final body = jsonDecode(response.body); if (body is Map && body['detail'] != null) detail = body['detail'].toString(); } catch (_) {}
        throw Exception(detail);
      }
      final dir = await getApplicationDocumentsDirectory();
      final output = File('${dir.path}/short_${DateTime.now().millisecondsSinceEpoch}.mp4');
      await output.writeAsBytes(response.bodyBytes, flush: true);
      if (!mounted) return;
      await Share.shareXFiles([XFile(output.path)], text: 'فيديو من General AI');
      if (mounted) ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('تم إنشاء الفيديو وحفظه داخل ملفات التطبيق.')));
    } catch (error) {
      if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('تعذر إنشاء الفيديو: $error')));
    } finally {
      if (mounted) setState(() => rendering = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('صناعة الشورتس والريلز')),
      body: ListView(padding: const EdgeInsets.all(16), children: [
        const Text('ركّب فيديو قصير من صورك مع تعليق صوتي وترجمة SRT، من غير اشتراك في خدمة خارجية.', style: TextStyle(fontSize: 15)),
        const SizedBox(height: 14),
        Card(child: ListTile(
          leading: const Icon(Icons.photo_library, color: Color(0xFF9B7BFA)),
          title: const Text('اختيار الصور'),
          subtitle: Text(images.isEmpty ? 'من صورة إلى 30 صورة' : 'تم اختيار ${images.length} صورة'),
          trailing: const Icon(Icons.add),
          onTap: pickImages,
        )),
        Card(child: ListTile(
          leading: const Icon(Icons.mic, color: Color(0xFF9B7BFA)),
          title: const Text('التعليق الصوتي أو الموسيقى'),
          subtitle: Text(audioFile?.path.split('/').last ?? 'اختياري • MP3 أو WAV أو M4A'),
          trailing: const Icon(Icons.upload_file),
          onTap: () async { final f = await pickOne(FileType.audio, ['mp3', 'wav', 'm4a', 'aac', 'ogg']); if (f != null) setState(() => audioFile = f); },
        )),
        Card(child: ListTile(
          leading: const Icon(Icons.subtitles, color: Color(0xFF9B7BFA)),
          title: const Text('ملف الترجمة SRT'),
          subtitle: Text(subtitleFile?.path.split('/').last ?? 'اختياري'),
          trailing: const Icon(Icons.upload_file),
          onTap: () async { final f = await pickOne(FileType.custom, ['srt']); if (f != null) setState(() => subtitleFile = f); },
        )),
        const SizedBox(height: 12),
        const Text('مقاس الفيديو', style: TextStyle(fontWeight: FontWeight.bold)),
        DropdownButtonFormField<String>(
          initialValue: aspect,
          items: const [
            DropdownMenuItem(value: '9:16', child: Text('رأسي • TikTok / Reels / Shorts')),
            DropdownMenuItem(value: '16:9', child: Text('أفقي • YouTube')),
            DropdownMenuItem(value: '1:1', child: Text('مربع • منشورات')),
          ],
          onChanged: (value) => setState(() => aspect = value ?? '9:16'),
        ),
        const SizedBox(height: 16),
        Text('مدة عرض كل صورة: ${secondsPerImage.toStringAsFixed(1)} ثانية'),
        Slider(
          value: secondsPerImage,
          min: 1,
          max: (90 / (images.isEmpty ? 1 : images.length)).clamp(1.0, 8.0),
          divisions: (90 / (images.isEmpty ? 1 : images.length)).clamp(1.0, 8.0) > 1 ? 10 : null,
          label: secondsPerImage.toStringAsFixed(1),
          onChanged: (v) => setState(() => secondsPerImage = v),
        ),
        Text('المدة الإجمالية التقريبية: ${(images.length * secondsPerImage).round()} ثانية', style: const TextStyle(color: Colors.white60)),
        const SizedBox(height: 18),
        FilledButton.icon(
          onPressed: images.isNotEmpty && images.length * secondsPerImage <= 90 && !rendering ? render : null,
          icon: rendering ? const SizedBox(width: 18, height: 18, child: CircularProgressIndicator(strokeWidth: 2)) : const Icon(Icons.movie_creation),
          label: Text(rendering ? 'جاري تركيب الفيديو...' : 'إنشاء الفيديو'),
        ),
        const SizedBox(height: 10),
        const Text('ملاحظة: هذه النسخة تركّب الصور والصوت والترجمة باستخدام FFmpeg. توليد مشاهد جديدة من النص أو تحريك الوجه سيأتي بعد اختبار محركات مجانية مستقلة.', style: TextStyle(color: Colors.white54, fontSize: 12)),
      ]),
    );
  }
}

// استوديو الصور وتحسينها

class ImageStudio extends StatefulWidget {
  final bool enhance;

  const ImageStudio({super.key, this.enhance = false});

  @override
  State<ImageStudio> createState() => _ImageStudioState();
}

class _ImageStudioState extends State<ImageStudio> {
  File? selectedImage;
  File? enhancedImage;
  bool isEnhancing = false;
  final ImagePicker picker = ImagePicker();

  Future<void> pickImage(ImageSource source) async {
    try {
      final XFile? image = await picker.pickImage(
        source: source,
        imageQuality: 100,
      );

      if (image != null) {
        setState(() {
          selectedImage = File(image.path);
        });
      }
    } catch (e) {
      if (!mounted) return;

      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('تعذر فتح الصورة'),
        ),
      );
    }
  }

  Future<void> enhanceSelectedImage() async {
    if (selectedImage == null || isEnhancing) return;
    setState(() => isEnhancing = true);
    try {
      Uint8List? resultBytes;
      var engine = 'offline-classical';
      String? remoteFailure;

      // Prefer a real remote super-resolution worker when one is reachable.
      try {
        final baseUrl = await resolveBackendUrl();
        if (baseUrl.isEmpty) {
          throw Exception('لا يوجد خادم متصل');
        }
        final prefs = await SharedPreferences.getInstance();
        final apiKey = (prefs.getString('backend_api_key') ?? '').trim();
        final request = http.MultipartRequest('POST', Uri.parse('$baseUrl/api/enhance'));
        if (apiKey.isNotEmpty) request.headers['Authorization'] = 'Bearer $apiKey';
        request.files.add(await http.MultipartFile.fromPath('image', selectedImage!.path));
        final streamed = await request.send().timeout(const Duration(minutes: 2));
        final response = await http.Response.fromStream(streamed);
        if (response.statusCode != 200) {
          throw Exception('الخادم رد برمز ${response.statusCode}');
        }
        resultBytes = response.bodyBytes;
        engine = response.headers['x-enhancement-engine'] ?? 'remote-worker';
      } catch (error) {
        remoteFailure = error.toString();
      }

      // Always keep the photo tool useful offline; clearly label this as
      // classical enhancement rather than claiming neural/AI super-resolution.
      resultBytes ??= enhanceImageOffline(await selectedImage!.readAsBytes());

      final directory = await getApplicationDocumentsDirectory();
      final output = File('${directory.path}/enhanced_${DateTime.now().millisecondsSinceEpoch}.png');
      await output.writeAsBytes(resultBytes, flush: true);
      if (!mounted) return;
      setState(() => enhancedImage = output);

      final message = engine == 'EDSR-x2'
          ? 'تم التحسين بمحرك الذكاء الاصطناعي EDSR x2 وحفظ الصورة.'
          : engine == 'offline-classical'
              ? 'تم التحسين على الهاتف بدون إنترنت: ضبط ألوان وتباين وتكبير حتى 2x. هذه معالجة تقليدية وليست نموذج AI.'
              : 'تم تحسين الصورة عبر خادم المعالجة وحفظها.';
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(message)));
      if (remoteFailure != null) {
        debugPrint('General AI remote enhancement unavailable; used offline fallback: $remoteFailure');
      }
    } catch (error) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('تعذر تحسين الصورة: $error')));
    } finally {
      if (mounted) setState(() => isEnhancing = false);
    }
  }
  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: Text(
          widget.enhance ? 'تحسين الصور' : 'استوديو الصور',
        ),
      ),
      body: Padding(
        padding: const EdgeInsets.all(20),
        child: Column(
          children: [
            Expanded(
              child: Container(
                width: double.infinity,
                decoration: BoxDecoration(
                  color: const Color(0xFF1B1E2E),
                  borderRadius: BorderRadius.circular(22),
                  border: Border.all(color: Colors.white12),
                ),
                child: selectedImage == null
                    ? const Column(
                        mainAxisAlignment: MainAxisAlignment.center,
                        children: [
                          Icon(
                            Icons.add_photo_alternate_outlined,
                            size: 75,
                            color: Color(0xFF9B7BFA),
                          ),
                          SizedBox(height: 18),
                          Text(
                            'اختر صورة للبدء',
                            style: TextStyle(fontSize: 18),
                          ),
                          SizedBox(height: 8),
                          Text(
                            'يمكنك اختيار صورة من هاتفك',
                            style: TextStyle(color: Colors.white54),
                          ),
                        ],
                      )
                    : ClipRRect(
                        borderRadius: BorderRadius.circular(22),
                        child: Image.file(
                          selectedImage!,
                          width: double.infinity,
                          fit: BoxFit.contain,
                        ),
                      ),
              ),
            ),
            if (widget.enhance)
              const Padding(
                padding: EdgeInsets.only(bottom: 12),
                child: Text(
                  'المعالجة الحالية تضبط الألوان والحدة وتكبّر الصورة حتى 2x. تحسين أساسي، وليست بعدُ تقنية ترميم بالذكاء الاصطناعي.',
                  textAlign: TextAlign.center,
                  style: TextStyle(color: Colors.white54, fontSize: 12),
                ),
              ),
            const SizedBox(height: 20),
            SizedBox(
              width: double.infinity,
              child: ElevatedButton.icon(
                onPressed: () => pickImage(ImageSource.gallery),
                icon: const Icon(Icons.photo_library),
                label: const Text('اختيار صورة من المعرض'),
                style: ElevatedButton.styleFrom(
                  padding: const EdgeInsets.all(17),
                  backgroundColor: const Color(0xFF7048C8),
                  foregroundColor: Colors.white,
                ),
              ),
            ),
            const SizedBox(height: 12),
            SizedBox(
              width: double.infinity,
              child: OutlinedButton.icon(
                onPressed: () => pickImage(ImageSource.camera),
                icon: const Icon(Icons.camera_alt),
                label: const Text('التقاط صورة بالكاميرا'),
                style: OutlinedButton.styleFrom(
                  padding: const EdgeInsets.all(17),
                ),
              ),
            ),
            if (widget.enhance && selectedImage != null) ...[
              const SizedBox(height: 12),
              SizedBox(
                width: double.infinity,
                child: ElevatedButton.icon(
                  onPressed: isEnhancing ? null : enhanceSelectedImage,
                  icon: isEnhancing
                      ? const SizedBox(width: 18, height: 18, child: CircularProgressIndicator(strokeWidth: 2))
                      : const Icon(Icons.auto_fix_high),
                  label: Text(isEnhancing ? 'جاري تحسين الصورة...' : 'ابدأ تحسين الصورة'),
                ),
              ),
              if (enhancedImage != null) ...[
                const SizedBox(height: 12),
                const Text('الصورة بعد التحسين'),
                const SizedBox(height: 8),
                ClipRRect(
                  borderRadius: BorderRadius.circular(14),
                  child: Image.file(enhancedImage!, height: 180, fit: BoxFit.contain),
                ),
              ],
            ],
            if (selectedImage != null) ...[
              const SizedBox(height: 12),
              TextButton.icon(
                onPressed: () {
                  setState(() => selectedImage = null);
                },
                icon: const Icon(Icons.delete_outline),
                label: const Text('إزالة الصورة'),
              ),
            ],
          ],
        ),
      ),
    );
  }
}

// استوديوهات الصوت والأغاني. التوليد الفعلي ينتظر محرك المعالجة.
class AudioStudioPage extends StatefulWidget {
  final String mode; final String title;
  const AudioStudioPage({super.key, required this.mode, required this.title});
  @override State<AudioStudioPage> createState() => _AudioStudioPageState();
}
class _AudioStudioPageState extends State<AudioStudioPage> {
  final name = TextEditingController(); final lyrics = TextEditingController(); final prompt = TextEditingController();
  PlatformFile? audio; String cloneLanguage = 'ar'; String language = 'مصري'; String genre = 'بوب'; String mood = 'حزين'; String voiceType = 'رجل'; bool consent = false; bool instrumental = false; bool isProcessing = false; File? changedVoice;
  List<VoiceProfile> voiceProfiles = [];
  String? selectedVoiceProfileId;
  bool isLoadingVoiceProfiles = false;
  bool get clone => widget.mode == 'voice'; bool get change => widget.mode == 'changevoice';

  @override
  void initState() {
    super.initState();
    if (clone) _loadVoiceProfiles();
  }

  Future<VoiceProfileStore> _voiceProfileStore() async =>
      VoiceProfileStore(await getApplicationDocumentsDirectory());

  Future<void> _loadVoiceProfiles() async {
    if (isLoadingVoiceProfiles) return;
    setState(() => isLoadingVoiceProfiles = true);
    try {
      final profiles = await (await _voiceProfileStore()).load();
      if (!mounted) return;
      setState(() {
        voiceProfiles = profiles;
        if (!profiles.any((item) => item.id == selectedVoiceProfileId)) {
          selectedVoiceProfileId = null;
        }
      });
    } catch (error) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('تعذر قراءة نماذج الصوت المحفوظة: $error')),
        );
      }
    } finally {
      if (mounted) setState(() => isLoadingVoiceProfiles = false);
    }
  }

  Future<void> _selectVoiceProfile(String? id) async {
    if (id == null) {
      setState(() {
        selectedVoiceProfileId = null;
        audio = null;
      });
      return;
    }
    final matches = voiceProfiles.where((item) => item.id == id);
    if (matches.isEmpty) return;
    setState(() => isLoadingVoiceProfiles = true);
    try {
      final profile = matches.first;
      final bytes = await (await _voiceProfileStore()).readSample(profile);
      final directory = await getApplicationDocumentsDirectory();
      if (!mounted) return;
      setState(() {
        selectedVoiceProfileId = id;
        audio = PlatformFile(
          name: profile.originalFileName,
          size: bytes.length,
          bytes: bytes,
          path: '${directory.path}${Platform.pathSeparator}voice_profiles${Platform.pathSeparator}${profile.fileName}',
        );
        if (name.text.trim().isEmpty) name.text = profile.name;
      });
    } catch (error) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('تعذر تحميل عينة النموذج: $error')),
        );
      }
    } finally {
      if (mounted) setState(() => isLoadingVoiceProfiles = false);
    }
  }

  Future<void> _saveVoiceProfile() async {
    if (!clone || audio?.bytes == null || audio!.bytes!.isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('اختار عينة صوت أولاً لحفظها كنموذج.')),
      );
      return;
    }
    if (!consent) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('أكد موافقة صاحب الصوت قبل حفظ العينة.')),
      );
      return;
    }
    if (name.text.trim().isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('اكتب اسمًا لنموذج الصوت أولاً.')),
      );
      return;
    }
    try {
      final profile = await (await _voiceProfileStore()).save(
        name: name.text.trim(),
        bytes: audio!.bytes!,
        originalFileName: audio!.name,
      );
      if (!mounted) return;
      setState(() {
        voiceProfiles = [profile, ...voiceProfiles];
        selectedVoiceProfileId = profile.id;
      });
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('اتحفظ نموذج الصوت على الجهاز، وتقدر تستخدمه لاحقًا من غير اختيار العينة مرة تانية.')),
      );
    } catch (error) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('تعذر حفظ نموذج الصوت: $error')),
        );
      }
    }
  }

  Future<void> _deleteVoiceProfile() async {
    final id = selectedVoiceProfileId;
    if (id == null) return;
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('حذف نموذج الصوت'),
        content: const Text('هيتم حذف العينة المحفوظة من مساحة التطبيق الخاصة بهذا الجهاز.'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(context, false), child: const Text('إلغاء')),
          FilledButton(onPressed: () => Navigator.pop(context, true), child: const Text('حذف')),
        ],
      ),
    );
    if (confirmed != true) return;
    try {
      await (await _voiceProfileStore()).delete(id);
      if (!mounted) return;
      setState(() {
        voiceProfiles.removeWhere((item) => item.id == id);
        selectedVoiceProfileId = null;
        audio = null;
      });
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('تم حذف نموذج الصوت والعينة من الجهاز.')),
      );
    } catch (error) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('تعذر حذف نموذج الصوت: $error')),
        );
      }
    }
  }

  Future<void> pickAudio() async {
    final result = await FilePicker.platform.pickFiles(type: FileType.custom, withData: true, allowedExtensions: ['wav','mp3','m4a','aac','ogg','flac']);
    if (result != null && result.files.isNotEmpty && mounted) {
      final selected = result.files.single;
      if (selected.size > 30 * 1024 * 1024) {
        ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('حجم الملف الصوتي لازم يكون 30 ميجابايت أو أقل.')));
        return;
      }
      setState(() { audio = selected; selectedVoiceProfileId = null; });
    }
  }
  Future<void> prepare() async {
    if (clone && (name.text.trim().isEmpty || audio == null || !consent)) {
      ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('أدخل اسم النموذج وارفع عينة وأكد امتلاكك موافقة صاحب الصوت.')));
      return;
    }
    if (change && audio == null) {
      ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('اختار الملف الصوتي أولاً.')));
      return;
    }
    if (clone && lyrics.text.trim().isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('اكتب النص الذي تريد سماعه بالصوت المستنسخ.')));
      return;
    }
    if (change) { await convertVoice(); return; }
    if (clone) { await cloneVoice(); return; }
    if (prompt.text.trim().isEmpty && lyrics.text.trim().isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('اكتب وصف الأغنية أو كلماتها.')));
      return;
    }
    await generateSong();
  }

  Future<void> _saveDraftRecord({String? generatedAudioPath, bool generated = false}) async {
    final directory = await getApplicationDocumentsDirectory();
    final stamp = DateTime.now().millisecondsSinceEpoch;
    String? samplePath;
    if ((clone || change) && audio?.bytes != null && audio!.bytes!.isNotEmpty) {
      final extension = audio!.name.contains('.') ? audio!.name.split('.').last.toLowerCase() : 'wav';
      final prefix = change ? 'voice_input' : 'voice_sample';
      final sample = File('${directory.path}/${prefix}_$stamp.$extension');
      await sample.writeAsBytes(audio!.bytes!, flush: true);
      samplePath = sample.path;
    }
    final draft = <String, dynamic>{
      'type': change ? 'voice_change' : clone ? 'voice_clone' : 'song',
      'title': name.text.trim().isNotEmpty ? name.text.trim() : (change ? 'تحويل صوت' : clone ? 'نموذج صوت' : 'مشروع أغنية'),
      'created_at': DateTime.now().toIso8601String(),
      'voice_sample_path': clone ? samplePath : null,
      'input_audio_path': change ? samplePath : null,
      'voice_sample_name': (clone || change) ? audio?.name : null,
      'lyrics_to_read': clone ? lyrics.text.trim() : null,
      'song_prompt': (clone || change) ? null : prompt.text.trim(),
      'lyrics': (clone || change) ? null : lyrics.text.trim(),
      'genre': (clone || change) ? null : genre,
      'mood': (clone || change) ? null : mood,
      'language': clone ? cloneLanguage : language,
      'voice_type': voiceType,
      'instrumental': (clone || change) ? null : instrumental,
      'consent_confirmed': clone ? consent : null,
      'generated_audio_path': generatedAudioPath,
      'engine_status': generated ? 'completed' : 'pending_connection',
    };
    final file = File('${directory.path}/project_$stamp.json');
    await file.writeAsString(const JsonEncoder.withIndent('  ').convert(draft), flush: true);
  }

  Future<void> saveDraft() async {
    if (isProcessing) return;
    setState(() => isProcessing = true);
    try {
      await _saveDraftRecord();
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(
        clone ? 'اتحفظت عينة الصوت وإعدادات النموذج في أعمالي.' : 'اتحفظ مشروع الأغنية وكلماته في أعمالي.',
      )));
    } catch (error) {
      if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('تعذر حفظ المشروع: $error')));
    } finally {
      if (mounted) setState(() => isProcessing = false);
    }
  }

  Future<String> _backendBaseUrl() async {
    final baseUrl = await resolveBackendUrl();
    if (baseUrl.isEmpty) throw Exception('احفظ عنوان خادم المعالجة من الإعدادات أولاً.');
    return baseUrl;
  }

  Future<Map<String, String>> _apiHeaders() async {
    final prefs = await SharedPreferences.getInstance();
    final key = (prefs.getString('backend_api_key') ?? '').trim();
    return key.isEmpty ? {} : {'Authorization': 'Bearer $key'};
  }

  Future<void> cloneVoice() async {
    if (isProcessing || audio?.bytes == null || audio!.bytes!.isEmpty) return;
    setState(() => isProcessing = true);
    try {
      final request = http.MultipartRequest('POST', Uri.parse('${await _backendBaseUrl()}/api/voice-clone'));
      request.headers.addAll(await _apiHeaders());
      request.fields['text'] = lyrics.text.trim();
      request.fields['language'] = cloneLanguage;
      request.fields['voice_type'] = voiceType;
      request.files.add(http.MultipartFile.fromBytes(
        'reference_audio', audio!.bytes!, filename: audio!.name,
      ));
      final streamed = await request.send().timeout(const Duration(minutes: 15));
      final response = await http.Response.fromStream(streamed);
      if (response.statusCode != 200) {
        String message = 'الخادم رد برمز ${response.statusCode}.';
        try { message = (jsonDecode(response.body) as Map)['detail']?.toString() ?? message; } catch (_) {}
        throw Exception(message);
      }
      if (response.bodyBytes.isEmpty || !response.headers['content-type'].toString().startsWith('audio/')) {
        throw Exception('محرك الصوت لم يُرجع ملفًا صوتيًا صالحًا.');
      }
      final directory = await getApplicationDocumentsDirectory();
      final output = File('${directory.path}/cloned_voice_${DateTime.now().millisecondsSinceEpoch}.wav');
      await output.writeAsBytes(response.bodyBytes, flush: true);
      await _saveDraftRecord(generatedAudioPath: output.path, generated: true);
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('تم استنساخ الصوت وحفظ ملف WAV في أعمالي.')));
    } catch (error) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('تعذر استنساخ الصوت؛ تم حفظ إعدادات المشروع كمسودة. السبب: $error')));
      await _saveDraftRecord();
    } finally {
      if (mounted) setState(() => isProcessing = false);
    }
  }

  Future<void> generateSong() async {
    if (isProcessing) return;
    setState(() => isProcessing = true);
    try {
      final request = http.MultipartRequest('POST', Uri.parse('${await _backendBaseUrl()}/api/generate-song'));
      request.headers.addAll(await _apiHeaders());
      request.fields.addAll({
        'prompt': prompt.text.trim(),
        'lyrics': lyrics.text.trim(),
        'genre': genre,
        'mood': mood,
        'language': language,
        'voice_type': voiceType,
        'instrumental': instrumental.toString(),
        'duration': '90',
      });
      final streamed = await request.send().timeout(const Duration(minutes: 16));
      final response = await http.Response.fromStream(streamed);
      if (response.statusCode != 200) {
        String message = 'الخادم رد برمز ${response.statusCode}.';
        try { message = (jsonDecode(response.body) as Map)['detail']?.toString() ?? message; } catch (_) {}
        throw Exception(message);
      }
      if (response.bodyBytes.isEmpty || !response.headers['content-type'].toString().startsWith('audio/')) {
        throw Exception('محرك الموسيقى لم يُرجع ملفًا صوتيًا صالحًا.');
      }
      final directory = await getApplicationDocumentsDirectory();
      final output = File('${directory.path}/ai_song_${DateTime.now().millisecondsSinceEpoch}.mp3');
      await output.writeAsBytes(response.bodyBytes, flush: true);
      await _saveDraftRecord(generatedAudioPath: output.path, generated: true);
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('تم توليد الأغنية وحفظ ملف MP3 في أعمالي.')));
    } catch (error) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('تعذر توليد الأغنية؛ تم حفظ المشروع كمسودة. السبب: $error')));
      await _saveDraftRecord();
    } finally {
      if (mounted) setState(() => isProcessing = false);
    }
  }

  Future<void> convertVoice() async {
    if (audio == null || isProcessing) return;
    setState(() => isProcessing = true);
    try {
      final baseUrl = await resolveBackendUrl();
      if (baseUrl.isEmpty) throw Exception('لم يتم العثور على خادم معالجة متاح؛ تحقق من نشر المدير.');
      final prefs = await SharedPreferences.getInstance();
      final bytes = audio!.bytes;
      if (bytes == null || bytes.isEmpty) throw Exception('تعذر قراءة الملف الصوتي؛ أعد اختياره.');
      final request = http.MultipartRequest('POST', Uri.parse('$baseUrl/api/change-voice'));
      final apiKey = (prefs.getString('backend_api_key') ?? '').trim();
      if (apiKey.isNotEmpty) request.headers['Authorization'] = 'Bearer $apiKey';
      request.fields['voice_type'] = voiceType;
      request.fields['accent'] = language;
      request.files.add(http.MultipartFile.fromBytes('audio', bytes, filename: audio!.name));
      final streamed = await request.send().timeout(const Duration(minutes: 6));
      final response = await http.Response.fromStream(streamed);
      if (response.statusCode != 200) {
        String message = 'الخادم رد برمز ${response.statusCode}.';
        try { message = (jsonDecode(response.body) as Map)['detail']?.toString() ?? message; } catch (_) {}
        throw Exception(message);
      }
      final mediaType = response.headers['content-type']?.split(';').first.trim().toLowerCase() ?? '';
      if (response.bodyBytes.isEmpty || !mediaType.startsWith('audio/')) {
        throw Exception('محرك تحويل الصوت لم يُرجع ملفًا صوتيًا صالحًا.');
      }
      final directory = await getApplicationDocumentsDirectory();
      final output = File('${directory.path}/changed_voice_${DateTime.now().millisecondsSinceEpoch}.mp3');
      await output.writeAsBytes(response.bodyBytes, flush: true);
      await _saveDraftRecord(generatedAudioPath: output.path, generated: true);
      if (!mounted) return;
      setState(() => changedVoice = output);
      ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('تم تحويل الصوت وحفظ ملف MP3 في أعمالي.')));
    } catch (error) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('تعذر تحويل الصوت: $error')));
    } finally {
      if (mounted) setState(() => isProcessing = false);
    }
  }
  @override void dispose() { name.dispose(); lyrics.dispose(); prompt.dispose(); super.dispose(); }
  @override Widget build(BuildContext context) {
    return Scaffold(appBar: AppBar(title: Text(widget.title)), body: ListView(padding: const EdgeInsets.all(18), children: [
      Card(child: Padding(padding: const EdgeInsets.all(16), child: Text(clone ? 'ارفع عينة واضحة من الصوت الذي تملك حق استخدامه، ثم اكتب أي نص؛ سيولّده المحرك بصوت المتحدث المرجعي مع الحفاظ على هويته وخصائص نبرته قدر الإمكان.' : 'اكتب وصف الأغنية أو كلماتها وحدد اللون الموسيقي.'))),
      const SizedBox(height: 16),
      if (clone) ...[
        TextField(controller: name, decoration: const InputDecoration(labelText: 'اسم نموذج الصوت', border: OutlineInputBorder())),
        const SizedBox(height: 12),
        _audioTile(),
        if (voiceProfiles.isNotEmpty || isLoadingVoiceProfiles) ...[
          const SizedBox(height: 10),
          Row(children: [
            Expanded(child: DropdownButtonFormField<String>(
              initialValue: selectedVoiceProfileId,
              isExpanded: true,
              decoration: const InputDecoration(
                labelText: 'استخدام نموذج صوت محفوظ على الجهاز',
                border: OutlineInputBorder(),
              ),
              items: voiceProfiles.map((profile) => DropdownMenuItem<String>(
                value: profile.id,
                child: Text(profile.name, overflow: TextOverflow.ellipsis),
              )).toList(),
              onChanged: isLoadingVoiceProfiles ? null : _selectVoiceProfile,
            )),
            IconButton(
              tooltip: 'حذف النموذج المحدد',
              onPressed: selectedVoiceProfileId == null || isLoadingVoiceProfiles ? null : _deleteVoiceProfile,
              icon: const Icon(Icons.delete_outline),
            ),
          ]),
        ],
        OutlinedButton.icon(
          onPressed: isProcessing ? null : _saveVoiceProfile,
          icon: const Icon(Icons.bookmark_add_outlined),
          label: const Text('حفظ العينة كنموذج صوت على الجهاز'),
        ),
        CheckboxListTile(value: consent, onChanged: (v) => setState(() => consent = v ?? false), title: const Text('أؤكد أن لدي موافقة صاحب الصوت أو أن الصوت صوتي.'), subtitle: const Text('لا تستخدم تسجيلات أشخاص دون إذنهم.'), controlAffinity: ListTileControlAffinity.leading),
        DropdownButtonFormField<String>(
          initialValue: cloneLanguage,
          decoration: const InputDecoration(labelText: 'لغة النطق', border: OutlineInputBorder()),
          items: const [DropdownMenuItem(value: 'ar', child: Text('العربية المصرية')), DropdownMenuItem(value: 'en', child: Text('الإنجليزية'))],
          onChanged: (v) => setState(() => cloneLanguage = v ?? cloneLanguage),
        ),
        const SizedBox(height: 12),
        TextField(controller: lyrics, maxLength: 300, minLines: 3, maxLines: 5, decoration: const InputDecoration(labelText: 'النص الذي تريد أن يقرأه الصوت (حتى 300 حرف)', border: OutlineInputBorder())),
      ] else if (change) ...[
        _audioTile(), const SizedBox(height: 12),
        DropdownButtonFormField<String>(initialValue: voiceType, decoration: const InputDecoration(labelText: 'نوع الصوت البديل', border: OutlineInputBorder()), items: const ['رجل','امرأة','طفل'].map((v) => DropdownMenuItem(value: v, child: Text(v))).toList(), onChanged: (v) => setState(() => voiceType = v ?? voiceType)),
        const SizedBox(height: 12),
        DropdownButtonFormField<String>(initialValue: language, decoration: const InputDecoration(labelText: 'طابع المعالجة الصوتية EQ', border: OutlineInputBorder()), items: const ['مصري','خليجي','فصحى','إنجليزي أمريكي','إنجليزي بريطاني'].map((v) => DropdownMenuItem(value: v, child: Text(v))).toList(), onChanged: (v) => setState(() => language = v ?? language)),

      ] else ...[
        TextField(controller: name, decoration: const InputDecoration(labelText: 'اسم الأغنية (اختياري)', border: OutlineInputBorder())),
        const SizedBox(height: 12),
        TextField(controller: prompt, minLines: 2, maxLines: 4, decoration: const InputDecoration(labelText: 'وصف الأغنية', hintText: 'أغنية مصرية بإحساس شجن وإيقاع هادئ...', border: OutlineInputBorder())),
        const SizedBox(height: 12),
        TextField(controller: lyrics, minLines: 4, maxLines: 8, decoration: const InputDecoration(labelText: 'كلمات الأغنية (اختياري)', border: OutlineInputBorder())),
        const SizedBox(height: 12),
        DropdownButtonFormField<String>(initialValue: genre, decoration: const InputDecoration(labelText: 'اللون الموسيقي', border: OutlineInputBorder()), items: const ['بوب','رومانسي','شعبي','مهرجانات','روك','طربي','إنشاد','موسيقى سينمائية'].map((v) => DropdownMenuItem(value: v, child: Text(v))).toList(), onChanged: (v) => setState(() => genre = v ?? genre)),
        const SizedBox(height: 12),
        DropdownButtonFormField<String>(initialValue: mood, decoration: const InputDecoration(labelText: 'الإحساس والحالة العاطفية', border: OutlineInputBorder()), items: const ['حزين','شجن','عتاب','ألم','صحوة بعد الوجع','رومانسي','فرح','حماس','أمل'].map((v) => DropdownMenuItem(value: v, child: Text(v))).toList(), onChanged: (v) => setState(() => mood = v ?? mood)),

        if (!instrumental) ...[
          const SizedBox(height: 12),
          DropdownButtonFormField<String>(
            initialValue: voiceType,
            decoration: const InputDecoration(labelText: 'فئة صوت المغني', border: OutlineInputBorder()),
            items: const ['رجل','امرأة','طفل'].map((v) => DropdownMenuItem(value: v, child: Text(v))).toList(),
            onChanged: (v) => setState(() => voiceType = v ?? voiceType),
          ),
          const SizedBox(height: 12),
          DropdownButtonFormField<String>(
            initialValue: language,
            decoration: const InputDecoration(labelText: 'لغة / طابع الغناء', border: OutlineInputBorder()),
            items: const ['مصري','خليجي','عربي فصحى','إنجليزي'].map((v) => DropdownMenuItem(value: v, child: Text(v))).toList(),
            onChanged: (v) => setState(() => language = v ?? language),
          ),
        ],
        SwitchListTile(value: instrumental, onChanged: (v) => setState(() => instrumental = v), title: const Text('موسيقى فقط بدون غناء')),
      ],
      const SizedBox(height: 20), FilledButton.icon(
        onPressed: isProcessing ? null : prepare,
        icon: isProcessing ? const SizedBox(width: 18, height: 18, child: CircularProgressIndicator(strokeWidth: 2)) : Icon(change ? Icons.graphic_eq : Icons.save_alt),
        label: Text(isProcessing ? (change ? 'جارٍ تحويل الصوت...' : clone ? 'جارٍ استنساخ الصوت...' : 'جارٍ توليد الأغنية...') : change ? 'تحويل الصوت وحفظ MP3' : clone ? 'توليد الكلام بالصوت المستنسخ وحفظ WAV' : 'توليد الأغنية وحفظ MP3'),
      ),
      
      if (changedVoice != null) Card(child: ListTile(leading: const Icon(Icons.audio_file), title: const Text('تم حفظ الصوت المحوّل'), subtitle: Text(changedVoice!.path), trailing: const Icon(Icons.check_circle))),
      if (!change) const SizedBox(height: 12),
      if (!change) Card(child: Padding(
        padding: const EdgeInsets.all(14),
        child: Text(clone
          ? 'يمكنك حفظ عينة الصوت وإعدادات النموذج كمسودة، أو استنساخ الصوت فعليًا عند اتصال محرك Chatterbox.'
          : 'يمكنك حفظ وصف الأغنية والكلمات كمسودة، أو توليد ملف صوت حقيقي عند اتصال محرك ACE-Step.'),
      )),
    ]));
  }
  Widget _audioTile() => Card(child: ListTile(leading: const Icon(Icons.audio_file), title: Text(audio?.name ?? 'اختيار ملف صوتي'), subtitle: const Text('WAV / MP3 / M4A / AAC / OGG / FLAC'), trailing: const Icon(Icons.upload_file), onTap: pickAudio));
}

class _SavedDraftPreview extends StatelessWidget {
  final File file;
  const _SavedDraftPreview({required this.file});
  @override
  Widget build(BuildContext context) => FutureBuilder<String>(
    future: file.readAsString(),
    builder: (context, snapshot) {
      if (snapshot.connectionState != ConnectionState.done) return const Center(child: CircularProgressIndicator());
      if (snapshot.hasError || !snapshot.hasData) return const Center(child: Text('تعذر قراءة المسودة.'));
      try {
        final data = jsonDecode(snapshot.data!) as Map<String, dynamic>;
        final clone = data['type'] == 'voice_clone';
        final rows = <String, String>{
          'النوع': clone ? 'نموذج استنساخ صوت' : 'مشروع أغنية',
          'الاسم': data['title']?.toString() ?? 'بدون اسم',
          if (data['song_prompt'] != null && data['song_prompt'].toString().isNotEmpty) 'وصف الأغنية': data['song_prompt'].toString(),
          if (data['lyrics'] != null && data['lyrics'].toString().isNotEmpty) 'الكلمات': data['lyrics'].toString(),
          if (data['lyrics_to_read'] != null && data['lyrics_to_read'].toString().isNotEmpty) 'نص القراءة': data['lyrics_to_read'].toString(),
          if (data['genre'] != null) 'اللون الموسيقي': data['genre'].toString(),
          if (data['mood'] != null) 'الإحساس': data['mood'].toString(),
          if (data['language'] != null) 'الطابع': data['language'].toString(),
          if (data['voice_type'] != null) 'نوع الصوت': data['voice_type'].toString(),
          if (data['voice_sample_name'] != null) 'عينة الصوت': data['voice_sample_name'].toString(),
          'الحالة': data['engine_status'] == 'completed' ? 'تم التوليد وحفظ الملف الصوتي' : 'محفوظة – في انتظار توصيل المحرك',
          if (data['generated_audio_path'] != null) 'الملف الصوتي': data['generated_audio_path'].toString(),
        };
        return ListView(shrinkWrap: true, children: rows.entries.map((e) => Padding(
          padding: const EdgeInsets.symmetric(vertical: 6),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(e.key, style: const TextStyle(color: Colors.white60, fontSize: 12)),
            const SizedBox(height: 3), Text(e.value),
          ]),
        )).toList());
      } catch (_) { return const Center(child: Text('ملف المسودة غير صالح.')); }
    },
  );
}

class _SavedAudioPreview extends StatefulWidget {
  final File file;
  const _SavedAudioPreview({required this.file});

  @override
  State<_SavedAudioPreview> createState() => _SavedAudioPreviewState();
}

class _SavedAudioPreviewState extends State<_SavedAudioPreview> {
  late final VideoPlayerController controller;
  late final Future<void> initialized;

  @override
  void initState() {
    super.initState();
    controller = VideoPlayerController.file(widget.file);
    initialized = controller.initialize();
  }

  @override
  void dispose() {
    controller.dispose();
    super.dispose();
  }

  String _time(Duration value) {
    final minutes = value.inMinutes.remainder(60).toString().padLeft(2, '0');
    final seconds = value.inSeconds.remainder(60).toString().padLeft(2, '0');
    return '$minutes:$seconds';
  }

  @override
  Widget build(BuildContext context) {
    return FutureBuilder<void>(
      future: initialized,
      builder: (context, snapshot) {
        if (snapshot.connectionState != ConnectionState.done) {
          if (snapshot.hasError) {
            return const Text('تعذر تشغيل الملف الصوتي على هذا الجهاز.');
          }
          return const Padding(
            padding: EdgeInsets.all(24),
            child: CircularProgressIndicator(),
          );
        }
        return ValueListenableBuilder<VideoPlayerValue>(
          valueListenable: controller,
          builder: (context, value, _) {
            final total = value.duration.inMilliseconds.toDouble();
            final maximum = total > 0 ? total : 1.0;
            final position = value.position.inMilliseconds
                .toDouble()
                .clamp(0.0, maximum);
            return Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                const Icon(Icons.audio_file, size: 58),
                const SizedBox(height: 8),
                Text(widget.file.uri.pathSegments.last,
                    textAlign: TextAlign.center),
                const SizedBox(height: 12),
                IconButton.filled(
                  iconSize: 34,
                  onPressed: () {
                    if (value.isPlaying) {
                      controller.pause();
                    } else {
                      if (value.position >= value.duration) {
                        controller.seekTo(Duration.zero);
                      }
                      controller.play();
                    }
                  },
                  icon: Icon(value.isPlaying ? Icons.pause : Icons.play_arrow),
                ),
                Slider(
                  value: position,
                  max: maximum,
                  onChanged: (seconds) => controller.seekTo(
                    Duration(milliseconds: seconds.round()),
                  ),
                ),
                Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    Text(_time(value.position),
                        style: const TextStyle(fontSize: 12)),
                    Text(_time(value.duration),
                        style: const TextStyle(fontSize: 12)),
                  ],
                ),
                const SizedBox(height: 8),
                Text(
                  widget.file.path.endsWith('.wav')
                      ? 'ملف WAV محفوظ ويمكنك مشاركته أو حفظه خارج التطبيق.'
                      : 'ملف MP3 محفوظ ويمكنك مشاركته أو حفظه خارج التطبيق.',
                  textAlign: TextAlign.center,
                  style: const TextStyle(color: Colors.white60, fontSize: 12),
                ),
              ],
            );
          },
        );
      },
    );
  }
}

// صفحة أعمالي: تعرض النتائج المحفوظة محلياً على الهاتف

class MyWorksPage extends StatefulWidget {
  const MyWorksPage({super.key});

  @override
  State<MyWorksPage> createState() => _MyWorksPageState();
}

class _MyWorksPageState extends State<MyWorksPage> {
  List<File> works = [];
  bool isLoading = true;

  @override
  void initState() {
    super.initState();
    loadWorks();
  }

  Future<void> loadWorks() async {
    setState(() => isLoading = true);
    try {
      final directory = await getApplicationDocumentsDirectory();
      final entries = await directory.list().toList();
      final found = entries
          .whereType<File>()
          .where((file) {
            final name = file.uri.pathSegments.last;
            return name.startsWith('faceswap_') ||
                name.startsWith('enhanced_') ||
                name.startsWith('faceswap_video_') ||
                name.startsWith('changed_voice_') ||
                name.startsWith('cloned_voice_') ||
                name.startsWith('ai_song_') ||
                name.startsWith('project_');
          })
          .toList()
        ..sort((a, b) => b.lastModifiedSync().compareTo(a.lastModifiedSync()));
      if (mounted) setState(() => works = found);
    } catch (_) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('تعذر تحميل الأعمال المحفوظة.')),
        );
      }
    } finally {
      if (mounted) setState(() => isLoading = false);
    }
  }

  String titleFor(File file) {
    final name = file.uri.pathSegments.last;
    if (name.startsWith('faceswap_video_')) return 'فيديو بعد تبديل الوجه';
    if (name.startsWith('changed_voice_')) return 'صوت بعد تغيير الطبقة';
    if (name.startsWith('cloned_voice_')) return 'صوت مستنسخ بالذكاء الاصطناعي';
    if (name.startsWith('ai_song_')) return 'أغنية مولدة بالذكاء الاصطناعي';
    if (name.startsWith('project_')) return 'مسودة مشروع صوتي';
    return name.startsWith('faceswap_') ? 'نتيجة تبديل وجه' : 'صورة محسّنة';
  }

  Future<void> deleteWork(File file) async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('حذف العمل'),
        content: const Text('هل تريد حذف هذه النتيجة من الهاتف؟'),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context, false),
            child: const Text('إلغاء'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(context, true),
            child: const Text('حذف'),
          ),
        ],
      ),
    );
    if (confirmed != true) return;
    await file.delete();
    await loadWorks();
  }

  void previewWork(File file) {
    showDialog(
      context: context,
      builder: (context) => Dialog(
        child: Padding(
          padding: const EdgeInsets.all(12),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Text(titleFor(file), style: const TextStyle(fontWeight: FontWeight.bold)),
              const SizedBox(height: 12),
              Flexible(
                child: file.path.endsWith('.mp4')
                    ? _SavedVideoPreview(file: file)
                    : file.path.endsWith('.json')
                        ? _SavedDraftPreview(file: file)
                        : (file.path.endsWith('.mp3') || file.path.endsWith('.wav'))
                        ? _SavedAudioPreview(file: file)
                        : InteractiveViewer(child: Image.file(file, fit: BoxFit.contain)),
              ),
              const SizedBox(height: 8),
              if (!file.path.endsWith('.json'))
                FilledButton.icon(
                  onPressed: () async {
                    await Share.shareXFiles([XFile(file.path)], text: titleFor(file));
                  },
                  icon: const Icon(Icons.share),
                  label: const Text('مشاركة / حفظ الملف'),
                ),
              TextButton(
                onPressed: () => Navigator.pop(context),
                child: const Text('إغلاق'),
              ),
            ],
          ),
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('أعمالي'),
        actions: [
          IconButton(
            onPressed: isLoading ? null : loadWorks,
            icon: const Icon(Icons.refresh),
            tooltip: 'تحديث الأعمال',
          ),
        ],
      ),
      body: isLoading
          ? const Center(child: CircularProgressIndicator())
          : works.isEmpty
              ? Center(
                  child: Column(
                    mainAxisAlignment: MainAxisAlignment.center,
                    children: [
                      const Icon(Icons.folder_open, size: 65, color: Colors.white54),
                      const SizedBox(height: 15),
                      const Text('لسه مفيش أعمال محفوظة', style: TextStyle(fontSize: 20, fontWeight: FontWeight.bold)),
                      const SizedBox(height: 8),
                      const Text('نتائج الصور والفيديوهات والملفات الصوتية ومسوداتك هتظهر هنا.', style: TextStyle(color: Colors.white54)),
                      const SizedBox(height: 14),
                      OutlinedButton.icon(
                        onPressed: loadWorks,
                        icon: const Icon(Icons.refresh),
                        label: const Text('تحديث'),
                      ),
                    ],
                  ),
                )
              : RefreshIndicator(
                  onRefresh: loadWorks,
                  child: GridView.builder(
                    padding: const EdgeInsets.all(14),
                    itemCount: works.length,
                    gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(
                      crossAxisCount: 2,
                      crossAxisSpacing: 12,
                      mainAxisSpacing: 12,
                      childAspectRatio: 0.82,
                    ),
                    itemBuilder: (context, index) {
                      final file = works[index];
                      return InkWell(
                        onTap: () => previewWork(file),
                        borderRadius: BorderRadius.circular(16),
                        child: Container(
                          decoration: BoxDecoration(
                            color: const Color(0xFF1B1E2E),
                            borderRadius: BorderRadius.circular(16),
                            border: Border.all(color: Colors.white12),
                          ),
                          clipBehavior: Clip.antiAlias,
                          child: Column(
                            children: [
                              Expanded(
                                child: file.path.toLowerCase().endsWith('.mp4')
                                  ? Container(width: double.infinity, color: const Color(0xFF111321), child: const Center(child: Icon(Icons.play_circle_fill, size: 64, color: Color(0xFF9B7BFA))))
                                  : file.path.toLowerCase().endsWith('.json')
                                    ? const Center(child: Icon(Icons.description_outlined, size: 64, color: Color(0xFF9B7BFA)))
                                    : (file.path.toLowerCase().endsWith('.mp3') || file.path.toLowerCase().endsWith('.wav'))
                                      ? Container(width: double.infinity, color: const Color(0xFF111321), child: const Center(child: Icon(Icons.audio_file, size: 64, color: Color(0xFF9B7BFA))))
                                      : Image.file(file, width: double.infinity, fit: BoxFit.cover),
                              ),
                              ListTile(
                                dense: true,
                                title: Text(titleFor(file), style: const TextStyle(fontSize: 12)),
                                trailing: IconButton(
                                  onPressed: () => deleteWork(file),
                                  icon: const Icon(Icons.delete_outline, color: Colors.redAccent),
                                  tooltip: 'حذف',
                                ),
                              ),
                            ],
                          ),
                        ),
                      );
                    },
                  ),
                ),
    );
  }
}


class _SavedVideoPreview extends StatefulWidget {
  final File file;
  const _SavedVideoPreview({required this.file});
  @override
  State<_SavedVideoPreview> createState() => _SavedVideoPreviewState();
}
class _SavedVideoPreviewState extends State<_SavedVideoPreview> {
  late final VideoPlayerController controller;
  @override
  void initState() {
    super.initState();
    controller = VideoPlayerController.file(widget.file)
      ..initialize().then((_) { if (mounted) setState(() {}); });
  }
  @override
  void dispose() { controller.dispose(); super.dispose(); }
  @override
  Widget build(BuildContext context) {
    if (!controller.value.isInitialized) return const Center(child: CircularProgressIndicator());
    return Column(mainAxisSize: MainAxisSize.min, children: [
      AspectRatio(aspectRatio: controller.value.aspectRatio, child: VideoPlayer(controller)),
      IconButton(
        onPressed: () => setState(() => controller.value.isPlaying ? controller.pause() : controller.play()),
        icon: Icon(controller.value.isPlaying ? Icons.pause_circle : Icons.play_circle, size: 42),
      ),
    ]);
  }
}

// الإعدادات

class SettingsPage extends StatefulWidget {
  const SettingsPage({super.key});
  @override
  State<SettingsPage> createState() => _SettingsPageState();
}

class _SettingsPageState extends State<SettingsPage> {
  final TextEditingController apiKeyController = TextEditingController();
  bool isLoading = true;
  bool isTesting = false;
  bool isLoadingPool = false;
  bool isLoadingAudioEngines = false;
  bool isLoadingCapabilities = false;
  Map<String, dynamic>? capabilitiesStatus;
  Map<String, dynamic>? poolStatus;
  Map<String, dynamic>? audioEngineStatus;
  @override
  void initState() { super.initState(); loadSettings(); }
  Future<void> loadSettings() async {
    final prefs = await SharedPreferences.getInstance();
    apiKeyController.text = prefs.getString('backend_api_key') ?? '';
    if (mounted) setState(() => isLoading = false);
  }
  Future<void> saveSettings() async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString('backend_api_key', apiKeyController.text.trim());
    final manager = await resolveBackendUrl(forceRefresh: true);
    if (!mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(
      content: Text(manager.isEmpty
          ? 'تم حفظ مفتاح الوصول. لم يُنشر مدير متاح في ملف الاكتشاف بعد.'
          : 'تم حفظ المفتاح واكتشاف مدير المعالجة تلقائيًا.'),
    ));
  }
  Future<void> testConnection() async {
    final value = await resolveBackendUrl(forceRefresh: true);
    if (value.isEmpty) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(const SnackBar(
        content: Text('تعذر اكتشاف المدير الخارجي أو فشل فحص صحته.'),
      ));
      return;
    }

    setState(() => isTesting = true);
    try {
      final healthResponse = await http
          .get(Uri.parse('$value/health'))
          .timeout(const Duration(seconds: 15));
      if (!mounted) return;
      if (healthResponse.statusCode != 200) {
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(
          content: Text('المدير موجود لكن فحص الصحة رجع ' + healthResponse.statusCode.toString() + '.'),
        ));
        return;
      }

      final health = jsonDecode(healthResponse.body);
      if (health is! Map<String, dynamic> || health['status'] != 'online') {
        ScaffoldMessenger.of(context).showSnackBar(const SnackBar(
          content: Text('عنوان المدير يرد، لكن حالته ليست online.'),
        ));
        return;
      }

      // Public /health reports manager liveness; worker readiness comes from the authenticated API.
      final key = apiKeyController.text.trim();
      final headers = key.isEmpty
          ? <String, String>{}
          : <String, String>{'Authorization': 'Bearer $key'};
      final capabilityResponse = await http
          .get(Uri.parse('$value/api/capabilities'), headers: headers)
          .timeout(const Duration(seconds: 25));

      if (!mounted) return;
      if (capabilityResponse.statusCode == 401) {
        ScaffoldMessenger.of(context).showSnackBar(const SnackBar(
          content: Text('المدير الخارجي متصل، لكن مفتاح المدير غير موجود أو غير صحيح.'),
        ));
        return;
      }
      if (capabilityResponse.statusCode != 200) {
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(
          content: Text('المدير متصل، لكن فحص العمال فشل برمز ' + capabilityResponse.statusCode.toString() + '.'),
        ));
        return;
      }

      final capabilities = jsonDecode(capabilityResponse.body);
      if (capabilities is! Map<String, dynamic>) {
        throw const FormatException('Invalid manager capabilities response');
      }
      final registered = capabilities['registered_workers'] ?? 0;
      final online = capabilities['online_workers'] ?? 0;
      final ready = capabilities['ready_workers'] ?? 0;
      final message = ready > 0
          ? 'اتصال المدير ناجح: ' + ready.toString() + ' عامل جاهز من ' + registered.toString() + ' مسجل (' + online.toString() + ' متصل).'
          : registered > 0
              ? 'المدير متصل، لكن لا يوجد عامل جاهز الآن (' + registered.toString() + ' مسجل، ' + online.toString() + ' متصل).'
              : 'المدير الخارجي متصل وسليم، لكن لم يتم تسجيل أي Worker بعد.';
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(
        content: Text(message),
        duration: const Duration(seconds: 6),
      ));
      setState(() => capabilitiesStatus = capabilities);
    } catch (error) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(
        content: Text('تعذر إكمال فحص المدير والعمال: $error'),
      ));
    } finally {
      if (mounted) setState(() => isTesting = false);
    }
  }
  Future<void> refreshPoolStatus() async {
    final value = await resolveBackendUrl(forceRefresh: true);
    final uri = value.isEmpty ? null : Uri.tryParse('$value/pool/status');
    if (uri == null) {
      ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('لم يتم اكتشاف مدير المعالجة؛ شغّل دفتر المدير أولًا.')));
      return;
    }
    setState(() => isLoadingPool = true);
    try {
      final key = apiKeyController.text.trim();
      final headers = key.isEmpty ? <String, String>{} : <String, String>{'Authorization': 'Bearer $key'};
      final response = await http.get(uri, headers: headers).timeout(const Duration(seconds: 20));
      if (!mounted) return;
      if (response.statusCode == 200) {
        final data = jsonDecode(response.body) as Map<String, dynamic>;
        setState(() => poolStatus = data);
      } else {
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('تعذر قراءة حالة السيرفرات: ${response.statusCode}')));
      }
    } catch (error) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('تعذر قراءة مجموعة السيرفرات: $error')));
    } finally {
      if (mounted) setState(() => isLoadingPool = false);
    }
  }
  Future<void> refreshCapabilities() async {
    final value = await resolveBackendUrl(forceRefresh: true);
    final uri = value.isEmpty ? null : Uri.tryParse('$value/api/capabilities');
    if (uri == null) {
      ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('لم يتم اكتشاف مدير المعالجة؛ شغّل دفتر المدير أولًا.')));
      return;
    }
    setState(() => isLoadingCapabilities = true);
    try {
      final key = apiKeyController.text.trim();
      final headers = key.isEmpty ? <String, String>{} : <String, String>{'Authorization': 'Bearer $key'};
      final response = await http.get(uri, headers: headers).timeout(const Duration(seconds: 15));
      if (!mounted) return;
      if (response.statusCode == 200) {
        setState(() => capabilitiesStatus = jsonDecode(response.body) as Map<String, dynamic>);
      } else {
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('تعذر فحص قدرات المعالجة: ${response.statusCode}')));
      }
    } catch (error) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('تعذر فحص قدرات المعالجة: $error')));
    } finally {
      if (mounted) setState(() => isLoadingCapabilities = false);
    }
  }

  Future<void> refreshAudioEngineStatus() async {
    final value = await resolveBackendUrl(forceRefresh: true);
    final uri = value.isEmpty ? null : Uri.tryParse('$value/api/audio-engines/status');
    if (uri == null) {
      ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('لم يتم اكتشاف مدير المعالجة؛ شغّل دفتر المدير أولًا.')));
      return;
    }
    setState(() => isLoadingAudioEngines = true);
    try {
      final key = apiKeyController.text.trim();
      final headers = key.isEmpty ? <String, String>{} : <String, String>{'Authorization': 'Bearer $key'};
      final response = await http.get(uri, headers: headers).timeout(const Duration(seconds: 15));
      if (!mounted) return;
      if (response.statusCode == 200) {
        setState(() => audioEngineStatus = jsonDecode(response.body) as Map<String, dynamic>);
      } else {
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('تعذر فحص محركات الصوت: ${response.statusCode}')));
      }
    } catch (error) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('تعذر فحص محركات الصوت: $error')));
    } finally {
      if (mounted) setState(() => isLoadingAudioEngines = false);
    }
  }
  @override
  void dispose() { apiKeyController.dispose(); super.dispose(); }
  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('الإعدادات')),
      body: isLoading
          ? const Center(child: CircularProgressIndicator())
          : ListView(
              padding: const EdgeInsets.all(20),
              children: [
                const ListTile(leading: Icon(Icons.person_outline), title: Text('المستخدم الشخصي'), subtitle: Text('تطبيقك الخاص')),
                const Divider(),
                const ListTile(leading: Icon(Icons.language), title: Text('اللغة'), subtitle: Text('العربية')),
                const Divider(),
                ExpansionTile(
                  leading: Icon(Icons.cloud_sync_outlined),
                  title: Text('ربط المعالجة الذكية'),
                  subtitle: Text('يكتشف التطبيق مدير المعالجة تلقائيًا.'),
                  childrenPadding: EdgeInsets.fromLTRB(16, 0, 16, 16),
                  children: [
                    const Text('عنوان المدير يُقرأ تلقائيًا من ملف الاكتشاف المنشور على GitHub، ويختبر التطبيق صحته قبل استخدامه.'),
                    const SizedBox(height: 12),
                    const Text('لا تحتاج إلى إدخال رابط المدير يدويًا؛ التطبيق يكتشف عنوان المدير الخارجي تلقائيًا من ملف الاكتشاف. أدخل مفتاح المدير الذي تم ضبطه عند نشر المدير، ثم اختبر اتصال المدير وجاهزية العمال كلٌ على حدة.', style: TextStyle(color: Colors.white60)),
                    const SizedBox(height: 12),
                    TextField(controller: apiKeyController, obscureText: true, textDirection: TextDirection.ltr, decoration: const InputDecoration(labelText: 'مفتاح المدير', border: OutlineInputBorder())),
                    const SizedBox(height: 12),
                    SizedBox(width: double.infinity, child: ElevatedButton.icon(onPressed: saveSettings, icon: const Icon(Icons.save), label: const Text('حفظ الإعدادات'))),
                    const SizedBox(height: 8),
                    SizedBox(width: double.infinity, child: OutlinedButton.icon(onPressed: isTesting ? null : testConnection, icon: isTesting ? const SizedBox(width: 18, height: 18, child: CircularProgressIndicator(strokeWidth: 2)) : const Icon(Icons.wifi_tethering), label: const Text('اختبار الاتصال بالخادم'))),
                    const SizedBox(height: 8),
                    SizedBox(width: double.infinity, child: OutlinedButton.icon(onPressed: isLoadingPool ? null : refreshPoolStatus, icon: isLoadingPool ? const SizedBox(width: 18, height: 18, child: CircularProgressIndicator(strokeWidth: 2)) : const Icon(Icons.hub_outlined), label: const Text('عرض حالة مجموعة السيرفرات'))),
                    const SizedBox(height: 8),
                    SizedBox(width: double.infinity, child: OutlinedButton.icon(onPressed: isLoadingAudioEngines ? null : refreshAudioEngineStatus, icon: isLoadingAudioEngines ? const SizedBox(width: 18, height: 18, child: CircularProgressIndicator(strokeWidth: 2)) : const Icon(Icons.graphic_eq), label: const Text('فحص محركات الصوت والموسيقى'))),
                    const SizedBox(height: 8),
                    SizedBox(width: double.infinity, child: OutlinedButton.icon(onPressed: isLoadingCapabilities ? null : refreshCapabilities, icon: isLoadingCapabilities ? const SizedBox(width: 18, height: 18, child: CircularProgressIndicator(strokeWidth: 2)) : const Icon(Icons.fact_check_outlined), label: const Text('فحص جاهزية الأدوات الست'))),
                    if (capabilitiesStatus != null) ...[
                      const SizedBox(height: 12),
                      Card(child: Padding(padding: const EdgeInsets.all(12), child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                        const Text('جاهزية الأدوات على الخادم', style: TextStyle(fontWeight: FontWeight.bold)),
                        const SizedBox(height: 8),
                        ...[
                          ('تبديل الوجوه بالصور', 'faceswap_image'),
                          ('تبديل الوجوه بالفيديو', 'faceswap_video'),
                          ('استنساخ الصوت', 'voice_clone'),
                          ('تغيير الصوت بالمؤثرات', 'voice_effects'),
                          ('توليد الأغاني', 'music_generation'),
                          ('تحسين الصور', 'image_enhance'),
                          ('تركيب فيديوهات Shorts', 'shorts_render'),
                        ].map((entry) {
                          final ready = capabilitiesStatus!['tools']?[entry.$2] == true;
                          return ListTile(
                            dense: true,
                            contentPadding: EdgeInsets.zero,
                            leading: Icon(ready ? Icons.check_circle : Icons.pause_circle_outline, color: ready ? Colors.green : Colors.amber),
                            title: Text(entry.$1),
                            trailing: Text(ready ? 'جاهز' : 'غير متاح', style: TextStyle(color: ready ? Colors.green : Colors.amber, fontSize: 12)),
                          );
                        }),
                        const Text('الحالة تعكس المحركات المتصلة بالخادم وقت الفحص، ولا تعتبر الأداة جاهزة لمجرد وجود واجهتها.', style: TextStyle(color: Colors.white60, fontSize: 12)),
                      ]))),
                    ],
                    if (audioEngineStatus != null) ...[
                    const SizedBox(height: 12),
                    Card(child: Padding(padding: const EdgeInsets.all(12), child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    const Text('محركات الصوت والموسيقى', style: TextStyle(fontWeight: FontWeight.bold)),
                    const SizedBox(height: 8),
                    ListTile(dense: true, contentPadding: EdgeInsets.zero, leading: Icon(audioEngineStatus!['voice_clone']?['online'] == true ? Icons.check_circle : Icons.info_outline, color: audioEngineStatus!['voice_clone']?['online'] == true ? Colors.green : Colors.amber), title: const Text('استنساخ الصوت — Chatterbox'), subtitle: Text(audioEngineStatus!['voice_clone']?['online'] == true ? 'العامل متصل ويستجيب' : audioEngineStatus!['voice_clone']?['configured'] == true ? 'الرابط مضبوط لكن العامل غير متاح الآن' : 'لم يتم ربط عامل استنساخ الصوت بعد')),
                    ListTile(dense: true, contentPadding: EdgeInsets.zero, leading: Icon(audioEngineStatus!['music_generation']?['online'] == true ? Icons.check_circle : Icons.info_outline, color: audioEngineStatus!['music_generation']?['online'] == true ? Colors.green : Colors.amber), title: const Text('توليد الأغاني — ACE-Step'), subtitle: Text(audioEngineStatus!['music_generation']?['online'] == true ? 'العامل متصل ويستجيب' : audioEngineStatus!['music_generation']?['configured'] == true ? 'الرابط مضبوط لكن العامل غير متاح الآن' : 'لم يتم ربط خادم توليد الأغاني بعد')),
                    const Text('الفحص يختبر استجابة العامل الآن؛ قد يظل النموذج في مرحلة التحميل أو يرفض مهمة عند ضغط الموارد.', style: TextStyle(color: Colors.white60, fontSize: 12)),
                    ]))),
                    ],
                    if (poolStatus != null) ...[
                    const SizedBox(height: 12),
                    Card(child: Padding(padding: const EdgeInsets.all(12), child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Text('السيرفرات المسجلة: ${poolStatus!['configured'] ?? 0}', style: const TextStyle(fontWeight: FontWeight.bold)),
                    const SizedBox(height: 6),
                    ...((poolStatus!['workers'] as List<dynamic>? ?? []).map((item) {
                    final worker = item as Map<String, dynamic>;
                    final online = worker['online'] == true;
                    final quota = worker['daily_jobs_limit'];
                    final used = worker['jobs_used_today'] ?? 0;
                    return ListTile(dense: true, contentPadding: EdgeInsets.zero, leading: Icon(online ? Icons.check_circle : Icons.error, color: online ? Colors.green : Colors.red), title: Text('${worker['name'] ?? 'Worker'}'), subtitle: Text(online ? 'متصل • استُخدم اليوم $used${quota == null ? '' : ' من $quota'}' : 'غير متصل'));
                    })),
                    ]))),
                    ],
                  ],
                ),
                const SizedBox(height: 24),
                const Divider(),
                const ListTile(leading: Icon(Icons.info_outline), title: Text('عن التطبيق'), subtitle: Text('General AI')),
              ],
            ),
    );
  }
}
