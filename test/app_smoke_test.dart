import 'package:flutter/widgets.dart';
// ignore: deprecated_member_use
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:flutter/services.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:face_ai/main.dart';

void main() {
  void useLargeViewport(WidgetTester tester) {
    tester.view.physicalSize = const Size(1080, 1920);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
  }

  testWidgets('Arabic home screen starts successfully', (tester) async {
    useLargeViewport(tester);
    await tester.pumpWidget(const GeneralAI());
    await tester.pumpAndSettle();

    expect(find.text('General AI'), findsWidgets);
    expect(find.text('عالمك الإبداعي بين إيديك'), findsOneWidget);
    expect(find.text('أدواتك الإبداعية'), findsOneWidget);
    expect(find.text('تبديل الوجوه'), findsOneWidget);
    expect(find.text('استوديو الفيديو'), findsOneWidget);
    expect(find.text('يتطلب محركًا متصلًا'), findsNWidgets(2));
  });

  testWidgets('voice cloning screen can be opened', (tester) async {
    useLargeViewport(tester);
    await tester.pumpWidget(const GeneralAI());
    final tile = find.text('استنساخ الأصوات');
    await tester.scrollUntilVisible(
      tile,
      250,
      scrollable: find.byType(Scrollable).first,
    );
    await tester.tap(tile);
    await tester.pumpAndSettle();
    expect(find.text('توليد الكلام بالصوت المستنسخ وحفظ WAV'), findsOneWidget);
    expect(find.textContaining('يمكنك حفظ عينة الصوت وإعدادات النموذج'), findsOneWidget);
    expect(find.text('اسم نموذج الصوت'), findsOneWidget);
    expect(find.text('لغة النطق'), findsOneWidget);
    expect(find.textContaining('موافقة صاحب الصوت'), findsOneWidget);
    expect(find.textContaining('النص الذي تريد أن يقرأه الصوت'), findsOneWidget);
  });

  testWidgets('song studio exposes project preparation controls', (tester) async {
    useLargeViewport(tester);
    await tester.pumpWidget(const GeneralAI());
    final tile = find.text('صناعة الأغاني');
    await tester.scrollUntilVisible(
      tile,
      250,
      scrollable: find.byType(Scrollable).first,
    );
    await tester.tap(tile);
    await tester.pumpAndSettle();
    expect(find.text('اسم الأغنية (اختياري)'), findsOneWidget);
    expect(find.text('توليد الأغنية وحفظ MP3'), findsOneWidget);
    await tester.tap(find.byWidgetPredicate((widget) => widget.runtimeType.toString().startsWith('DropdownButtonFormField')).first);
    await tester.pumpAndSettle();
    expect(find.text('مهرجانات'), findsOneWidget);
    await tester.tap(find.text('مهرجانات').last);
    await tester.pumpAndSettle();
    await tester.tap(find.byWidgetPredicate((widget) => widget.runtimeType.toString().startsWith('DropdownButtonFormField')).at(1));
    await tester.pumpAndSettle();
    expect(find.text('صحوة بعد الوجع'), findsOneWidget);
  });

  testWidgets('voice changer exposes the three voice categories', (tester) async {
    useLargeViewport(tester);
    await tester.pumpWidget(const GeneralAI());
    final tile = find.text('تغيير الأصوات');
    await tester.scrollUntilVisible(
      tile,
      250,
      scrollable: find.byType(Scrollable).first,
    );
    await tester.tap(tile);
    await tester.pumpAndSettle();
    expect(find.text('نوع الصوت البديل'), findsOneWidget);
    expect(find.text('تحويل الصوت وحفظ MP3'), findsOneWidget);
  });
  testWidgets('video planner opens from the main tools list', (tester) async {
    useLargeViewport(tester);
    const channel = MethodChannel('plugins.flutter.io/path_provider');
    tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(
      channel,
      (call) async => '/tmp/face_ai_test_documents',
    );
    addTearDown(() => tester.binding.defaultBinaryMessenger
        .setMockMethodCallHandler(channel, null));

    await tester.pumpWidget(const GeneralAI());
    final tile = find.text('مساعد صناعة الفيديو');
    await tester.scrollUntilVisible(
      tile,
      250,
      scrollable: find.byType(Scrollable).first,
    );
    await tester.tap(tile);
    // The planner may keep an indeterminate progress animation alive while
    // loading local projects, so advance the route without waiting for global
    // animation settlement.
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 500));
    await tester.pump();
    expect(find.text('مساعد صناعة الفيديو'), findsOneWidget);
    expect(find.text('مشروع جديد'), findsOneWidget);
  });

  testWidgets('server connection controls are available for the server-linking phase', (tester) async {
    // Keep the settings test independent of Android/iOS preference channels.
    SharedPreferences.setMockInitialValues({});
    useLargeViewport(tester);
    await tester.pumpWidget(const GeneralAI());
    await tester.tap(find.text('الإعدادات'));
    await tester.pumpAndSettle();

    expect(find.text('ربط المعالجة الذكية'), findsOneWidget);
    expect(find.text('رابط مدير المعالجة'), findsNothing);

    await tester.tap(find.text('ربط المعالجة الذكية'));
    await tester.pumpAndSettle();
    // The manager URL is discovered from the published discovery file;
    // the settings screen intentionally exposes only the optional API key.
    expect(find.text('رابط مدير المعالجة'), findsNothing);
    expect(find.text('مفتاح المدير'), findsOneWidget);
    expect(find.textContaining('عنوان المدير يُقرأ تلقائيًا'), findsOneWidget);
  });

}
