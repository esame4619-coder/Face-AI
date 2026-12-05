import 'dart:convert';
import 'dart:io';
import 'package:file_picker/file_picker.dart';
// ignore: deprecated_member_use
import 'package:flutter/material.dart';
import 'package:path_provider/path_provider.dart';
import 'package:share_plus/share_plus.dart';

class VideoPlannerPage extends StatefulWidget {
  const VideoPlannerPage({super.key});
  @override
  State<VideoPlannerPage> createState() => _VideoPlannerPageState();
}
class _VideoPlannerPageState extends State<VideoPlannerPage> {
  List<Map<String,dynamic>> projects=[];
  bool loading=true;
  Future<Directory> get folder async {
    final root=await getApplicationDocumentsDirectory();
    final d=Directory(root.path+'/video_projects');
    if(!await d.exists()) await d.create(recursive:true);
    return d;
  }
  Future<void> load() async {
    final d=await folder; final list=<Map<String,dynamic>>[];
    for(final f in d.listSync().whereType<File>().where((x)=>x.path.endsWith('.json'))){
      try { final v=jsonDecode(await f.readAsString()); if(v is Map<String,dynamic>) list.add(v); } catch(_){}
    }
    list.sort((a,b)=>(b['updatedAt']??'').compareTo(a['updatedAt']??''));
    if(mounted)setState((){projects=list;loading=false;});
  }
  Future<void> save(Map<String,dynamic> p) async {
    p['updatedAt']=DateTime.now().toIso8601String();
    final d=await folder; final id=(p['id']??DateTime.now().microsecondsSinceEpoch).toString().replaceAll(RegExp('[^a-zA-Z0-9_-]'),'');
    await File(d.path+'/'+id+'.json').writeAsString(const JsonEncoder.withIndent('  ').convert(p));
  }
  Future<void> create() async {
    final c=TextEditingController(text:'مشروع فيديو جديد');
    final name=await showDialog<String>(context:context,builder:(ctx)=>AlertDialog(title:const Text('مشروع جديد'),content:TextField(controller:c,decoration:const InputDecoration(labelText:'اسم المشروع')),actions:[TextButton(onPressed:()=>Navigator.pop(ctx),child:const Text('إلغاء')),FilledButton(onPressed:()=>Navigator.pop(ctx,c.text.trim()),child:const Text('إنشاء'))]));
    c.dispose(); if(name==null||name.isEmpty)return;
    final now=DateTime.now().toIso8601String();
    final p=<String,dynamic>{'schemaVersion':1,'id':DateTime.now().microsecondsSinceEpoch.toString(),'name':name,'createdAt':now,'updatedAt':now,'platform':'Reels / Shorts / TikTok','aspectRatio':'9:16','targetAudience':'','idea':{'topic':'','message':'','title':'','hook':'','retention':'','cta':''},'continuity':{'character':'','appearance':'','clothing':'','location':'','palette':'','style':''},'scenes':<Map<String,dynamic>>[],'timeline':<Map<String,dynamic>>[],'assets':<Map<String,dynamic>>[]};
    await save(p); await open(p);
  }
  Future<void> open(Map<String,dynamic> p) async { await Navigator.push(context,MaterialPageRoute(builder:(_)=>VideoProjectEditor(project:p,onSaved:load))); await load(); }
  Future<void> importJson() async {
    final f=await FilePicker.platform.pickFiles(type:FileType.custom,allowedExtensions:['json'],withData:true);
    if(f==null||f.files.single.bytes==null)return;
    try {
      final bytes=f.files.single.bytes!;
      if(bytes.length > 2 * 1024 * 1024) {
        throw const FormatException('حجم ملف المشروع أكبر من 2 ميجابايت');
      }
      final decoded=jsonDecode(utf8.decode(bytes));
      if(decoded is! Map<String,dynamic> ||
          decoded['schemaVersion'] != 1 ||
          decoded['scenes'] is! List ||
          decoded['idea'] is! Map ||
          decoded['continuity'] is! Map) {
        throw const FormatException('ملف غير مدعوم أو بياناته غير مكتملة');
      }
      final rawScenes=decoded['scenes'] as List;
      if(rawScenes.length > 100 || rawScenes.any((s) => s is! Map)) {
        throw const FormatException('قائمة المشاهد غير صالحة أو تتجاوز 100 مشهد');
      }
      final p=<String,dynamic>{
        'schemaVersion': 1,
        'id': DateTime.now().microsecondsSinceEpoch.toString(),
        'name': (decoded['name'] is String && (decoded['name'] as String).trim().isNotEmpty)
            ? (decoded['name'] as String).trim().substring(0, (decoded['name'] as String).trim().length.clamp(0, 120).toInt())
            : 'مشروع مستورد',
        'createdAt': DateTime.now().toIso8601String(),
        'updatedAt': DateTime.now().toIso8601String(),
        'platform': ['Reels / Shorts / TikTok','YouTube','فيديو أفقي','أخرى'].contains(decoded['platform'])
            ? decoded['platform'] : 'Reels / Shorts / TikTok',
        'aspectRatio': ['9:16','16:9','1:1'].contains(decoded['aspectRatio'])
            ? decoded['aspectRatio'] : '9:16',
        'targetAudience': decoded['targetAudience'] is String ? decoded['targetAudience'] : '',
        'idea': <String,dynamic>{for(final k in ['topic','message','title','hook','retention','cta'])
          k: decoded['idea'][k] is String ? decoded['idea'][k] : ''},
        'continuity': <String,dynamic>{for(final k in ['character','appearance','clothing','location','palette','style'])
          k: decoded['continuity'][k] is String ? decoded['continuity'][k] : ''},
        'scenes': <Map<String,dynamic>>[
          for(var i=0;i<rawScenes.length;i++)
            <String,dynamic>{
              for(final k in ['title','goal','visual','shot','camera','lighting','motion','imagePrompt','voiceover','screenText'])
                k: rawScenes[i][k] is String ? rawScenes[i][k] : '',
              'id': DateTime.now().microsecondsSinceEpoch.toString() + '_$i',
              'duration': rawScenes[i]['duration'] is num
                  ? (rawScenes[i]['duration'] as num).toInt().clamp(1,60) : 6,
            }
        ],
        'timeline': <Map<String,dynamic>>[],
        'assets': <Map<String,dynamic>>[],
      };
      await save(p); await load();
      if(mounted)ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content:Text('تم استيراد المشروع')));
    } catch(e){if(mounted)ScaffoldMessenger.of(context).showSnackBar(SnackBar(content:Text('تعذر الاستيراد: '+e.toString())));}
  }
  @override void initState(){super.initState();load();}
  @override Widget build(BuildContext context)=>Scaffold(
    appBar:AppBar(title:const Text('مساعد صناعة الفيديو'),actions:[IconButton(onPressed:importJson,icon:const Icon(Icons.file_open),tooltip:'استيراد JSON')]),
    floatingActionButton:FloatingActionButton.extended(onPressed:create,icon:const Icon(Icons.add),label:const Text('مشروع جديد')),
    body:loading?const Center(child:CircularProgressIndicator()):projects.isEmpty?const Center(child:Text('ابدأ مشروعك الأول واحفظ فكرتك ومشاهدك هنا')):ListView.builder(itemCount:projects.length,itemBuilder:(ctx,i){final p=projects[i];final n=(p['scenes'] as List? ??[]).length;return Card(child:ListTile(leading:const Icon(Icons.movie_filter),title:Text(p['name']??'مشروع'),subtitle:Text(n.toString()+' مشهد • '+(p['platform']??'')),trailing:const Icon(Icons.chevron_left),onTap:()=>open(p)));}),
  );
}

