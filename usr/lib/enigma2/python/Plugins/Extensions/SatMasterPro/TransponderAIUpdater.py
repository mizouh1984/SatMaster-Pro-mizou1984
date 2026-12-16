# -*- coding: utf-8 -*-
"""
TransponderAIUpdater.py
Queries the Gemini AI Transponder Feed (or offline modern transponder registry),
compares against /etc/tuxbox/satellites.xml, inserts new modern transponders automatically,
and returns newly discovered transponders so the user is prompted to scan them immediately.
"""
from __future__ import print_function, unicode_literals
import json
import os
import re
import sys
import time
from .CompatLayer import http_get_json, http_get_text, Request, urlopen
from .SatelliteManager import SatelliteManager

if sys.version_info[0] >= 3:
    from urllib.parse import quote as url_quote
else:
    from urllib import quote as url_quote


GLOBAL_SATELLITES_XML_MIRRORS = (
    ("global-oe-alliance", "https://raw.githubusercontent.com/oe-alliance/oe-alliance-tuxbox-common/master/src/satellites.xml"),
    ("global-openpli", "https://raw.githubusercontent.com/OpenPLi/tuxbox-xml/master/xml/satellites.xml"),
)
DEFAULT_GLOBAL_XML_CACHE = "/tmp/satmaster_global_satellites.xml"
DEFAULT_SYNC_STATE_FILE = "/etc/enigma2/satmaster_sync_state.json"

