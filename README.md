# SatMaster Pro mizou1984 v3.0.0 — Enigma2 Satellite Blind Scan & Per-Satellite Bouquet Suite

[![Enigma2 CI & IPK Release](https://github.com/satmaster-team/enigma2-satmasterpro/actions/workflows/release-ipk.yml/badge.svg)](https://github.com/satmaster-team/enigma2-satmasterpro/actions)
![Version 3.0.0](https://img.shields.io/badge/Version-3.0.0-cyan)
![Python 2.7 / 3.x](https://img.shields.io/badge/Python-2.7%20%7C%203.8%2B-blue)
![License GPLv3](https://img.shields.io/badge/License-GPLv3-green)

**SatMaster Pro mizou1984 v3.0.0** هو بلوجن احترافي حصري بواجهة Full HD 1920x1080 لأجهزة الاستقبال العاملة بنظام **Enigma2** (Egami, OpenATV, OpenPLi, VTi, BlackHole, Pure2, DreamOS).

---

## ما الجديد في الإصدار الرسمي v3.0.0 | What's New in v3.0.0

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
4. **النسخ الاحتياطي والاستعادة (`SatMasterBackupScreen`)** و **التحديث التلقائي عبر GitHub Releases (OTA)**.

---

## التثبيت السريع | Quick Installation (v3.0.0)

### 1. التثبيت المحلي من مجلد مضغوط على الهارد (/hdd):
```sh
sh /hdd/enigma2-satmasterpro-github-repo/install.sh
```

### 2. التثبيت المباشر عبر GitHub:
```sh
wget -qO- https://raw.githubusercontent.com/satmaster-team/enigma2-satmasterpro/main/install.sh | sh
```