class VideoProjectEditor extends StatefulWidget {
  const VideoProjectEditor({super.key,required this.project,required this.onSaved});
  final Map<String,dynamic> project; final VoidCallback onSaved;
  @override State<VideoProjectEditor> createState()=>_VideoProjectEditorState();
}
class _VideoProjectEditorState extends State<VideoProjectEditor>{
  late Map<String,dynamic> p; late List<Map<String,dynamic>> scenes;
  final fields=<String,TextEditingController>{};
  final labels=<String,String>{'name':'اسم المشروع','targetAudience':'الجمهور المستهدف','topic':'موضوع الفيديو','message':'الرسالة الأساسية','title':'العنوان','hook':'Hook أول 5 ثوانٍ','retention':'سبب استمرار المشاهد','cta':'دعوة لاتخاذ إجراء CTA','character':'وصف الشخصية الثابت','appearance':'ملامح لا تتغير','clothing':'الملابس والإكسسوارات','location':'المكان والخلفية','palette':'الألوان والإضاءة','style':'Style Guide والأسلوب البصري'};
  @override void initState(){
    super.initState();p=Map<String,dynamic>.from(widget.project);scenes=(p['scenes'] as List? ??[]).map((e)=>Map<String,dynamic>.from(e)).toList();
    final idea=Map<String,dynamic>.from(p['idea']??{});final cont=Map<String,dynamic>.from(p['continuity']??{});
    for(final k in labels.keys){final v=k=='name'||k=='targetAudience'?p[k]:['topic','message','title','hook','retention','cta'].contains(k)?idea[k]:cont[k];fields[k]=TextEditingController(text:v??'');}
  }
  @override void dispose(){for(final c in fields.values){c.dispose();}super.dispose();}
  Future<void> persist() async {
    p['name']=fields['name']!.text;p['targetAudience']=fields['targetAudience']!.text;
    p['idea']={for(final k in ['topic','message','title','hook','retention','cta'])k:fields[k]!.text};
    p['continuity']={for(final k in ['character','appearance','clothing','location','palette','style'])k:fields[k]!.text};
    p['scenes']=scenes;var t=0;
    p['timeline']=scenes.map((s){final d=(s['duration'] as num? ??5).toInt();final row={'sceneId':s['id'],'startSeconds':t,'endSeconds':t+d,'durationSeconds':d,'voiceover':s['voiceover']??'','screenText':s['screenText']??'','imageAsset':s['imageAsset'],'videoAsset':s['videoAsset'],'audioAsset':s['audioAsset']};t+=d;return row;}).toList();
    final root=await getApplicationDocumentsDirectory();final dir=Directory(root.path+'/video_projects');if(!await dir.exists())await dir.create(recursive:true);
    final id=p['id'].toString().replaceAll(RegExp('[^a-zA-Z0-9_-]'),'');p['updatedAt']=DateTime.now().toIso8601String();
    await File(dir.path+'/'+id+'.json').writeAsString(const JsonEncoder.withIndent('  ').convert(p));widget.onSaved();
  }
  Widget field(String key,{int lines=1})=>Padding(padding:const EdgeInsets.only(bottom:10),child:TextField(controller:fields[key],maxLines:lines,decoration:InputDecoration(labelText:labels[key],border:const OutlineInputBorder())));
  Widget section(String title,List<Widget> children)=>Card(child:Padding(padding:const EdgeInsets.all(14),child:Column(crossAxisAlignment:CrossAxisAlignment.start,children:[Text(title,style:const TextStyle(fontSize:18,fontWeight:FontWeight.bold)),const SizedBox(height:12),...children])));
  Future<void> attachSceneAsset(Map<String,dynamic> scene, {required String kind}) async {
    final picked = await FilePicker.platform.pickFiles(
      type: kind == 'image' ? FileType.image : kind == 'video' ? FileType.video : FileType.audio,
      allowMultiple: false,
    );
    final sourcePath = picked?.files.single.path;
    if (sourcePath == null) return;
    try {
      final root = await getApplicationDocumentsDirectory();
      final assetDir = Directory('${root.path}/video_projects/assets');
      if (!await assetDir.exists()) await assetDir.create(recursive: true);
      final extension = sourcePath.contains('.')
          ? sourcePath.split('.').last.toLowerCase().replaceAll(RegExp('[^a-z0-9]'), '')
          : 'bin';
      final destination = File('${assetDir.path}/${p['id']}_${scene['id']}_${kind}_${DateTime.now().microsecondsSinceEpoch}.$extension');
      final assetKey = '${kind}Asset';
      final previousPath = scene[assetKey] as String?;
      // Copy the replacement first. If copying fails, the previous asset remains intact.
      await File(sourcePath).copy(destination.path);
      scene[assetKey] = destination.path;
      final currentAssets = (p['assets'] as List? ?? <dynamic>[]);
      currentAssets.removeWhere((asset) => asset is Map && asset['path'] == previousPath);
      currentAssets.add(<String, dynamic>{
        'path': destination.path,
        'type': kind,
        'sceneId': scene['id'],
        'fileName': destination.uri.pathSegments.last,
        'addedAt': DateTime.now().toIso8601String(),
      });
      p['assets'] = currentAssets;
      await persist();
      if (previousPath != null) {
        final previous = File(previousPath);
        if (await previous.exists()) await previous.delete();
      }
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text(kind == 'image' ? 'تم إرفاق صورة بالمشهد' : kind == 'video' ? 'تم إرفاق فيديو بالمشهد' : 'تم إرفاق ملف صوتي بالمشهد')),
        );
        setState(() {});
      }
    } catch (error) {
      if (mounted) ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('تعذر إرفاق الملف: $error')),
      );
    }
  }
  Future<void> showAssets() async {
    final assets = (p['assets'] as List? ?? <dynamic>[])
        .whereType<Map>()
        .map((item) => Map<String, dynamic>.from(item))
        .toList();
    await showDialog<void>(
      context: context,
      builder: (dialogContext) => StatefulBuilder(
        builder: (context, refresh) => AlertDialog(
          title: Text('أصول المشروع • ${assets.length}'),
          content: SizedBox(
            width: 520,
            child: assets.isEmpty
                ? const Text('لا توجد ملفات مرفقة. أرفق صورة أو صوتًا من قائمة أي مشهد.')
                : ListView.builder(
                    shrinkWrap: true,
                    itemCount: assets.length,
                    itemBuilder: (context, index) {
                      final asset = assets[index];
                      final path = asset['path'] as String? ?? '';
                      final file = File(path);
                      final isImage = asset['type'] == 'image';
                      final isVideo = asset['type'] == 'video';
                      return FutureBuilder<bool>(
                        future: file.exists(),
                        builder: (context, snapshot) {
                          final exists = snapshot.data == true;
                          return ListTile(
                            leading: !exists
                                ? const Icon(Icons.warning_amber, color: Colors.orange)
                                : isImage
                                    ? ClipRRect(
                                        borderRadius: BorderRadius.circular(6),
                                        child: Image.file(file, width: 48, height: 48, fit: BoxFit.cover),
                                      )
                                    : Icon(isVideo ? Icons.video_file : Icons.audio_file),
                            title: Text(asset['fileName']?.toString() ?? 'ملف مرفق'),
                            subtitle: Text(!exists
                                ? 'الملف مفقود من مساحة التطبيق'
                                : '${isImage ? 'صورة' : isVideo ? 'فيديو' : 'صوت'} • مشهد ${asset['sceneId'] ?? '-'}'),
                            trailing: IconButton(
                              tooltip: 'إزالة الأصل',
                              icon: const Icon(Icons.delete_outline),
                              onPressed: () async {
                                try {
                                  if (await file.exists()) await file.delete();
                                  for (final scene in scenes) {
                                    if (scene['imageAsset'] == path) scene.remove('imageAsset');
                                    if (scene['audioAsset'] == path) scene.remove('audioAsset');
                                    if (scene['videoAsset'] == path) scene.remove('videoAsset');
                                  }
                                  assets.removeAt(index);
                                  p['assets'] = assets;
                                  await persist();
                                  refresh(() {});
                                  if (mounted) setState(() {});
                                } catch (error) {
                                  if (mounted) {
                                    ScaffoldMessenger.of(this.context).showSnackBar(
                                      SnackBar(content: Text('تعذر حذف الأصل: $error')),
                                    );
                                  }
                                }
                              },
                            ),
                          );
                        },
                      );
                    },
                  ),
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(dialogContext),
              child: const Text('إغلاق'),
            ),
          ],
        ),
      ),
    );
  }
  Future<void> editScene({Map<String,dynamic>? old}) async {
    final keys=['title','goal','visual','shot','camera','lighting','motion','imagePrompt','voiceover','screenText','duration'];
    final names=['عنوان المشهد','هدف المشهد','الوصف البصري','الشخصية ووضعيتها وتكوين اللقطة','زاوية وحركة الكاميرا','الإضاءة والمكان','برومبت التحريك','برومبت الصورة','التعليق الصوتي','النص على الشاشة','المدة بالثواني'];
    final ctrls=<TextEditingController>[for(final k in keys)TextEditingController(text:(old?[k]??(k=='duration'?6:'' )).toString())];
    final result=await showDialog<Map<String,dynamic>>(context:context,builder:(ctx)=>AlertDialog(title:Text(old==null?'إضافة مشهد':'تعديل المشهد'),content:SizedBox(width:520,child:SingleChildScrollView(child:Column(mainAxisSize:MainAxisSize.min,children:[for(var i=0;i<keys.length;i++)Padding(padding:const EdgeInsets.only(bottom:9),child:TextField(controller:ctrls[i],maxLines:[2,3,6,7,8,9].contains(i)?3:1,decoration:InputDecoration(labelText:names[i],border:const OutlineInputBorder())))]))),actions:[TextButton(onPressed:()=>Navigator.pop(ctx),child:const Text('إلغاء')),FilledButton(onPressed:(){final d=int.tryParse(ctrls.last.text);if(ctrls.first.text.trim().isEmpty||d==null||d<1||d>60)return;final m=<String,dynamic>{for(var i=0;i<keys.length-1;i++)keys[i]:ctrls[i].text,'duration':d,'id':old?['id']??DateTime.now().microsecondsSinceEpoch.toString(),if(old?['imageAsset'] is String)'imageAsset':old!['imageAsset'],if(old?['audioAsset'] is String)'audioAsset':old!['audioAsset'],if(old?['videoAsset'] is String)'videoAsset':old!['videoAsset']};Navigator.pop(ctx,m);},child:const Text('حفظ'))]));
    for(final c in ctrls){c.dispose();}if(result==null)return;
    setState((){if(old==null){scenes.add(result);}else{final i=scenes.indexWhere((s)=>s['id']==old['id']);if(i>=0)scenes[i]=result;}});await persist();
  }
  @override Widget build(BuildContext context){
    final total=scenes.fold<int>(0,(v,s)=>v+(s['duration'] as num? ??0).toInt());
    return Scaffold(appBar:AppBar(title:const Text('محرر مشروع الفيديو'),actions:[
      IconButton(tooltip:'حفظ',onPressed:()async{await persist();if(mounted)ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content:Text('تم حفظ المشروع')));},icon:const Icon(Icons.save)),
      IconButton(tooltip:'تصدير JSON',onPressed:()async{await persist();final root=await getApplicationDocumentsDirectory();final id=p['id'].toString().replaceAll(RegExp('[^a-zA-Z0-9_-]'),'');await Share.shareXFiles([XFile(root.path+'/video_projects/'+id+'.json')],text:'مشروع فيديو: '+p['name']);},icon:const Icon(Icons.ios_share)),
    IconButton(tooltip:'إدارة الأصول',onPressed:showAssets,icon:const Icon(Icons.perm_media_outlined)),
    ]),floatingActionButton:FloatingActionButton.extended(onPressed:()=>editScene(),icon:const Icon(Icons.add),label:const Text('إضافة مشهد')),
    body:ListView(padding:const EdgeInsets.all(12),children:[
      section('بيانات المشروع',[field('name'),field('targetAudience'),DropdownButtonFormField<String>(initialValue:p['platform'],decoration:const InputDecoration(labelText:'المنصة'),items:['Reels / Shorts / TikTok','YouTube','فيديو أفقي','أخرى'].map((v)=>DropdownMenuItem(value:v,child:Text(v))).toList(),onChanged:(v)=>p['platform']=v),DropdownButtonFormField<String>(initialValue:p['aspectRatio'],decoration:const InputDecoration(labelText:'نسبة العرض'),items:['9:16','16:9','1:1'].map((v)=>DropdownMenuItem(value:v,child:Text(v))).toList(),onChanged:(v)=>p['aspectRatio']=v)]),
      section('1 • الفكرة والسيناريو',[for(final k in ['topic','message','title','hook','retention','cta'])field(k,lines:2)]),
      section('2 • Character Sheet وStyle Guide',[for(final k in ['character','appearance','clothing','location','palette','style'])field(k,lines:2)]),
      section('3 • المشاهد واللقطات',[Text(scenes.length.toString()+' مشهد • '+total.toString()+' ثانية'),for(var i=0;i<scenes.length;i++)Card(child:ListTile(leading:CircleAvatar(child:Text((i+1).toString())),title:Text(scenes[i]['title']??'مشهد'),subtitle:Text((scenes[i]['duration']??0).toString()+' ث • '+(scenes[i]['goal']??'')+' • '+[(scenes[i]['imageAsset']!=null?'صورة':'').toString(),(scenes[i]['videoAsset']!=null?'فيديو':'').toString(),(scenes[i]['audioAsset']!=null?'صوت':'').toString()].where((v)=>v.isNotEmpty).join(' + ')),onTap:()=>editScene(old:scenes[i]),trailing:PopupMenuButton<String>(onSelected:(v)async{if(v=='edit'){editScene(old:scenes[i]);}else if(v=='image'){await attachSceneAsset(scenes[i],kind:'image');}else if(v=='video'){await attachSceneAsset(scenes[i],kind:'video');}else if(v=='audio'){await attachSceneAsset(scenes[i],kind:'audio');}else if(v=='delete'){
          final removed = scenes[i];
          final removedId = removed['id'];
          final paths = <String>[
            if (removed['imageAsset'] is String) removed['imageAsset'] as String,
            if (removed['audioAsset'] is String) removed['audioAsset'] as String,
            if (removed['videoAsset'] is String) removed['videoAsset'] as String,
          ];
          for (final path in paths) {
            final assetFile = File(path);
            if (await assetFile.exists()) await assetFile.delete();
          }
          final currentAssets = (p['assets'] as List? ?? <dynamic>[]);
          currentAssets.removeWhere((asset) =>
              asset is Map && (asset['sceneId'] == removedId || paths.contains(asset['path'])));
          p['assets'] = currentAssets;
          setState(() => scenes.removeAt(i));
          await persist();
        }else if(v=='up'&&i>0){setState(()=>scenes.insert(i-1,scenes.removeAt(i)));await persist();}else if(v=='down'&&i<scenes.length-1){setState(()=>scenes.insert(i+1,scenes.removeAt(i)));await persist();}},itemBuilder:(_)=>const [PopupMenuItem(value:'edit',child:Text('تعديل')),PopupMenuItem(value:'image',child:Text('إرفاق صورة للمشهد')),PopupMenuItem(value:'video',child:Text('إرفاق فيديو للمشهد')),PopupMenuItem(value:'audio',child:Text('إرفاق صوت للمشهد')),PopupMenuItem(value:'up',child:Text('لأعلى')),PopupMenuItem(value:'down',child:Text('لأسفل')),PopupMenuItem(value:'delete',child:Text('حذف'))])))]),
      section('4 • Timeline',[const Text('يتم توليد توقيت البداية والنهاية تلقائيًا من مدد المشاهد عند الحفظ.'),for(final s in scenes)Text('• '+(s['title']??'مشهد').toString()+': '+s['duration'].toString()+' ث — '+(s['voiceover']??'').toString().length.toString()+' حرف تعليق')]),
      const SizedBox(height:80),
    ]));
  }
}