# Verified modern DVB-S/S2 transponders catalog for major satellites (fallback when offline)
MODERN_TRANSPONDER_CATALOG = {
    -70: [
        {"frequency": 10727, "polarization": "H", "symbolRate": 27500, "system": "DVB-S", "modulation": "QPSK", "channelsHint": "Nilesat General / News"},
        {"frequency": 10758, "polarization": "V", "symbolRate": 27500, "system": "DVB-S", "modulation": "QPSK", "channelsHint": "Nilesat Arabic TV"},
        {"frequency": 10796, "polarization": "V", "symbolRate": 27500, "system": "DVB-S", "modulation": "QPSK", "channelsHint": "Nilesat Variety"},
        {"frequency": 10815, "polarization": "H", "symbolRate": 27500, "system": "DVB-S", "modulation": "QPSK", "channelsHint": "Nilesat / Eutelsat 7W HD"},
        {"frequency": 10853, "polarization": "H", "symbolRate": 27500, "system": "DVB-S2", "modulation": "8PSK", "channelsHint": "beIN Sports / Alkass"},
        {"frequency": 10873, "polarization": "V", "symbolRate": 27500, "system": "DVB-S", "modulation": "QPSK", "channelsHint": "Nilesat Documentary & Drama"},
        {"frequency": 10922, "polarization": "V", "symbolRate": 27500, "system": "DVB-S", "modulation": "QPSK", "channelsHint": "Nilesat Arabic Entertainment"},
        {"frequency": 10930, "polarization": "H", "symbolRate": 27500, "system": "DVB-S", "modulation": "QPSK", "channelsHint": "Nilesat Maghreb / News"},
        {"frequency": 11013, "polarization": "H", "symbolRate": 27500, "system": "DVB-S2", "modulation": "8PSK", "channelsHint": "beIN Sports 4K / HD"},
        {"frequency": 11054, "polarization": "H", "symbolRate": 27500, "system": "DVB-S2", "modulation": "8PSK", "channelsHint": "beIN Sports HD Mux"},
        {"frequency": 11258, "polarization": "H", "symbolRate": 27500, "system": "DVB-S2", "modulation": "8PSK", "channelsHint": "Nilesat Modern HD"},
        {"frequency": 11277, "polarization": "V", "symbolRate": 27500, "system": "DVB-S", "modulation": "QPSK", "channelsHint": "Nilesat Entertainment"},
        {"frequency": 11315, "polarization": "V", "symbolRate": 27500, "system": "DVB-S", "modulation": "QPSK", "channelsHint": "Nilesat Cinema / Drama"},
        {"frequency": 11373, "polarization": "H", "symbolRate": 27500, "system": "DVB-S2", "modulation": "8PSK", "channelsHint": "Nilesat HD Bouquet"},
        {"frequency": 11411, "polarization": "H", "symbolRate": 27500, "system": "DVB-S", "modulation": "QPSK", "channelsHint": "Nilesat Arabic Mux"},
        {"frequency": 11470, "polarization": "V", "symbolRate": 27500, "system": "DVB-S", "modulation": "QPSK", "channelsHint": "MBC Egypt / Drama"},
        {"frequency": 11526, "polarization": "H", "symbolRate": 27500, "system": "DVB-S", "modulation": "QPSK", "channelsHint": "Nilesat General FTA"},
        {"frequency": 11559, "polarization": "V", "symbolRate": 27500, "system": "DVB-S", "modulation": "QPSK", "channelsHint": "Modern Arabic FTA"},
        {"frequency": 11603, "polarization": "H", "symbolRate": 27500, "system": "DVB-S2", "modulation": "8PSK", "channelsHint": "High-bitrate HD Mux"},
        {"frequency": 11747, "polarization": "V", "symbolRate": 27500, "system": "DVB-S", "modulation": "QPSK", "channelsHint": "Nilesat Regional HD"},
        {"frequency": 11843, "polarization": "H", "symbolRate": 27500, "system": "DVB-S2", "modulation": "8PSK", "channelsHint": "beIN Sports / Modern HD"},
        {"frequency": 11938, "polarization": "V", "symbolRate": 27500, "system": "DVB-S", "modulation": "QPSK", "channelsHint": "MBC Main Bouquet"},
        {"frequency": 12034, "polarization": "H", "symbolRate": 27500, "system": "DVB-S", "modulation": "QPSK", "channelsHint": "Arabic Movies & Drama"},
        {"frequency": 12226, "polarization": "H", "symbolRate": 27500, "system": "DVB-S2", "modulation": "8PSK", "channelsHint": "MBC HD / News Mux"},
        {"frequency": 12322, "polarization": "V", "symbolRate": 30000, "system": "DVB-S2", "modulation": "8PSK", "channelsHint": "AD Sports / NatGeo HD"},
        {"frequency": 12467, "polarization": "H", "symbolRate": 27500, "system": "DVB-S2", "modulation": "8PSK", "channelsHint": "AD Sports HD / Drama"},
    ],
    70: [
        {"frequency": 10721, "polarization": "H", "symbolRate": 22000, "system": "DVB-S", "modulation": "QPSK", "channelsHint": "Eutelsat 7E FTA"},
        {"frequency": 11262, "polarization": "H", "symbolRate": 27500, "system": "DVB-S", "modulation": "QPSK", "channelsHint": "Eutelsat 7E Feeds / Cinema"},
        {"frequency": 11387, "polarization": "H", "symbolRate": 27500, "system": "DVB-S2", "modulation": "8PSK", "channelsHint": "Eutelsat 7E HD Mux"},
    ],
    130: [
        {"frequency": 10719, "polarization": "V", "symbolRate": 27500, "system": "DVB-S2", "modulation": "8PSK", "channelsHint": "Canal+ / Eleven Sports HD"},
        {"frequency": 10775, "polarization": "H", "symbolRate": 29900, "system": "DVB-S2", "modulation": "8PSK", "channelsHint": "RAI HD Mux"},
        {"frequency": 10892, "polarization": "H", "symbolRate": 27500, "system": "DVB-S2", "modulation": "8PSK", "channelsHint": "Canal+ Polska HD"},
        {"frequency": 10930, "polarization": "H", "symbolRate": 30000, "system": "DVB-S2", "modulation": "8PSK", "channelsHint": "EuroSport / Polsat HD"},
        {"frequency": 11034, "polarization": "V", "symbolRate": 27500, "system": "DVB-S", "modulation": "QPSK", "channelsHint": "France 24 / News"},
        {"frequency": 11296, "polarization": "H", "symbolRate": 27500, "system": "DVB-S", "modulation": "QPSK", "channelsHint": "Al Jazeera / Arabic FTA"},
        {"frequency": 11373, "polarization": "H", "symbolRate": 27500, "system": "DVB-S2", "modulation": "8PSK", "channelsHint": "RAI 4K / HD"},
        {"frequency": 11432, "polarization": "V", "symbolRate": 29900, "system": "DVB-S2", "modulation": "8PSK", "channelsHint": "Mediaset HD"},
        {"frequency": 11566, "polarization": "H", "symbolRate": 29900, "system": "DVB-S2", "modulation": "8PSK", "channelsHint": "Modern Sports & Cinema"},
        {"frequency": 11662, "polarization": "V", "symbolRate": 27500, "system": "DVB-S2", "modulation": "8PSK", "channelsHint": "Hotbird UHD / HD"},
        {"frequency": 11766, "polarization": "V", "symbolRate": 29900, "system": "DVB-S2", "modulation": "8PSK", "channelsHint": "RAI Sport / Cinema HD"},
        {"frequency": 12284, "polarization": "H", "symbolRate": 27500, "system": "DVB-S2", "modulation": "8PSK", "channelsHint": "Polsat Sport / Discovery"},
        {"frequency": 12520, "polarization": "V", "symbolRate": 27500, "system": "DVB-S2", "modulation": "8PSK", "channelsHint": "International News HD"},
        {"frequency": 12692, "polarization": "H", "symbolRate": 27500, "system": "DVB-S2", "modulation": "8PSK", "channelsHint": "Bis TV / French HD"},
    ],
    160: [
        {"frequency": 11283, "polarization": "V", "symbolRate": 30000, "system": "DVB-S2", "modulation": "8PSK", "channelsHint": "Arena Sport / Total TV"},
        {"frequency": 11471, "polarization": "H", "symbolRate": 30000, "system": "DVB-S2", "modulation": "8PSK", "channelsHint": "Eutelsat 16E Sports HD"},
        {"frequency": 11554, "polarization": "V", "symbolRate": 30000, "system": "DVB-S2", "modulation": "8PSK", "channelsHint": "Arena Sport 1-10"},
        {"frequency": 11595, "polarization": "H", "symbolRate": 30000, "system": "DVB-S2", "modulation": "8PSK", "channelsHint": "Pink / Balkan HD"},
    ],
    192: [
        {"frequency": 10729, "polarization": "V", "symbolRate": 22000, "system": "DVB-S2", "modulation": "8PSK", "channelsHint": "Movistar Liga / Cine HD"},
        {"frequency": 10818, "polarization": "V", "symbolRate": 22000, "system": "DVB-S2", "modulation": "8PSK", "channelsHint": "Movistar Sports HD"},
        {"frequency": 11362, "polarization": "H", "symbolRate": 22000, "system": "DVB-S2", "modulation": "8PSK", "channelsHint": "ZDF HD Mux"},
        {"frequency": 11494, "polarization": "H", "symbolRate": 22000, "system": "DVB-S2", "modulation": "8PSK", "channelsHint": "Das Erste / ARD HD"},
        {"frequency": 11856, "polarization": "V", "symbolRate": 29700, "system": "DVB-S2", "modulation": "8PSK", "channelsHint": "Canal+ France HD"},
        {"frequency": 12012, "polarization": "V", "symbolRate": 29700, "system": "DVB-S2", "modulation": "8PSK", "channelsHint": "Canal+ Sport / Cinema"},
        {"frequency": 12168, "polarization": "V", "symbolRate": 29700, "system": "DVB-S2", "modulation": "8PSK", "channelsHint": "TF1 / M6 / France HD"},
        {"frequency": 12460, "polarization": "H", "symbolRate": 27500, "system": "DVB-S", "modulation": "QPSK", "channelsHint": "Astra Entertainment"},
    ],
    260: [
        {"frequency": 11270, "polarization": "H", "symbolRate": 27500, "system": "DVB-S2", "modulation": "8PSK", "channelsHint": "MBC Pro HD"},
        {"frequency": 11919, "polarization": "H", "symbolRate": 27500, "system": "DVB-S", "modulation": "QPSK", "channelsHint": "Al Kass / Sports"},
        {"frequency": 12284, "polarization": "V", "symbolRate": 27500, "system": "DVB-S2", "modulation": "8PSK", "channelsHint": "MBC HD Full Package"},
        {"frequency": 12380, "polarization": "H", "symbolRate": 27500, "system": "DVB-S2", "modulation": "8PSK", "channelsHint": "SSC Sports HD"},
        {"frequency": 12418, "polarization": "H", "symbolRate": 27500, "system": "DVB-S2", "modulation": "8PSK", "channelsHint": "SSC Sports HD / 4K"},
    ],
    282: [
        {"frequency": 10773, "polarization": "H", "symbolRate": 22000, "system": "DVB-S", "modulation": "QPSK", "channelsHint": "BBC One / Two FTA"},
        {"frequency": 10964, "polarization": "H", "symbolRate": 22000, "system": "DVB-S", "modulation": "QPSK", "channelsHint": "UK FTA Mux"},
        {"frequency": 11307, "polarization": "H", "symbolRate": 27500, "system": "DVB-S", "modulation": "QPSK", "channelsHint": "5 Movies / UK Entertainment"},
    ],
    420: [
        {"frequency": 11794, "polarization": "V", "symbolRate": 30000, "system": "DVB-S2", "modulation": "8PSK", "channelsHint": "TRT 4K / HD"},
        {"frequency": 11958, "polarization": "V", "symbolRate": 27500, "system": "DVB-S", "modulation": "QPSK", "channelsHint": "TRT Spor / News"},
        {"frequency": 12054, "polarization": "H", "symbolRate": 27500, "system": "DVB-S", "modulation": "QPSK", "channelsHint": "Turksat News & Cinema"},
    ],
    -8: [
        {"frequency": 11785, "polarization": "H", "symbolRate": 28000, "system": "DVB-S", "modulation": "QPSK", "channelsHint": "Thor 0.8W Digi / Sports"},
        {"frequency": 11900, "polarization": "H", "symbolRate": 28000, "system": "DVB-S", "modulation": "QPSK", "channelsHint": "Thor Entertainment"},
    ],
    -300: [
        {"frequency": 11851, "polarization": "V", "symbolRate": 27500, "system": "DVB-S", "modulation": "QPSK", "channelsHint": "Hispasat 30W News / FTA"},
        {"frequency": 12130, "polarization": "H", "symbolRate": 27500, "system": "DVB-S2", "modulation": "8PSK", "channelsHint": "NOS / Sports HD"},
    ],
    48: [
        {"frequency": 11747, "polarization": "V", "symbolRate": 30000, "system": "DVB-S2", "modulation": "8PSK", "channelsHint": "Astra 4A 4.8E HD Mux"},
        {"frequency": 11766, "polarization": "H", "symbolRate": 30000, "system": "DVB-S2", "modulation": "8PSK", "channelsHint": "1+1 / Ukraine HD"},
        {"frequency": 11881, "polarization": "H", "symbolRate": 30000, "system": "DVB-S2", "modulation": "8PSK", "channelsHint": "Astra 4.8E Sports & Film"},
        {"frequency": 11938, "polarization": "V", "symbolRate": 27500, "system": "DVB-S2", "modulation": "8PSK", "channelsHint": "Viasat Nordic HD"},
        {"frequency": 12073, "polarization": "H", "symbolRate": 30000, "system": "DVB-S2", "modulation": "8PSK", "channelsHint": "Astra 4A Entertainment"},
        {"frequency": 12130, "polarization": "V", "symbolRate": 27500, "system": "DVB-S", "modulation": "QPSK", "channelsHint": "Astra 4.8E FTA"},
        {"frequency": 12284, "polarization": "V", "symbolRate": 27500, "system": "DVB-S", "modulation": "QPSK", "channelsHint": "Astra 4A News & General"},
        {"frequency": 12380, "polarization": "H", "symbolRate": 27500, "system": "DVB-S", "modulation": "QPSK", "channelsHint": "Astra 4.8E Feeds / Sports"},
    ],
    800: [
        {"frequency": 10981, "polarization": "V", "symbolRate": 44950, "system": "DVB-S2", "modulation": "QPSK", "channelsHint": "Express-80 Telekarta"},
        {"frequency": 10993, "polarization": "H", "symbolRate": 4775, "system": "DVB-S2", "modulation": "8PSK", "channelsHint": "Express-80 Regional"},
        {"frequency": 11044, "polarization": "V", "symbolRate": 45000, "system": "DVB-S2", "modulation": "QPSK", "channelsHint": "Express-80 HD Mux"},
        {"frequency": 11106, "polarization": "H", "symbolRate": 45000, "system": "DVB-S2", "modulation": "QPSK", "channelsHint": "Express-80 80E HD"},
        {"frequency": 11106, "polarization": "V", "symbolRate": 45000, "system": "DVB-S2", "modulation": "QPSK", "channelsHint": "Express-80 V Mux"},
        {"frequency": 11169, "polarization": "V", "symbolRate": 35010, "system": "DVB-S2", "modulation": "8PSK", "channelsHint": "Express-80 Wideband"},
        {"frequency": 11481, "polarization": "H", "symbolRate": 45000, "system": "DVB-S2", "modulation": "QPSK", "channelsHint": "Express-80 Sports & Movies"},
        {"frequency": 11481, "polarization": "V", "symbolRate": 45000, "system": "DVB-S2", "modulation": "QPSK", "channelsHint": "Express-80 V Package"},
        {"frequency": 11544, "polarization": "H", "symbolRate": 45000, "system": "DVB-S2", "modulation": "QPSK", "channelsHint": "Express-80 H Mux"},
        {"frequency": 11544, "polarization": "V", "symbolRate": 45000, "system": "DVB-S2", "modulation": "QPSK", "channelsHint": "Express-80 V Mux"},
        {"frequency": 11606, "polarization": "H", "symbolRate": 45000, "system": "DVB-S2", "modulation": "QPSK", "channelsHint": "Express-80 Cinema"},
        {"frequency": 11606, "polarization": "V", "symbolRate": 45000, "system": "DVB-S2", "modulation": "QPSK", "channelsHint": "Express-80 General"},
        {"frequency": 12535, "polarization": "H", "symbolRate": 30000, "system": "DVB-S2", "modulation": "8PSK", "channelsHint": "Express-80 High Band H"},
        {"frequency": 12591, "polarization": "H", "symbolRate": 30000, "system": "DVB-S2", "modulation": "8PSK", "channelsHint": "Express-80 Orion Mux"},
        {"frequency": 12660, "polarization": "V", "symbolRate": 19190, "system": "DVB-S2", "modulation": "8PSK", "channelsHint": "Express-80 High Band V"},
    ],
}

