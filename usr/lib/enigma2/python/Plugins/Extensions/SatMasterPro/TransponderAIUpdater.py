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
from .CompatLayer import http_get_json, Request, urlopen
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

# Verified modern DVB-S/S2 transponders catalog for major satellites (includes recent HD/UHD/HEVC muxes)
MODERN_TRANSPONDER_CATALOG = {
    -70: [
        {"frequency": 10727, "polarization": "H", "symbolRate": 27500, "system": "DVB-S", "modulation": "QPSK", "channelsHint": "Nilesat General / News"},
        {"frequency": 10815, "polarization": "H", "symbolRate": 27500, "system": "DVB-S", "modulation": "QPSK", "channelsHint": "Nilesat / Eutelsat 7W HD"},
        {"frequency": 10853, "polarization": "H", "symbolRate": 27500, "system": "DVB-S2", "modulation": "8PSK", "channelsHint": "beIN Sports / Alkass"},
        {"frequency": 10922, "polarization": "V", "symbolRate": 27500, "system": "DVB-S", "modulation": "QPSK", "channelsHint": "Nilesat Arabic Entertainment"},
        {"frequency": 11013, "polarization": "H", "symbolRate": 27500, "system": "DVB-S2", "modulation": "8PSK", "channelsHint": "beIN Sports 4K / HD"},
        {"frequency": 11054, "polarization": "H", "symbolRate": 27500, "system": "DVB-S2", "modulation": "8PSK", "channelsHint": "beIN Sports HD Mux"},
        {"frequency": 11258, "polarization": "H", "symbolRate": 27500, "system": "DVB-S2", "modulation": "8PSK", "channelsHint": "Nilesat Modern HD"},
        {"frequency": 11470, "polarization": "V", "symbolRate": 27500, "system": "DVB-S", "modulation": "QPSK", "channelsHint": "MBC Egypt / Drama"},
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
        {"frequency": 12073, "polarization": "H", "symbolRate": 30000, "system": "DVB-S2", "modulation": "8PSK", "channelsHint": "Astra 4A Entertainment"},
        {"frequency": 12130, "polarization": "V", "symbolRate": 27500, "system": "DVB-S", "modulation": "QPSK", "channelsHint": "Astra 4.8E FTA"},
        {"frequency": 12284, "polarization": "V", "symbolRate": 27500, "system": "DVB-S", "modulation": "QPSK", "channelsHint": "Astra 4A News & General"},
    ],
    800: [
        {"frequency": 10981, "polarization": "V", "symbolRate": 45000, "system": "DVB-S2", "modulation": "QPSK", "channelsHint": "Express-80 Telekarta"},
        {"frequency": 11106, "polarization": "H", "symbolRate": 45000, "system": "DVB-S2", "modulation": "QPSK", "channelsHint": "Express-80 80E HD"},
        {"frequency": 11481, "polarization": "H", "symbolRate": 45000, "system": "DVB-S2", "modulation": "QPSK", "channelsHint": "Express-80 Sports & Movies"},
        {"frequency": 11544, "polarization": "V", "symbolRate": 45000, "system": "DVB-S2", "modulation": "QPSK", "channelsHint": "Express-80 Mux"},
        {"frequency": 11606, "polarization": "V", "symbolRate": 45000, "system": "DVB-S2", "modulation": "QPSK", "channelsHint": "Express-80 General"},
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
            if freq_mhz < 3400 or freq_mhz > 12750 or sr_k < 1000 or sr_k > 45000:
                continue
            key = (freq_mhz, pol_idx, sys_idx)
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
    """Extracts active transponders for orb_pos from an OE-Alliance / OpenPLi satellites.xml payload."""
    target_norm = normalize_orb_pos(orb_pos)
    tps = []
    seen = set()
    sat_re = re.compile(r'<sat\b[^>]*position="(-?\d+)"[^>]*>(.*?)</sat>', re.IGNORECASE | re.DOTALL)
    tp_re = re.compile(r'<transponder\b([^>]+?)/>', re.IGNORECASE)
    for sat_m in sat_re.finditer(xml_text or ""):
        sat_pos = int(sat_m.group(1))
        if normalize_orb_pos(sat_pos) != target_norm:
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
            pol_str = "V" if pol_idx == 1 else "H"
            sys_idx = int(sys_m.group(1)) if sys_m else 0
            mod_idx = int(mod_m.group(1)) if mod_m else (2 if sys_idx == 1 else 1)
            if freq_mhz < 3400 or freq_mhz > 12750 or sr_k < 1000 or sr_k > 45000:
                continue
            key = (freq_mhz, pol_str, sys_idx)
            if key in seen:
                continue
            seen.add(key)
            tps.append({
                "frequency": freq_mhz,
                "polarization": pol_str,
                "symbolRate": sr_k,
                "system": "DVB-S2" if sys_idx == 1 else "DVB-S",
                "modulation": "8PSK" if mod_idx == 2 else "QPSK",
                "channelsHint": "Global satellites.xml",
            })
    return tps


def parse_kingofsat_html(html_text, pos_label=""):
    """Parses live KingOfSat HTML rows for transponder frequency, polarity, real DVB-S/S2 system, modulation, and SR."""
    tps = []
    seen = set()
    row_re = re.compile(
        r'(\d{5})(?:\.\d+)?\s*</td>\s*<td[^>]*>\s*([HV])\s*<([\s\S]{0,420}?)(\d{4,5})\s+\d+/\d+',
        re.IGNORECASE,
    )
    for m in row_re.finditer(html_text or ""):
        freq = int(m.group(1))
        pol = m.group(2).upper()
        mid_ctx = (m.group(3) or "").upper()
        sr = int(m.group(4))
        if freq < 3400 or freq > 12750 or sr < 1000 or sr > 45000:
            continue
        is_s2 = ("DVB-S2" in mid_ctx or "8PSK" in mid_ctx or "16APSK" in mid_ctx or "32APSK" in mid_ctx)
        sys_label = "DVB-S2" if is_s2 else "DVB-S"
        mod_label = "8PSK" if "8PSK" in mid_ctx else "QPSK"
        key = (freq, pol, sys_label)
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
                    req = Request(url, headers={"User-Agent": "SatMasterPro-GlobalSync/3.0.0"})
                    resp = urlopen(req, timeout=12)
                    raw = resp.read()
                    if isinstance(raw, bytes):
                        raw = raw.decode("utf-8", errors="replace")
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

    def sync_all_global_satellites(self, allow_web=True, force=False):
        """
        Ensures the receiver's /etc/tuxbox/satellites.xml contains the full global satellite catalog
        (OE-Alliance/OpenPLi + built-in major orbital catalog) instead of only 1-2 trimmed satellites.
        """
        catalog_sats = []
        source_name = "builtin-global-catalog"
        for orb_pos, sat_name in BUILTIN_SATELLITE_CATALOG_NAMES.items():
            tps = []
            for tp in MODERN_TRANSPONDER_CATALOG.get(orb_pos, []):
                sys_idx = 1 if "S2" in str(tp.get("system", "DVB-S")).upper() else 0
                mod_idx = 2 if "8PSK" in str(tp.get("modulation", "QPSK")).upper() else 1
                pol_idx = 1 if str(tp.get("polarization", "H")).upper().startswith("V") else 0
                tps.append({
                    "frequency": int(tp["frequency"]),
                    "symbol_rate": int(tp["symbolRate"]),
                    "polarization": pol_idx,
                    "fec_inner": 0,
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
                    source_name = web_src

        merged_res = self.sm.merge_satellites(catalog_sats, save=True)
        try:
            from Components.NimManager import nimmanager
            if hasattr(nimmanager, "readTransponders"):
                nimmanager.readTransponders()
        except Exception:
            pass
        return {
            "total_satellites": len(merged_res["satellites"]),
            "added_sats": merged_res["added_sats"],
            "added_tps": merged_res["added_tps"],
            "source": source_name,
        }

    def get_satellite_transponders(self, orb_pos):
        """Returns all known transponders for orb_pos from satellites.xml + catalog."""
        satellites = self.sm.load_satellites()
        sat_entry = self._find_satellite_entry(satellites, orb_pos)
        out = []
        seen = set()
        if sat_entry:
            for tp in sat_entry.get("transponders", []):
                key = (int(tp["frequency"]), int(tp.get("polarization", 0)), int(tp.get("system", 0)))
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
            pol_idx = 1 if str(tp.get("polarization", "H")).upper().startswith("V") else 0
            sys_idx = 1 if "S2" in str(tp.get("system", "DVB-S")).upper() else 0
            mod_idx = 2 if "8PSK" in str(tp.get("modulation", "QPSK")).upper() else 1
            key = (int(tp["frequency"]), pol_idx, sys_idx)
            if key not in seen:
                seen.add(key)
                out.append({
                    "frequency": int(tp["frequency"]),
                    "symbol_rate": int(tp["symbolRate"]),
                    "polarization": pol_idx,
                    "system": sys_idx,
                    "modulation": mod_idx,
                })
        return out

    def fetch_kingofsat_transponders(self, orb_pos):
        """Fetches freshest transponders directly from KingOfSat for the satellite's orbital position."""
        pos_label = format_kingofsat_pos(orb_pos)
        url = "https://en.kingofsat.net/pos-{0}.php".format(pos_label)
        try:
            req = Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; SatMasterPro/3.0.0)"})
            resp = urlopen(req, timeout=8)
            raw = resp.read()
            if isinstance(raw, bytes):
                raw = raw.decode("utf-8", errors="replace")
            return parse_kingofsat_html(raw, pos_label), "kingofsat-live"
        except Exception:
            return [], ""

    def fetch_ai_candidates(self, orb_pos, sat_name="Satellite", known_freqs=None, force=False, allow_web=True):
        """
        Fetches active transponders from:
        1) Global satellites.xml mirrors (OE-Alliance / OpenPLi) + KingOfSat live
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
                pol = "V" if str(c.get("polarization", "H")).upper().startswith("V") else "H"
                key = (freq, pol)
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
        Downloads/merges global + AI transponders missing from satellites.xml, saves them cleanly,
        updates periodic sync state, and returns dict with added transponders ready for fast ServiceScan.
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
            if freq < 3400 or freq > 12750:
                continue
            pol_str = str(cand.get("polarization", "H")).upper()
            pol_idx = 1 if pol_str.startswith("V") else 0
            sr = int(cand.get("symbolRate", 27500))
            sys_str = str(cand.get("system", "DVB-S2")).upper()
            sys_idx = 1 if "S2" in sys_str else 0
            mod_str = str(cand.get("modulation", "8PSK" if sys_idx == 1 else "QPSK")).upper()
            mod_idx = 2 if "8PSK" in mod_str else 1

            already_exists = False
            for ex in existing_tps:
                if abs(int(ex.get("frequency", 0)) - freq) <= 2 and int(ex.get("polarization", 0)) == pol_idx:
                    already_exists = True
                    break
            if already_exists:
                continue

            tp_dict = {
                "frequency": freq,
                "symbol_rate": sr,
                "polarization": pol_idx,
                "fec_inner": 0,
                "system": sys_idx,
                "modulation": mod_idx,
            }
            existing_tps.append(tp_dict)
            added.append({
                "frequency": freq,
                "symbol_rate": sr,
                "polarization": pol_idx,
                "pol_label": "V" if pol_idx == 1 else "H",
                "system": sys_idx,
                "sys_label": "DVB-S2" if sys_idx == 1 else "DVB-S",
                "modulation": mod_idx,
                "mod_label": "8PSK" if mod_idx == 2 else "QPSK",
                "channelsHint": cand.get("channelsHint", ""),
            })

        if auto_save:
            self.mark_synced(orb_pos)
            if added:
                try:
                    self.sm.save_satellites(satellites)
                except Exception:
                    pass
                try:
                    from Components.NimManager import nimmanager
                    if hasattr(nimmanager, "readTransponders"):
                        nimmanager.readTransponders()
                except Exception:
                    pass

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
        cfg = BlindScanConfig(orbital_pos=int(orb_pos), freq_start=3400, freq_end=12750)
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
