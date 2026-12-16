# -*- coding: utf-8 -*-
"""
SatelliteManager.py
Reads, validates, modifies, and writes /etc/tuxbox/satellites.xml safely.
"""
from __future__ import print_function, unicode_literals
import os
import xml.etree.ElementTree as ET


class SatelliteManager(object):
    DEFAULT_XML_PATH = "/etc/tuxbox/satellites.xml"
    FALLBACK_XML_PATHS = (
        "/etc/tuxbox/satellites.xml",
        "/etc/enigma2/satellites.xml",
        "/usr/share/tuxbox/satellites.xml",
        "/usr/share/enigma2/satellites.xml",
    )

    def __init__(self, xml_path=None):
        self.xml_path = xml_path or self.DEFAULT_XML_PATH

    def _resolve_read_path(self):
        if os.path.exists(self.xml_path):
            return self.xml_path
        if self.xml_path == self.DEFAULT_XML_PATH:
            for alt in self.FALLBACK_XML_PATHS:
                if os.path.exists(alt):
                    return alt
        return self.xml_path

    def parse_xml_text(self, xml_text):
        satellites = []
        if not xml_text or "<sat" not in xml_text:
            return satellites
        root = ET.fromstring(xml_text.encode("utf-8") if not isinstance(xml_text, bytes) else xml_text)
        for sat_el in root.findall("sat"):
            tps = []
            for tp in sat_el.findall("transponder"):
                tps.append({
                    "frequency": int(tp.attrib.get("frequency", 0)) // 1000,
                    "symbol_rate": int(tp.attrib.get("symbol_rate", 0)) // 1000,
                    "polarization": int(tp.attrib.get("polarization", 0)),
                    "fec_inner": int(tp.attrib.get("fec_inner", 0)),
                    "system": int(tp.attrib.get("system", 0)),
                    "modulation": int(tp.attrib.get("modulation", 1)),
                })
            satellites.append({
                "name": sat_el.attrib.get("name", "Satellite"),
                "position": int(sat_el.attrib.get("position", 0)),
                "flags": int(sat_el.attrib.get("flags", 1)),
                "transponders": tps,
            })
        return satellites

    def load_satellites(self):
        src_path = self._resolve_read_path()
        if not os.path.exists(src_path):
            return []
        try:
            tree = ET.parse(src_path)
            root = tree.getroot()
        except Exception:
            return []
        satellites = []
        for sat_el in root.findall("sat"):
            tps = []
            for tp in sat_el.findall("transponder"):
                tps.append({
                    "frequency": int(tp.attrib.get("frequency", 0)) // 1000,
                    "symbol_rate": int(tp.attrib.get("symbol_rate", 0)) // 1000,
                    "polarization": int(tp.attrib.get("polarization", 0)),
                    "fec_inner": int(tp.attrib.get("fec_inner", 0)),
                    "system": int(tp.attrib.get("system", 0)),
                    "modulation": int(tp.attrib.get("modulation", 1)),
                })
            satellites.append({
                "name": sat_el.attrib.get("name", "Satellite"),
                "position": int(sat_el.attrib.get("position", 0)),
                "flags": int(sat_el.attrib.get("flags", 1)),
                "transponders": tps,
            })
        return satellites

    def merge_satellites(self, extra_satellites, save=True):
        """Merges additional satellites and transponders cleanly into satellites.xml without duplicates."""
        current = self.load_satellites()
        by_norm = {}
        ordered = []

        def _norm(p):
            v = int(p)
            return v - 3600 if v > 1800 else v

        for sat in current:
            k = _norm(sat.get("position", 0))
            if k not in by_norm:
                by_norm[k] = sat
                ordered.append(sat)

        added_sats = 0
        added_tps = 0
        for ext in extra_satellites:
            pos = int(ext.get("position", 0))
            k = _norm(pos)
            if k not in by_norm:
                clone = {
                    "name": ext.get("name", "Satellite"),
                    "position": k,
                    "flags": int(ext.get("flags", 1)),
                    "transponders": list(ext.get("transponders", [])),
                }
                by_norm[k] = clone
                ordered.append(clone)
                added_sats += 1
                added_tps += len(clone["transponders"])
            else:
                target_tps = by_norm[k].setdefault("transponders", [])
                seen = set(
                    (
                        int(t.get("frequency", 0)),
                        int(t.get("polarization", 0)),
                        int(t.get("symbol_rate", 0)),
                        int(t.get("system", 0)),
                    )
                    for t in target_tps
                )
                for tp in ext.get("transponders", []):
                    key = (
                        int(tp.get("frequency", 0)),
                        int(tp.get("polarization", 0)),
                        int(tp.get("symbol_rate", 0)),
                        int(tp.get("system", 0)),
                    )
                    if key[0] > 0 and key not in seen:
                        seen.add(key)
                        target_tps.append(dict(tp))
                        added_tps += 1

        if save and (added_sats or added_tps or not os.path.exists(self.xml_path)):
            ordered.sort(key=lambda s: _norm(s.get("position", 0)))
            self.save_satellites(ordered)
        return {"satellites": ordered, "added_sats": added_sats, "added_tps": added_tps}

    def reload_receiver_satellites(self):
        """Forces Enigma2 NimManager & eDVBDB to reload updated satellites.xml immediately without reboot."""
        try:
            from Components.NimManager import nimmanager
            if hasattr(nimmanager, "readSatellites"):
                nimmanager.readSatellites()
            if hasattr(nimmanager, "readTransponders"):
                nimmanager.readTransponders()
        except Exception:
            pass
        try:
            from enigma import eDVBDB
            db = eDVBDB.getInstance()
            if hasattr(db, "reloadServicelist"):
                db.reloadServicelist()
        except Exception:
            pass

    def save_satellites(self, satellites):
        root = ET.Element("satellites")
        for sat in satellites:
            sat_el = ET.SubElement(
                root,
                "sat",
                {
                    "name": str(sat["name"]),
                    "flags": str(sat.get("flags", 1)),
                    "position": str(sat["position"]),
                },
            )
            for tp in sat.get("transponders", []):
                ET.SubElement(
                    sat_el,
                    "transponder",
                    {
                        "frequency": str(int(tp["frequency"]) * 1000),
                        "symbol_rate": str(int(tp["symbol_rate"]) * 1000),
                        "polarization": str(tp.get("polarization", 0)),
                        "fec_inner": str(tp.get("fec_inner", 0)),
                        "system": str(tp.get("system", 1)),
                        "modulation": str(tp.get("modulation", 2)),
                    },
                )
        parent_dir = os.path.dirname(self.xml_path)
        if parent_dir and not os.path.exists(parent_dir):
            os.makedirs(parent_dir)
        tmp_path = self.xml_path + ".tmp"
        tree = ET.ElementTree(root)
        tree.write(tmp_path, encoding="utf-8", xml_declaration=True)
        if os.path.exists(self.xml_path):
            os.remove(self.xml_path)
        os.rename(tmp_path, self.xml_path)

        # Keep /etc/enigma2/satellites.xml in sync if it exists on the receiver (overrides /etc/tuxbox)
        if self.xml_path == self.DEFAULT_XML_PATH and os.path.exists("/etc/enigma2/satellites.xml"):
            try:
                e2_tmp = "/etc/enigma2/satellites.xml.tmp"
                tree.write(e2_tmp, encoding="utf-8", xml_declaration=True)
                os.remove("/etc/enigma2/satellites.xml")
                os.rename(e2_tmp, "/etc/enigma2/satellites.xml")
            except Exception:
                pass
        return self.xml_path
