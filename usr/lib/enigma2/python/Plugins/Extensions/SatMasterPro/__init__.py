# -*- coding: utf-8 -*-
from __future__ import print_function, unicode_literals
import os

PLUGIN_VERSION = "3.1.0"
PLUGIN_NAME = "SatMasterPro"
PLUGIN_PATH = os.path.dirname(os.path.abspath(__file__))

TRANSLATIONS = {
    "ar": {
        "Blind Scan & Transponder Search": "البحث الأعمى والبحث عن الترددات",
        "AI Modern Transponders & Auto-Update": "البحث بالذكاء الاصطناعي وتحديث الترددات تلقائياً",
        "Channel Organizer & Favorites Picker": "منظم القنوات واختيار المفضلات",
        "Auto-Sort & Update Channel List": "ترتيب وتحديث قائمة القنوات تلقائياً",
        "Satellite & Transponder Manager": "إدارة الأقمار الصناعية والترددات",
        "Backup & Restore Channels": "النسخ الاحتياطي واستعادة القنوات",
        "Settings, Language & UI Theme": "الإعدادات واللغة وتخصيص الواجهة",
        "Check Online OTA Updates": "فحص التحديثات التلقائية عبر الإنترنت",
        "24/7 Quick Help & Box Diagnostics": "دليل المساعدة السريعة وفحص الجهاز",
        "Exit": "خروج",
        "Open": "فتح",
        "Quick Backup": "نسخة سريعة",
        "Help": "مساعدة",
        "OTA Update": "تحديث OTA التلقائي",
        "GitHub Store & Add Repo (E2Store)": "متجر GitHub وإضافة مستودع (E2Store)",
        "Start Scan": "بدء البحث",
        "Create Bouquets": "إنشاء المفضلات",
        "Pick Channels": "اختيار القنوات",
        "Save": "حفظ",
        "Cancel": "إلغاء",
        "Delete": "حذف",
        "Restore": "استعادة",
        "Add TP": "إضافة تردد",
        "Tuner": "التيونر",
        "Satellite": "القمر الصناعي",
        "Scan Mode": "وضع البحث",
        "Start Frequency (MHz)": "تردد البداية (MHz)",
        "End Frequency (MHz)": "تردد النهاية (MHz)",
        "Step (MHz)": "خطوة التردد (MHz)",
        "Polarization": "الاستقطاب",
        "FTA Only (Free Channels)": "القنوات المفتوحة فقط (FTA)",
        "Network Search (NIT)": "البحث الشبكي (NIT)",
        "Clear Before Scan": "مسح القديم قبل البحث",
        "Prompt Favorites After Scan": "طلب إنشاء المفضلات بعد البحث",
        "Scan finished! Open Interactive Favorites Builder now?": "انتهى البحث! هل تريد فتح منشئ المفضلات لاختيار قنواتك المفضلة الآن؟",
        "Live Feeds Hunter & BISS Radar": "رادار الفيدز والمباريات الحية (BISS / 4:2:2)",
        "Smart Deduplication (Keep Best HD/SNR)": "منع التكرار الذكي (الاحتفاظ بأقوى إشارة وأعلى دقة)",
        "Zero-Junk Filter (Skip Data/Test/Closed CA)": "الفلترة الاستباقية (تجاهل قنوات الداتا والتشفير المغلق)",
        "Auto New Finds Bouquet": "إنشاء باقة القنوات الجديدة المكتشفة تلقائياً",
        "Sync Global Transponders Now (KingOfSat / Web)": "مزامنة الأقمار والترددات العالمية الآن (KingOfSat / Web)",
        "Periodic Global Sync Interval": "فترة التحديث الدوري التلقائي من المواقع العالمية",
        "Auto-Scan New Global Transponders": "البحث التلقائي عند اكتشاف ترددات عالمية جديدة",
        "Per-Satellite Favorites Mode": "مفضلات مستقلة لكل قمر صناعي (كل قمر له مفضلاته)",
        "Sync Global Sats": "مزامنة كل الأقمار",
        "Scan Sat": "بحث القمر",
    },
    "fr": {
        "Blind Scan & Transponder Search": "Recherche Aveugle & Transpondeurs",
        "AI Modern Transponders & Auto-Update": "IA Transpondeurs Modernes & Mise à jour Auto",
        "Channel Organizer & Favorites Picker": "Organisateur de Chaînes & Favoris",
        "Auto-Sort & Update Channel List": "Tri Automatique & Mise à jour Chaînes",
        "Satellite & Transponder Manager": "Gestion Satellites & Transpondeurs",
        "Backup & Restore Channels": "Sauvegarde & Restauration Chaînes",
        "Settings, Language & UI Theme": "Paramètres, Langue & Thème UI",
        "Check Online OTA Updates": "Vérifier les Mises à jour OTA",
        "24/7 Quick Help & Box Diagnostics": "Aide Rapide & Diagnostic Récepteur",
        "Exit": "Quitter",
        "Open": "Ouvrir",
        "Quick Backup": "Sauvegarde",
        "Help": "Aide",
        "OTA Update": "MàJ OTA Auto",
        "GitHub Store & Add Repo (E2Store)": "Boutique GitHub & Ajouter Dépôt (E2Store)",
        "Start Scan": "Lancer Scan",
        "Create Bouquets": "Créer Favoris",
        "Pick Channels": "Choisir Chaînes",
        "Save": "Enregistrer",
        "Cancel": "Annuler",
        "Delete": "Supprimer",
        "Restore": "Restaurer",
        "Add TP": "Ajouter TP",
        "Tuner": "Tuner",
        "Satellite": "Satellite",
        "Scan Mode": "Mode de recherche",
        "Start Frequency (MHz)": "Fréquence Début (MHz)",
        "End Frequency (MHz)": "Fréquence Fin (MHz)",
        "Step (MHz)": "Pas (MHz)",
        "Polarization": "Polarisation",
        "FTA Only (Free Channels)": "Chaînes en clair (FTA)",
        "Network Search (NIT)": "Recherche Réseau (NIT)",
        "Clear Before Scan": "Effacer avant recherche",
        "Prompt Favorites After Scan": "Proposer favoris après scan",
        "Scan finished! Open Interactive Favorites Builder now?": "Recherche terminée ! Ouvrir l'assistant de création des favoris maintenant ?",
        "Live Feeds Hunter & BISS Radar": "Radar Feeds & Matchs en Direct (BISS / 4:2:2)",
        "Smart Deduplication (Keep Best HD/SNR)": "Anti-Doublons Intelligent (Meilleur HD/SNR)",
        "Zero-Junk Filter (Skip Data/Test/Closed CA)": "Filtre Zéro-Déchets (Ignorer Data/Test/OSN)",
        "Auto New Finds Bouquet": "Bouquet Automatique Nouvelles Chaînes",
        "Sync Global Transponders Now (KingOfSat / Web)": "Synchroniser Satellites & Transpondeurs (Web)",
        "Periodic Global Sync Interval": "Intervalle de Synchronisation Périodique",
        "Auto-Scan New Global Transponders": "Scan Auto des Nouveaux Transpondeurs",
        "Per-Satellite Favorites Mode": "Favoris Séparés par Satellite",
        "Sync Global Sats": "Sync Satellites",
        "Scan Sat": "Scanner Sat",
    },
    "de": {
        "Blind Scan & Transponder Search": "Blindscan & Transpondersuche",
        "Channel Organizer & Favorites Picker": "Kanalmanager & Favoritenauswahl",
        "Auto-Sort & Update Channel List": "Kanalliste automatisch sortieren",
        "Satellite & Transponder Manager": "Satelliten & Transponder Manager",
        "Backup & Restore Channels": "Kanäle Sichern & Wiederherstellen",
        "Settings, Language & UI Theme": "Einstellungen, Sprache & Design",
        "Check Online OTA Updates": "Online OTA-Updates prüfen",
        "24/7 Quick Help & Box Diagnostics": "Schnellhilfe & Box-Diagnose",
        "Exit": "Beenden",
        "Open": "Öffnen",
        "OTA Update": "Auto OTA-Update",
        "GitHub Store & Add Repo (E2Store)": "GitHub Store & Repo hinzufügen (E2Store)",
        "Start Scan": "Suche starten",
        "Save": "Speichern",
        "Cancel": "Abbrechen",
    },
    "es": {
        "Blind Scan & Transponder Search": "Búsqueda Ciega y Transpondedores",
        "Channel Organizer & Favorites Picker": "Organizador y Selector de Favoritos",
        "Auto-Sort & Update Channel List": "Ordenar y Actualizar Canales",
        "Satellite & Transponder Manager": "Gestor de Satélites y Transpondedores",
        "Backup & Restore Channels": "Copia de Seguridad y Restauración",
        "Settings, Language & UI Theme": "Ajustes, Idioma y Tema Visual",
        "Check Online OTA Updates": "Buscar Actualizaciones OTA",
        "24/7 Quick Help & Box Diagnostics": "Ayuda Rápida y Diagnóstico",
        "Exit": "Salir",
        "Open": "Abrir",
        "OTA Update": "Actualización OTA",
        "GitHub Store & Add Repo (E2Store)": "Tienda GitHub y Añadir Repo (E2Store)",
        "Start Scan": "Iniciar Búsqueda",
        "Save": "Guardar",
        "Cancel": "Cancelar",
    },
    "tr": {
        "Blind Scan & Transponder Search": "Kör Tarama ve Transponder Arama",
        "Channel Organizer & Favorites Picker": "Kanal Düzenleyici ve Favori Seçici",
        "Auto-Sort & Update Channel List": "Otomatik Kanal Sıralama ve Güncelleme",
        "Satellite & Transponder Manager": "Uydu ve Transponder Yöneticisi",
        "Backup & Restore Channels": "Kanal Yedekleme ve Geri Yükleme",
        "Settings, Language & UI Theme": "Ayarlar, Dil ve Arayüz Teması",
        "Check Online OTA Updates": "Çevrimiçi OTA Güncelleme Kontrolü",
        "24/7 Quick Help & Box Diagnostics": "Hızlı Yardım ve Cihaz Tanılama",
        "Exit": "Çıkış",
        "Open": "Aç",
        "OTA Update": "Otomatik OTA",
        "GitHub Store & Add Repo (E2Store)": "GitHub Mağazası ve Repo Ekle (E2Store)",
        "Start Scan": "Taramayı Başlat",
        "Save": "Kaydet",
        "Cancel": "İptal",
    },
}

_ACTIVE_LANG = "auto"


def set_plugin_language(lang_code):
    global _ACTIVE_LANG
    _ACTIVE_LANG = lang_code or "auto"


def get_effective_language():
    if _ACTIVE_LANG and _ACTIVE_LANG != "auto":
        return _ACTIVE_LANG
    try:
        from Components.Language import language
        sys_lang = language.getLanguage()[:2].lower()
        if sys_lang in TRANSLATIONS:
            return sys_lang
    except Exception:
        pass
    return "en"


def _(txt):
    lang = get_effective_language()
    return TRANSLATIONS.get(lang, {}).get(txt, txt)
