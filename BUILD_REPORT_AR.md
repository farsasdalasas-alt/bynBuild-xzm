# تقرير البناء — F Engine Test 0.1.7 (إصلاح تسليم APK)

## سبب الفشل
من سجلك: `Failed to CreateArtifact: Artifact storage quota has been hit`.

## التعديلات (في `.github/workflows/build.yml` وهذا التقرير فقط)
- APK والسجلات تنتقل من وظيفة `apk` إلى `deliver` عبر Actions cache (حصة منفصلة عن artifacts).
- `deliver` ترفعها إلى مسودة Release، ثم تنزّل app.apk من جديد وتطابق SHA-256 وتتحقق من التوقيع بـ apksigner. أي فشل يُفشل البناء.
- رفع artifact باسم `apk` بقي اختيارياً (`continue-on-error`) لأجل BynBuild، ومدته يوم. حُذف رفع artifact السجلات.
- `contents: write` بقيت في `deliver` فقط، وحُذفت `actions: read`. لا أسرار جديدة.
- خطوة البناء وفحوصها (APK وAndroidManifest وclasses.dex وlibgodot_android.so والتوقيع) لم تتغير. لم يتغير الكود ولا الاختبارات، ولم يبدأ M1.

## الاختبارات المنفذة محلياً
| الفحص | النتيجة |
|---|---|
| استيراد المشروع (Godot 4.8-stable) | PASS |
| test_states.gd | PASS |
| mutate.py | 15 من 15، والأصل PASS بعدها |
| سكربتا stage وdeliver مع gh وapksigner وهميين | 6 من 6 (نجاح، فشل بناء، فشل رفع، فشل تنزيل، ملف تالف، توقيع خاطئ) |
| تشغيل GitHub Actions الفعلي (cache وRelease) | لم يُنفّذ |
| بناء APK وتوقيعه | لم يُنفّذ (لا Android SDK هنا) |
| BynBuild والهاتف | لم يُنفّذ |

## شروط التنزيل
- مسودة Release تظهر فقط لمن يملك صلاحية الكتابة على المستودع، بعد تسجيل الدخول.
- BynBuild قد يعرض فشلاً أو لا يعرض رابط APK ما دامت حصة artifacts ممتلئة، حتى لو نجح البناء.
