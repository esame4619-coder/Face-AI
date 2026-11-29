import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:face_ai/main.dart';

void main() {
  testWidgets('Arabic home screen starts successfully', (tester) async {
    await tester.pumpWidget(const MohtarifAI());
    await tester.pumpAndSettle();

    expect(find.text('استوديو الذكاء الاصطناعي'), findsWidgets);
    expect(find.text('عالمك الإبداعي بين إيديك'), findsOneWidget);
    expect(find.text('أدواتك الإبداعية'), findsOneWidget);
    expect(find.text('تبديل الوجوه'), findsOneWidget);
    expect(find.text('استوديو الفيديو'), findsOneWidget);
  });

  testWidgets('voice cloning screen can be opened', (tester) async {
    await tester.pumpWidget(const MohtarifAI());
    final tile = find.text('استنساخ الأصوات');
    await tester.scrollUntilVisible(
      tile,
      250,
      scrollable: find.byType(Scrollable).first,
    );
    await tester.tap(tile);
    await tester.pumpAndSettle();
    expect(find.text('حفظ إعدادات نموذج الصوت'), findsOneWidget);
    expect(find.textContaining('تقدر تحفظ عينة الصوت'), findsOneWidget);
  });

  testWidgets('song studio exposes project preparation controls', (tester) async {
    await tester.pumpWidget(const MohtarifAI());
    final tile = find.text('صناعة الأغاني');
    await tester.scrollUntilVisible(
      tile,
      250,
      scrollable: find.byType(Scrollable).first,
    );
    await tester.tap(tile);
    await tester.pumpAndSettle();
    expect(find.text('اسم الأغنية (اختياري)'), findsOneWidget);
    expect(find.text('حفظ مشروع الأغنية'), findsOneWidget);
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
    await tester.pumpWidget(const MohtarifAI());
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
}