BUILTIN_SATELLITE_CATALOG_NAMES = {
    -300: "Hispasat 30W-5/30W-6 (30.0W)",
    -80: "Eutelsat 8 West B (8.0W)",
    -70: "Nilesat 201 / Eutelsat 7 West A (7.0W)",
    -50: "Eutelsat 5 West B (5.0W)",
    -40: "Amos 3/7 (4.0W)",
    -8: "Thor 5/6/7 & Intelsat 10-02 (0.8W)",
    31: "Eutelsat 3B (3.1E)",
    48: "Astra 4A / SES 5 (4.8E)",
    70: "Eutelsat 7B/7C (7.0E)",
    90: "Eutelsat 9B (9.0E)",
    100: "Eutelsat 10B (10.0E)",
    130: "Hotbird 13F/13G (13.0E)",
    160: "Eutelsat 16A (16.0E)",
    192: "Astra 1KR/1L/1M/1N (19.2E)",
    216: "Eutelsat 21B (21.6E)",
    235: "Astra 3B/3C (23.5E)",
    260: "Badr 4/5/6/7/8 (26.0E)",
    282: "Astra 2E/2F/2G (28.2E)",
    305: "Arabsat 5A (30.5E)",
    360: "Eutelsat 36B/36C (36.0E)",
    390: "Hellas Sat 3/4 (39.0E)",
    420: "Turksat 3A/4A/5B (42.0E)",
    450: "Intelsat 38 / Azerspace 2 (45.0E)",
    460: "Azerspace 1 (46.0E)",
    520: "TurkmenAlem / MonacoSat (52.0E)",
    525: "Al Yah 1 / Yahsat (52.5E)",
    530: "Express AM6 (53.0E)",
    750: "ABS-2/2A (75.0E)",
    800: "Express-80 (80.0E)",
}


