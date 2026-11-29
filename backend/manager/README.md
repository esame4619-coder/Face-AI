# Face AI Processing Manager

مدير مركزي يوزّع الطلبات بالتناوب على العمال المسجلين، ويطبّق حصة يومية مشتركة مقدارها 7 طلبات لكل عامل بتوقيت السعودية. الحصة مشتركة بين جميع أدوات المعالجة.

## إعداد التشغيل
- شغّل الحاوية مع مجلد دائم `/data` حتى لا تضيع قاعدة بيانات الحصص.
- اضبط `MANAGER_API_KEY` بمفتاح طويل عشوائي.
- اضبط `WORKERS_JSON` كمصفوفة JSON، مثال:

```json
[
  {"name":"gpu-01","url":"https://worker-01.example.com","api_key":"WORKER_SECRET"},
  {"name":"gpu-02","url":"https://worker-02.example.com","api_key":"WORKER_SECRET"}
]
```

- اضبط `DAILY_JOBS_PER_WORKER=7` و`MAX_BODY_MB=220`.
- وجّه التطبيق إلى عنوان المدير واحفظ نفس مفتاح `MANAGER_API_KEY` في إعدادات التطبيق.

## واجهات المدير
`GET /health`, `GET /pool/status` (يتطلب مفتاحاً)، وPOST للمسارات `/api/faceswap`, `/api/faceswap-video`, `/api/video-faces`, `/api/enhance`, `/api/change-voice`, `/api/voice-clone`, `/api/music`.

المدير لا ينشئ خوادم GPU تلقائياً ولا يحتوي محركات الذكاء الاصطناعي؛ كل عامل يجب أن يوفّر هذه المسارات. أضف 10 عمال أو أكثر في `WORKERS_JSON`. عند نفاد الحصص أو عدم توفر عامل، يعيد المدير 503 ولا يدّعي نجاح المعالجة.
