<div align="center">

# 🛰️ SatMaster Pro mizou1984 v3.3.0
### Enigma2 Satellite Blind Scan & Per-Satellite Bouquet Suite

[![CI & Release](https://github.com/mizouh1984/SatMaster-Pro-mizou1984/actions/workflows/release.yml/badge.svg)](https://github.com/mizouh1984/SatMaster-Pro-mizou1984/actions)
![Version](https://img.shields.io/badge/Version-3.3.0-00e5ff?style=flat-square)
![Enigma2](https://img.shields.io/badge/Python-2.7%20%7C%203.x-blue?style=flat-square)
![Skin](https://img.shields.io/badge/Skin-FHD%201920x1080-orange?style=flat-square)
![License](https://img.shields.io/badge/License-GPLv3-green?style=flat-square)

**بلوجن احترافي بواجهة Full HD لأجهزة Enigma2**  
*(OpenPLi • OpenATV • EGAMI • VTi • BlackHole • Pure2 • DreamOS)*

[🌐 الموقع الرسمي](https://mizouh1984.github.io/SatMaster-Pro-mizou1984/) • [📥 تحميل مباشر v3.3.0 (.ipk)](https://github.com/mizouh1984/SatMaster-Pro-mizou1984/releases/download/v3.3.0/enigma2-plugin-extensions-satmasterpro_3.3.0_all.ipk) • [🏪 متجر E2Store](https://mizouh1984.github.io/)

</div>

---

## ⚡ التثبيت السريع | Quick Install

انسخ هذا الأمر والصقه في التيرمينال (**Telnet / SSH**):

```sh
wget --no-check-certificate -qO- https://raw.githubusercontent.com/mizouh1984/SatMaster-Pro-mizou1984/main/install.sh | sh
```

**أو التثبيت المباشر لحزمة IPK (v3.3.0):**
```sh
opkg update && opkg install --force-overwrite https://github.com/mizouh1984/SatMaster-Pro-mizou1984/releases/download/v3.3.0/enigma2-plugin-extensions-satmasterpro_3.3.0_all.ipk
```

---

## ✨ مميزات الإصدار v3.3.0 | What's New

* **📂 مفضلات مستقلة لكل قمر (Per-Satellite Favorites):** فرز وتنظيم المفضلات تلقائياً لكل قمر (`Nilesat`, `Hotbird`, `Astra`...) مع باقات الرياضة والأفلام والفيدز و`★ New Finds`.
* **🌍 مزامنة الأقمار العالمية (Global Satellites Sync):** تحديث قائمة الأقمار والترددات العالمية بالكامل إلى `/etc/tuxbox/satellites.xml` بنقرة واحدة.
* **📡 التقاط كامل الترددات (Full Transponder Lock):** كشف دقيق لأنظمة `DVB-S / DVB-S2 / S2X` و`QPSK / 8PSK` دون تخطي أي تردد.
* **🤖 البحث الذكي المباشر (AI Smart Discovery):** تحديث الترددات والمسح الفوري للقنوات وحفظها في `lamedb`.
* **🔄 النسخ الاحتياطي والتحديث OTA:** حفظ واستعادة القنوات والمفضلات، والتحديث التلقائي عبر GitHub و**E2Store**.

---

<div align="center">
Developed by <b>mizouh1984 (Hamza Alia)</b>
</div>