def normalize_orb_pos(orb_pos):
    orb = int(orb_pos)
    if orb > 1800:
        return orb - 3600
    return orb


def format_kingofsat_pos(orb_pos):
    norm = normalize_orb_pos(orb_pos)
    deg = abs(norm) / 10.0
    deg_str = str(int(deg)) if int(deg * 10) % 10 == 0 else "{0:.1f}".format(deg)
    return "{0}{1}".format(deg_str, "W" if norm < 0 else "E")


def _pol_str_to_idx(pol_val):
    if isinstance(pol_val, int):
        return pol_val if 0 <= pol_val <= 3 else 0
    s = str(pol_val or "H").strip().upper()
    if s.startswith("V"):
        return 1
    if s.startswith("L"):
        return 2
    if s.startswith("R"):
        return 3
    return 0


def _pol_idx_to_str(pol_idx):
    return ("H", "V", "L", "R")[pol_idx] if 0 <= int(pol_idx) <= 3 else "H"


def _mod_str_to_idx(mod_val, sys_idx=0):
    if isinstance(mod_val, int):
        return mod_val
    s = str(mod_val or "").strip().upper()
    if "8PSK" in s:
        return 2
    if "16APSK" in s:
        return 4
    if "32APSK" in s:
        return 5
    if "QPSK" in s:
        return 1
    return 2 if int(sys_idx) == 1 else 1


def _mod_idx_to_str(mod_idx):
    mapping = {1: "QPSK", 2: "8PSK", 4: "16APSK", 5: "32APSK"}
    return mapping.get(int(mod_idx), "QPSK")


def _fec_label_to_idx(fec_label):
    mapping = {
        "1/2": 1,
        "2/3": 2,
        "3/4": 3,
        "5/6": 4,
        "7/8": 5,
        "8/9": 6,
        "3/5": 7,
        "4/5": 8,
        "9/10": 9,
        "6/7": 10,
    }
    return mapping.get(str(fec_label or "").strip(), 0)


def decode_kos_ini_fec(code):
    val = str(code or "").strip()
    mapping = {
        "12": "1/2",
        "23": "2/3",
        "34": "3/4",
        "35": "3/5",
        "45": "4/5",
        "56": "5/6",
        "67": "6/7",
        "78": "7/8",
        "89": "8/9",
        "910": "9/10",
    }
    return mapping.get(val, "Auto")


