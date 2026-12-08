# SatMaster Pro mizou1984 v3.1.0 — Enigma2 Satellite Blind Scan & Per-Satellite Bouquet Suite

[![Enigma2 CI & IPK Release](https://github.com/satmaster-team/enigma2-satmasterpro/actions/workflows/release-ipk.yml/badge.svg)](https://github.com/satmaster-team/enigma2-satmasterpro/actions)
![Version 3.1.0](https://img.shields.io/badge/Version-3.1.0-cyan)
![Python 2.7 / 3.x](https://img.shields.io/badge/Python-2.7%20%7C%203.8%2B-blue)
![License GPLv3](https://img.shields.io/badge/License-GPLv3-green)

**SatMaster Pro mizou1984 v3.1.0** هو بلوجن احترافي حصري بواجهة Full HD 1920x1080 لأجهزة الاستقبال العاملة بنظام **Enigma2** (Egami, OpenATV, OpenPLi, VTi, BlackHole, Pure2, DreamOS).

---

## ما الجديد في الإصدار الرسمي v3.1.0 | What's New in v3.1.0

- **زر تحديث OTA مباشر مكان زر المساعدة (الزر الأزرق)**: الضغط على الزر الأزرق في الشاشة الرئيسية يقوم مباشرة بفحص وتحميل وتثبيت أحدث نسخة **v3.1.0** عبر الإنترنت لجميع المستخدمين بدون أخطاء 404.
- **أيقونة البلوجن الجديدة باسم `mizouh1984`**: تصميم احترافي ثلاثي الأبعاد يحمل اسم `mizouh1984` في قائمة البلوجنز وواجهات Full HD.
- **مفضلات مستقلة لكل قمر صناعي (Per-Satellite Favorites)**: فرز وتنظيم المفضلات حسب كل قمر صناعي تلقائياً من بيانات `lamedb` (`Nilesat 7.0W`, `Hotbird 13.0E`, `Astra 19.2E`, `Astra 4.8E`, `Express 80.0E`...) مع الحفاظ على باقة الفيدز وباقة القنوات الجديدة.
- **مزامنة كافة الأقمار العالمية (Full Global Satellites Sync)**: جلب وتحديث قائمة الأقمار والترددات العالمية بالكامل إلى `/etc/tuxbox/satellites.xml` بدلاً من الاقتصار على قمرين فقط.
- **التقاط كامل الترددات بدون تخطي (Full Transponder Lock Priority)**: إعطاء الأولوية لترددات التيونر الفعلية و`satellites.xml` وكشف `DVB-S / DVB-S2` و`QPSK / 8PSK` بدقة دون استبدالها بتخمينات خاطئة.
- **البحث بالذكاء الاصطناعي المباشر بدون توقف**: تحديث الترددات تلقائياً والانتقال فوراً إلى مسح الترددات والقنوات بنقرة زر.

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
4. **النسخ الاحتياطي والاستعادة (`SatMasterBackupScreen`)** و **التحديث التلقائي بالزر الأزرق عبر OTA (GitHub Releases + Public IPK Feed)**.

---

## التثبيت السريع | Quick Installation (v3.1.0)

### 1. التثبيت المحلي من مجلد مضغوط على الهارد (/hdd):
```sh
sh /hdd/enigma2-satmasterpro-github-repo/install.sh
```

### 2. التثبيت المباشر عبر GitHub أو متجر E2Store:
```sh
wget -qO- https://raw.githubusercontent.com/satmaster-team/enigma2-satmasterpro/main/install.sh | sh
```

- **رابط متجر E2Store JSON Feed**:
  `https://raw.githubusercontent.com/satmaster-team/enigma2-satmasterpro/main/e2store.json`

---

## الملفات المطلوب رفعها على GitHub في كل تحديث جديد | Files to Push on Every Update

1. **عند الرفع الأول (Initial Upload)**: ارفع كل ملفات الحزمة الموجودة داخل الـ ZIP كما هي (`README.md`, `e2store.json`, `LICENSE`, `.gitignore`, `CONTROL/`, `usr/`, `build_ipk.sh`, `install.sh`, `.github/workflows/release-ipk.yml`, `tests/`).
2. **في كل تحديث جديد (On Every New Update)**:
   - `usr/lib/enigma2/python/Plugins/Extensions/SatMasterPro/__init__.py` (تحديث `PLUGIN_VERSION`)
   - `CONTROL/control` (تحديث سطر `Version:` و`Description:`)
   - `e2store.json` (تحديث `version` و`download_url` و`changelog`)
   - `README.md` و `build_ipk.sh` و `.github/workflows/release-ipk.yml`
   - الملفات البرمجية المعدّلة داخل `usr/lib/enigma2/python/Plugins/Extensions/SatMasterPro/*.py`
   - ثم إنشاء **Tag & GitHub Release** جديد (مثال: `git tag v3.2.0 && git push origin v3.2.0`) ليتم بناء ملف `.ipk` تلقائياً في **Releases** ويصل التحديث للناس عبر OTA!
