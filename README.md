# SatMaster Pro mizou1984 v3.3.0 — Enigma2 Satellite Blind Scan & Per-Satellite Bouquet Suite

[![Enigma2 CI & IPK Release](https://github.com/mizouh1984/SatMaster-Pro-mizou1984/actions/workflows/release-ipk.yml/badge.svg)](https://github.com/mizouh1984/SatMaster-Pro-mizou1984/actions)
![Version 3.3.0](https://img.shields.io/badge/Version-3.3.0-cyan)
![Python 2.7 / 3.x](https://img.shields.io/badge/Python-2.7%20%7C%203.8%2B-blue)
![License GPLv3](https://img.shields.io/badge/License-GPLv3-green)

**SatMaster Pro mizou1984 v3.3.0** هو بلوجن احترافي حصري بواجهة Full HD 1920x1080 لأجهزة الاستقبال العاملة بنظام **Enigma2** (Egami, OpenATV, OpenPLi, VTi, BlackHole, Pure2, DreamOS).

---

## ما الجديد في الإصدار الرسمي v3.3.0 | What's New in v3.3.0

- **ظهور نافذة التحديث التلقائي فور دخول البلوجن**: بمجرد فتح SatMaster Pro يتم فحص التحديثات تلقائياً وتظهر نافذة التحميل والتثبيت مباشرة دون انتظار الضغط على الزر الأزرق.
- **إصلاح خطأ opkg (65280) نهائياً + تثبيت بايثون مباشر**: تنظيف قفل opkg التلقائي، بناء حزم IPK بصيغة ustar متوافقة مع كافة صور Enigma2، وتفعيل مثبّت بايثون مدمج احتياطي مع اقتراح إعادة تشغيل واجهة Enigma2 فور التحديث.
- **نصوص تحديث نظيفة بدون أكواد Markdown**: تنسيق إشعارات الإصدار في Enigma2 بشكل واضح ومقروء.
- **إصدار تلقائي من GitHub عند كل تحديث**: بمجرد رفع الكود المعدّل إلى فرع `main` يقوم GitHub Actions تلقائياً ببناء ملف `.ipk` وإصدار Tag و GitHub Release جديد فوراً.
- **أيقونة `mizouh1984` + مفضلات لكل قمر صناعي + مزامنة كافة الأقمار العالمية**.

---

## المميزات الفعلية على جهاز الاستقبال | Real Receiver Features

1. **شاشة البحث والترددات الكاملة (`SatMasterBlindScanScreen`)**:
   - اختيار التيونر الفعلي (`DVB-S/S2/S2X`) وكافة الأقمار الصناعية من إعدادات الطبق و`satellites.xml` والكتالوج العالمي.
   - أوضاع بحث سريعة (`Global Live Web Sync ~1-2 min`, `Fast NIT`, `AI Smart Discovery`, `Live Feeds Hunter`, `Smart Gap Blind Sweep ~3-5 min`).
   - تشغيل محرك البحث الحقيقي (`ServiceScan`) مع حفظ القنوات في `lamedb`.
2. **منشئ المفضلات حسب كل قمر (`SatMasterBouquetBuilderScreen` & `SatMasterChannelPickerScreen`)**:
   - قراءة جميع القنوات الفعلية من `/etc/enigma2/lamedb` و `lamedb5` وتحديد القمر من `namespace`.
   - إنشاء باقات مفضلات مخصصة لكل قمر صناعي على حدة بالإضافة لباقات الرياضة والأفلام والفيدز (`BISS / 4:2:2`) و`★ New Finds`.
3. **إدارة الأقمار الصناعية والترددات (`SatMasterSatelliteScreen`)**:
   - تصفح وإضافة وحذف ومزامنة جميع الأقمار والترددات العالمية مباشرة داخل `/etc/tuxbox/satellites.xml` مع إمكانية فحص القمر مباشرة.
4. **النسخ الاحتياطي والاستعادة (`SatMasterBackupScreen`)** و **التحديث التلقائي الفوري عند فتح البلوجن وبالزر الأزرق OTA**.

---

## التثبيت السريع | Quick Installation (v3.3.0)

### 1. التثبيت المحلي من مجلد مضغوط على الهارد (/hdd):
```sh
sh /hdd/enigma2-satmasterpro-github-repo/install.sh
```

### 2. التثبيت المباشر عبر GitHub أو متجر E2Store:
```sh
wget -qO- https://raw.githubusercontent.com/mizouh1984/SatMaster-Pro-mizou1984/main/install.sh | sh
```

- **رابط متجر E2Store JSON Feed**:
  `https://raw.githubusercontent.com/mizouh1984/SatMaster-Pro-mizou1984/main/e2store.json`

---

## إطلاق التحديثات التلقائية على GitHub | Automatic GitHub Releases

1. **عند الرفع الأول (Initial Upload)**: ارفع كل ملفات الحزمة الموجودة داخل الـ ZIP كما هي (`README.md`, `e2store.json`, `LICENSE`, `.gitignore`, `CONTROL/`, `usr/`, `build_ipk.sh`, `install.sh`, `.github/workflows/release-ipk.yml`, `tests/`).
2. **في كل تحديث جديد (On Every New Update)**:
   - عدّل `PLUGIN_VERSION` داخل `usr/lib/enigma2/python/Plugins/Extensions/SatMasterPro/__init__.py` (مثلاً إلى `3.4.0`) وأي ملفات بايثون عدلتها.
   - ارفع التغييرات إلى فرع `main` على GitHub؛ وسيقوم ملف `.github/workflows/release-ipk.yml` تلقائياً بمزامنة `CONTROL/control` و`e2store.json`، وبناء حزمة `.ipk`، وإنشاء Tag و **GitHub Release** رسمي يصل فوراً للجميع عبر OTA!