def parse_kingofsat_ini(ini_text, pos_label=""):
    """Parses KingOfSat official INI export (dl.php?pos=...&fkhz=0) containing every active DVB-S/S2 transponder."""
    tps = []
    seen = set()
    for raw_line in (ini_text or "").splitlines():
        line = raw_line.strip()
        if not line or line.startswith(";") or line.startswith("[") or "=" not in line:
            continue
        rhs = line.split("=", 1)[1].strip()
        parts = [p.strip() for p in rhs.split(",")]
        if len(parts) < 4:
            continue
        try:
            freq_raw = int(float(parts[0]))
            freq = (freq_raw // 1000) if freq_raw > 100000 else freq_raw
            pol = parts[1].upper()
            sr_raw = int(float(parts[2]))
            sr = (sr_raw // 1000) if sr_raw > 100000 else sr_raw
        except Exception:
            continue
        if pol not in ("H", "V", "L", "R") or freq < 3000 or freq > 13000 or sr < 200 or sr > 65000:
            continue
        fec_label = decode_kos_ini_fec(parts[3])
        rest = ",".join(parts[4:]).upper()
        is_s2 = ("S2" in rest or "8PSK" in rest or "16APSK" in rest or "32APSK" in rest)
        sys_label = "DVB-S2" if is_s2 else "DVB-S"
        if "32APSK" in rest:
            mod_label = "32APSK"
        elif "16APSK" in rest:
            mod_label = "16APSK"
        elif "8PSK" in rest:
            mod_label = "8PSK"
        else:
            mod_label = "QPSK"
        key = (freq, pol, sr, sys_label)
        if key in seen:
            continue
        seen.add(key)
        tps.append({
            "frequency": freq,
            "polarization": pol,
            "symbolRate": sr,
            "fec": fec_label,
            "system": sys_label,
            "modulation": mod_label,
            "channelsHint": "KingOfSat INI {0}".format(pos_label).strip(),
        })
    return tps


def parse_all_global_satellites_xml(xml_text):
    """Parses ALL <sat> blocks and their transponders from an OE-Alliance / OpenPLi satellites.xml payload."""
    satellites = []
    sat_re = re.compile(r'<sat\b([^>]*)>(.*?)</sat>', re.IGNORECASE | re.DOTALL)
    tp_re = re.compile(r'<transponder\b([^>]+?)/>', re.IGNORECASE)
    for sat_m in sat_re.finditer(xml_text or ""):
        sat_attrs = sat_m.group(1)
        pos_m = re.search(r'position="(-?\d+)"', sat_attrs, re.IGNORECASE)
        name_m = re.search(r'name="([^"]+)"', sat_attrs, re.IGNORECASE)
        if not pos_m:
            continue
        sat_pos = normalize_orb_pos(int(pos_m.group(1)))
        sat_name = name_m.group(1) if name_m else BUILTIN_SATELLITE_CATALOG_NAMES.get(sat_pos, "Satellite")
        tps = []
        seen = set()
        for tp_m in tp_re.finditer(sat_m.group(2)):
            attrs = tp_m.group(1)
            f_m = re.search(r'frequency="(\d+)"', attrs, re.IGNORECASE)
            sr_m = re.search(r'symbol_rate="(\d+)"', attrs, re.IGNORECASE)
            pol_m = re.search(r'polarization="(\d+)"', attrs, re.IGNORECASE)
            fec_m = re.search(r'fec_inner="(\d+)"', attrs, re.IGNORECASE)
            sys_m = re.search(r'system="(\d+)"', attrs, re.IGNORECASE)
            mod_m = re.search(r'modulation="(\d+)"', attrs, re.IGNORECASE)
            if not f_m or not sr_m:
                continue
            freq_mhz = int(f_m.group(1)) // 1000
            sr_k = int(sr_m.group(1)) // 1000
            pol_idx = int(pol_m.group(1)) if pol_m else 0
            sys_idx = int(sys_m.group(1)) if sys_m else 0
            mod_idx = int(mod_m.group(1)) if mod_m else (2 if sys_idx == 1 else 1)
            fec_idx = int(fec_m.group(1)) if fec_m else 0
            if freq_mhz < 3000 or freq_mhz > 13000 or sr_k < 200 or sr_k > 65000:
                continue
            key = (freq_mhz, pol_idx, sr_k, sys_idx)
            if key in seen:
                continue
            seen.add(key)
            tps.append({
                "frequency": freq_mhz,
                "symbol_rate": sr_k,
                "polarization": pol_idx,
                "fec_inner": fec_idx,
                "system": sys_idx,
                "modulation": mod_idx,
            })
        satellites.append({
            "name": sat_name,
            "position": sat_pos,
            "flags": 1,
            "transponders": tps,
        })
    return satellites


def parse_global_satellites_xml_text(xml_text, orb_pos):
    """Extracts active transponders for orb_pos (including ±0.1 deg co-located slots) from OE-Alliance / OpenPLi satellites.xml."""
    target_norm = normalize_orb_pos(orb_pos)
    tps = []
    seen = set()
    sat_re = re.compile(r'<sat\b[^>]*position="(-?\d+)"[^>]*>(.*?)</sat>', re.IGNORECASE | re.DOTALL)
    tp_re = re.compile(r'<transponder\b([^>]+?)/>', re.IGNORECASE)
    for sat_m in sat_re.finditer(xml_text or ""):
        sat_pos = int(sat_m.group(1))
        if abs(normalize_orb_pos(sat_pos) - target_norm) > 1:
            continue
        body = sat_m.group(2)
        for tp_m in tp_re.finditer(body):
            attrs = tp_m.group(1)
            f_m = re.search(r'frequency="(\d+)"', attrs, re.IGNORECASE)
            sr_m = re.search(r'symbol_rate="(\d+)"', attrs, re.IGNORECASE)
            pol_m = re.search(r'polarization="(\d+)"', attrs, re.IGNORECASE)
            sys_m = re.search(r'system="(\d+)"', attrs, re.IGNORECASE)
            mod_m = re.search(r'modulation="(\d+)"', attrs, re.IGNORECASE)
            if not f_m or not sr_m:
                continue
            freq_mhz = int(f_m.group(1)) // 1000
            sr_k = int(sr_m.group(1)) // 1000
            pol_idx = int(pol_m.group(1)) if pol_m else 0
            pol_str = _pol_idx_to_str(pol_idx)
            sys_idx = int(sys_m.group(1)) if sys_m else 0
            mod_idx = int(mod_m.group(1)) if mod_m else (2 if sys_idx == 1 else 1)
            if freq_mhz < 3000 or freq_mhz > 13000 or sr_k < 200 or sr_k > 65000:
                continue
            key = (freq_mhz, pol_str, sr_k, sys_idx)
            if key in seen:
                continue
            seen.add(key)
            tps.append({
                "frequency": freq_mhz,
                "polarization": pol_str,
                "symbolRate": sr_k,
                "system": "DVB-S2" if sys_idx == 1 else "DVB-S",
                "modulation": _mod_idx_to_str(mod_idx),
                "channelsHint": "Global satellites.xml",
            })
    return tps


def parse_kingofsat_html(html_text, pos_label=""):
    """Parses live KingOfSat HTML rows for transponder frequency, polarity, real DVB-S/S2 system, modulation, and SR."""
    tps = []
    seen = set()
    row_re = re.compile(
        r'(\d{4,5})(?:\.\d+)?\s*</t[dh]>\s*<t[dh][^>]*>\s*([HVLR])\s*<([\s\S]{0,600}?)(\d{3,5})\s+\d+/\d+',
        re.IGNORECASE,
    )
    for m in row_re.finditer(html_text or ""):
        freq = int(m.group(1))
        pol = m.group(2).upper()
        mid_ctx = (m.group(3) or "").upper()
        sr = int(m.group(4))
        if freq < 3000 or freq > 13000 or sr < 200 or sr > 65000:
            continue
        is_s2 = ("DVB-S2" in mid_ctx or "8PSK" in mid_ctx or "16APSK" in mid_ctx or "32APSK" in mid_ctx)
        sys_label = "DVB-S2" if is_s2 else "DVB-S"
        if "32APSK" in mid_ctx:
            mod_label = "32APSK"
        elif "16APSK" in mid_ctx:
            mod_label = "16APSK"
        elif "8PSK" in mid_ctx:
            mod_label = "8PSK"
        else:
            mod_label = "QPSK"
        key = (freq, pol, sr, sys_label)
        if key in seen:
            continue
        seen.add(key)
        tps.append({
            "frequency": freq,
            "polarization": pol,
            "symbolRate": sr,
            "system": sys_label,
            "modulation": mod_label,
            "channelsHint": "KingOfSat {0}".format(pos_label).strip(),
        })
    return tps


class TransponderAIUpdater(object):
    def __init__(self, xml_path=None, feed_url="", cache_xml_path=None, sync_state_path=None):
        self.sm = SatelliteManager(xml_path=xml_path)
        self.feed_url = (feed_url or "").strip()
        self.cache_xml_path = cache_xml_path or DEFAULT_GLOBAL_XML_CACHE
        self.sync_state_path = sync_state_path or DEFAULT_SYNC_STATE_FILE

    def _load_sync_state(self):
        if not os.path.exists(self.sync_state_path):
            return {}
        try:
            with open(self.sync_state_path, "rb") as f:
                raw = f.read().decode("utf-8", "replace")
            data = json.loads(raw)
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def _save_sync_state(self, state):
        try:
            parent = os.path.dirname(self.sync_state_path)
            if parent and not os.path.exists(parent):
                os.makedirs(parent)
            payload = json.dumps(state)
            if not isinstance(payload, bytes):
                payload = payload.encode("utf-8", "replace")
            with open(self.sync_state_path, "wb") as f:
                f.write(payload)
        except Exception:
            pass

    def is_sync_due(self, orb_pos, interval_hours=24):
        interval_h = int(interval_hours or 0)
        if interval_h <= 0:
            return False
        state = self._load_sync_state()
        last_ts = float(state.get(str(normalize_orb_pos(orb_pos)), 0) or 0)
        return (time.time() - last_ts) >= (interval_h * 3600)

    def mark_synced(self, orb_pos):
        state = self._load_sync_state()
        state[str(normalize_orb_pos(orb_pos))] = int(time.time())
        self._save_sync_state(state)

    def _find_satellite_entry(self, satellites, orb_pos):
        target_norm = normalize_orb_pos(orb_pos)
        for sat in satellites:
            sat_orb = int(sat.get("position", 0))
            if sat_orb == int(orb_pos) or normalize_orb_pos(sat_orb) == target_norm:
                return sat
        return None

    def _get_global_xml_text(self, force=False):
        xml_text = ""
        source_name = "global-xml-cache"
        if not force and os.path.exists(self.cache_xml_path):
            try:
                age = time.time() - os.path.getmtime(self.cache_xml_path)
                if age < 6 * 3600:
                    with open(self.cache_xml_path, "rb") as f:
                        xml_text = f.read().decode("utf-8", "replace")
            except Exception:
                xml_text = ""

        if not xml_text:
            for src_label, url in GLOBAL_SATELLITES_XML_MIRRORS:
                try:
                    raw = http_get_text(url, timeout=15, user_agent="SatMasterPro-GlobalSync/3.5.1")
                    if "<sat " in raw and "<transponder " in raw:
                        xml_text = raw
                        source_name = src_label
                        try:
                            with open(self.cache_xml_path, "wb") as cf:
                                cf.write(raw.encode("utf-8", "replace"))
                        except Exception:
                            pass
                        break
                except Exception:
                    pass
        return xml_text, source_name

    def fetch_global_xml_transponders(self, orb_pos, force=False):
        """Downloads and caches OE-Alliance / OpenPLi global satellites.xml (updated daily from KingOfSat/LyngSat)."""
        xml_text, source_name = self._get_global_xml_text(force=force)
        if not xml_text:
            return [], ""
        return parse_global_satellites_xml_text(xml_text, orb_pos), source_name

    def sync_all_global_satellites(self, allow_web=True, force=False, target_orbs=None):
        """
        Downloads all global satellites & transponders (OE-Alliance/OpenPLi XML + KingOfSat live INI for tuner orbs)
        and installs them directly into /etc/tuxbox/satellites.xml (+ /etc/enigma2/satellites.xml if present),
        reloading NimManager and eDVBDB immediately on the receiver.
        """
        catalog_sats = []
        source_names = []
        for orb_pos, sat_name in BUILTIN_SATELLITE_CATALOG_NAMES.items():
            tps = []
            for tp in MODERN_TRANSPONDER_CATALOG.get(orb_pos, []):
                sys_idx = 1 if "S2" in str(tp.get("system", "DVB-S")).upper() else 0
                mod_idx = _mod_str_to_idx(tp.get("modulation"), sys_idx)
                pol_idx = _pol_str_to_idx(tp.get("polarization", "H"))
                tps.append({
                    "frequency": int(tp["frequency"]),
                    "symbol_rate": int(tp["symbolRate"]),
                    "polarization": pol_idx,
                    "fec_inner": _fec_label_to_idx(tp.get("fec")),
                    "system": sys_idx,
                    "modulation": mod_idx,
                })
            catalog_sats.append({
                "name": sat_name,
                "position": int(orb_pos),
                "flags": 1,
                "transponders": tps,
            })

        if allow_web:
            xml_text, web_src = self._get_global_xml_text(force=force)
            if xml_text:
                parsed_web = parse_all_global_satellites_xml(xml_text)
                if parsed_web:
                    catalog_sats.extend(parsed_web)
                    source_names.append(web_src)

            # Pull live KingOfSat INI feeds for all active/tuner orbital positions (captures same-day transponders)
            orbs_to_pull = []
            seen_orbs = set()
            for o in (target_orbs or []):
                n = normalize_orb_pos(o)
                if n not in seen_orbs:
                    seen_orbs.add(n)
                    orbs_to_pull.append(n)
            for orb_val in orbs_to_pull[:20]:
                kos_tps, kos_src = self.fetch_kingofsat_transponders(orb_val)
                if kos_tps:
                    if kos_src not in source_names:
                        source_names.append(kos_src)
                    formatted_tps = []
                    for tp in kos_tps:
                        sys_idx = 1 if "S2" in str(tp.get("system", "DVB-S")).upper() else 0
                        formatted_tps.append({
                            "frequency": int(tp["frequency"]),
                            "symbol_rate": int(tp["symbolRate"]),
                            "polarization": _pol_str_to_idx(tp.get("polarization", "H")),
                            "fec_inner": _fec_label_to_idx(tp.get("fec")),
                            "system": sys_idx,
                            "modulation": _mod_str_to_idx(tp.get("modulation"), sys_idx),
                        })
                    catalog_sats.append({
                        "name": BUILTIN_SATELLITE_CATALOG_NAMES.get(orb_val, "Satellite {0}".format(format_kingofsat_pos(orb_val))),
                        "position": int(orb_val),
                        "flags": 1,
                        "transponders": formatted_tps,
                    })

        merged_res = self.sm.merge_satellites(catalog_sats, save=True)
        self.sm.reload_receiver_satellites()
        return {
            "total_satellites": len(merged_res["satellites"]),
            "added_sats": merged_res["added_sats"],
            "added_tps": merged_res["added_tps"],
            "source": "+".join(source_names) if source_names else "builtin-global-catalog",
        }

    def get_satellite_transponders(self, orb_pos):
        """Returns all known transponders for orb_pos from satellites.xml + catalog."""
        satellites = self.sm.load_satellites()
        sat_entry = self._find_satellite_entry(satellites, orb_pos)
        out = []
        seen = set()
        if sat_entry:
            for tp in sat_entry.get("transponders", []):
                key = (
                    int(tp["frequency"]),
                    int(tp.get("polarization", 0)),
                    int(tp.get("symbol_rate", 27500)),
                    int(tp.get("system", 0)),
                )
                if key not in seen:
                    seen.add(key)
                    out.append({
                        "frequency": int(tp["frequency"]),
                        "symbol_rate": int(tp.get("symbol_rate", 27500)),
                        "polarization": int(tp.get("polarization", 0)),
                        "system": int(tp.get("system", 0)),
                        "modulation": int(tp.get("modulation", 1)),
                    })
        norm = normalize_orb_pos(orb_pos)
        for tp in MODERN_TRANSPONDER_CATALOG.get(norm, []):
            pol_idx = _pol_str_to_idx(tp.get("polarization", "H"))
            sys_idx = 1 if "S2" in str(tp.get("system", "DVB-S")).upper() else 0
            mod_idx = _mod_str_to_idx(tp.get("modulation"), sys_idx)
            sr_val = int(tp["symbolRate"])
            key = (int(tp["frequency"]), pol_idx, sr_val, sys_idx)
            if key not in seen:
                seen.add(key)
                out.append({
                    "frequency": int(tp["frequency"]),
                    "symbol_rate": sr_val,
                    "polarization": pol_idx,
                    "system": sys_idx,
                    "modulation": mod_idx,
                })
        return out

    def fetch_kingofsat_transponders(self, orb_pos):
        """Fetches ALL live transponders directly from KingOfSat INI feed (dl.php) first, then HTML fallback."""
        pos_label = format_kingofsat_pos(orb_pos)
        ini_url = "https://en.kingofsat.net/dl.php?pos={0}&fkhz=0".format(pos_label)
        try:
            raw_ini = http_get_text(ini_url, timeout=10, user_agent="SatMasterPro/3.5.1")
            parsed_ini = parse_kingofsat_ini(raw_ini, pos_label)
            if parsed_ini:
                return parsed_ini, "kingofsat-ini"
        except Exception:
            pass

        html_url = "https://en.kingofsat.net/pos-{0}".format(pos_label)
        try:
            raw_html = http_get_text(html_url, timeout=10, user_agent="Mozilla/5.0 (compatible; SatMasterPro/3.5.1)")
            parsed_html = parse_kingofsat_html(raw_html, pos_label)
            if parsed_html:
                return parsed_html, "kingofsat-live"
        except Exception:
            pass
        return [], ""

    def fetch_ai_candidates(self, orb_pos, sat_name="Satellite", known_freqs=None, force=False, allow_web=True):
        """
        Fetches active transponders from:
        1) Global satellites.xml mirrors (OE-Alliance / OpenPLi) + KingOfSat INI live feed
        2) Gemini AI HTTP Feed (if configured)
        3) Offline MODERN_TRANSPONDER_CATALOG fallback
        """
        known_freqs = known_freqs or []
        merged = []
        seen = set()
        sources_used = []

        def _append_items(items):
            for c in items:
                freq = int(c.get("frequency", 0))
                pol = _pol_idx_to_str(_pol_str_to_idx(c.get("polarization", "H")))
                sr = int(c.get("symbolRate") or c.get("symbol_rate") or 27500)
                sys_tag = "S2" if "S2" in str(c.get("system", "DVB-S2")).upper() else "S"
                key = (freq, pol, sr, sys_tag)
                if freq and key not in seen:
                    seen.add(key)
                    merged.append(c)

        if allow_web:
            global_tps, g_src = self.fetch_global_xml_transponders(orb_pos, force=force)
            if global_tps:
                _append_items(global_tps)
                sources_used.append(g_src)

            kos_tps, k_src = self.fetch_kingofsat_transponders(orb_pos)
            if kos_tps:
                _append_items(kos_tps)
                sources_used.append(k_src)

        if self.feed_url:
            try:
                sep = "&" if "?" in self.feed_url else "?"
                known_csv = ",".join([str(int(f)) for f in known_freqs[:40]])
                url = "{0}{1}sat={2}&name={3}&known={4}&force={5}".format(
                    self.feed_url,
                    sep,
                    int(orb_pos),
                    url_quote(str(sat_name)),
                    url_quote(known_csv),
                    "1" if force else "0",
                )
                data = http_get_json(url, timeout=12)
                tps = data.get("transponders") or []
                if tps:
                    _append_items(tps)
                    sources_used.append("gemini-ai-feed")
            except Exception:
                pass

        norm = normalize_orb_pos(orb_pos)
        cat_tps = list(MODERN_TRANSPONDER_CATALOG.get(norm, []))
        if cat_tps:
            _append_items(cat_tps)
            if not sources_used:
                sources_used.append("builtin-modern-catalog")

        return merged, ("+".join(sources_used) if sources_used else "builtin-modern-catalog")

    def check_and_update_satellite(self, orb_pos, sat_name="Satellite", force=False, auto_save=True, allow_web=True):
        """
        Downloads/merges global + AI transponders missing from satellites.xml, saves them directly
        to the receiver (and reloads NimManager/eDVBDB), and returns dict with added transponders ready for fast ServiceScan.
        """
        satellites = self.sm.load_satellites()
        sat_entry = self._find_satellite_entry(satellites, orb_pos)
        if sat_entry is None:
            sat_entry = {
                "name": str(sat_name),
                "position": int(orb_pos),
                "flags": 1,
                "transponders": [],
            }
            satellites.append(sat_entry)

        existing_tps = sat_entry.setdefault("transponders", [])
        known_freqs = [int(tp.get("frequency", 0)) for tp in existing_tps if tp.get("frequency")]
        candidates, source = self.fetch_ai_candidates(
            orb_pos=orb_pos,
            sat_name=sat_entry.get("name", sat_name),
            known_freqs=known_freqs,
            force=force,
            allow_web=allow_web,
        )

        added = []
        for cand in candidates:
            freq = int(cand.get("frequency", 0))
            if freq < 3000 or freq > 13000:
                continue
            pol_idx = _pol_str_to_idx(cand.get("polarization", "H"))
            pol_str = _pol_idx_to_str(pol_idx)
            sr = int(cand.get("symbolRate") or cand.get("symbol_rate") or 27500)
            if sr < 200 or sr > 65000:
                continue
            sys_str = str(cand.get("system", "DVB-S2")).upper()
            sys_idx = 1 if "S2" in sys_str else 0
            mod_idx = _mod_str_to_idx(cand.get("modulation"), sys_idx)
            fec_idx = _fec_label_to_idx(cand.get("fec"))

            already_exists = False
            for ex in existing_tps:
                ex_freq = int(ex.get("frequency", 0))
                ex_pol = int(ex.get("polarization", 0))
                ex_sr = int(ex.get("symbol_rate", 27500))
                ex_sys = int(ex.get("system", 0))
                if abs(ex_freq - freq) <= 1 and ex_pol == pol_idx and (abs(ex_sr - sr) <= 800 or ex_sys == sys_idx):
                    already_exists = True
                    break
            if already_exists:
                continue

            tp_dict = {
                "frequency": freq,
                "symbol_rate": sr,
                "polarization": pol_idx,
                "fec_inner": fec_idx,
                "system": sys_idx,
                "modulation": mod_idx,
            }
            existing_tps.append(tp_dict)
            added.append({
                "frequency": freq,
                "symbol_rate": sr,
                "polarization": pol_idx,
                "pol_label": pol_str,
                "system": sys_idx,
                "sys_label": "DVB-S2" if sys_idx == 1 else "DVB-S",
                "modulation": mod_idx,
                "mod_label": _mod_idx_to_str(mod_idx),
                "channelsHint": cand.get("channelsHint", ""),
            })

        if auto_save:
            self.mark_synced(orb_pos)
            if added:
                try:
                    self.sm.save_satellites(satellites)
                except Exception:
                    pass
                self.sm.reload_receiver_satellites()

        return {
            "satellite_name": sat_entry.get("name", sat_name),
            "orbital_pos": int(sat_entry.get("position", orb_pos)),
            "added": added,
            "all_candidates_count": len(candidates),
            "source": source,
        }

    def build_tlist_for_transponders(self, orb_pos, tp_items):
        """Converts discovered transponder dicts into eDVBFrontendParametersSatellite objects."""
        from .BlindScanEngine import BlindScanConfig, BlindScanEngine
        cfg = BlindScanConfig(orbital_pos=int(orb_pos), freq_start=3000, freq_end=13000)
        engine = BlindScanEngine(cfg)
        raw_tuples = []
        for tp in tp_items:
            raw_tuples.append((
                int(tp["frequency"]) * 1000,
                int(tp["symbol_rate"]) * 1000,
                int(tp["polarization"]),
                0,
                2,
                int(orb_pos),
                int(tp["system"]),
                int(tp["modulation"]),
                0,
                2,
            ))
        return engine.build_enigma2_tlist(nim_tps=raw_tuples, expand_blind=False, use_native_initial=False)
