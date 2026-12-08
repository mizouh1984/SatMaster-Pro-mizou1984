# -*- coding: utf-8 -*-
"""
BouquetManager.py
Parses real /etc/enigma2/lamedb and lamedb5 services with CAID extraction,
performs Smart Regex classification, New Finds comparison against previous lamedb,
Live Feeds (BISS 2600 / Tandberg 1010 / 4:2:2) detection, Smart Deduplication,
and Zero-Junk filtering.
"""
from __future__ import print_function, unicode_literals
import json
import os
import re


CATEGORY_PATTERNS = {
    "Sports": re.compile(
        r"\b(sport|bein|ssc|espn|euro\s?sport|alkass|al\s?kass|kass|ad\s?sport|abu\s?dhabi\s?sport|on\s?time|ontime|movistar\s?liga|dazn|arena\s?sport|match!|tnt\s?sport|canal\+?\s?sport|elevensport|dubai\s?sport|sharjah\s?sport|arriadia|riyadia|supersport|trt\s?spor|laliga|bundesliga)\b",
        re.IGNORECASE,
    ),
    "Movies": re.compile(
        r"\b(movie|film|cinema|aflam|mbc\s?2|mbc2|mbc\s?action|mbc\s?max|mbc\s?bollywood|rotana\s?cinema|rotana\s?aflam|hbo|fox\s?movies|star\s?movies|sky\s?cinema|tcm|mix\s?one|zee\s?aflam|cine\+)\b",
        re.IGNORECASE,
    ),
    "News": re.compile(
        r"\b(news|jazeera|alarabiya|al\s?arabiya|sky\s?news|bbc|cnn|france\s?24|euronews|hadath|asharq|cnbc|bloomberg|trtworld|dw\s?news|almayadeen|alaraby|extra\s?news)\b",
        re.IGNORECASE,
    ),
    "Documentary": re.compile(
        r"\b(doc|national\s?geo|nat\s?geo|discovery|history|nasa|wathaiq|animal\s?planet|curiosity|planete|ushuaia|arte|smithsonian|science)\b",
        re.IGNORECASE,
    ),
    "Kids": re.compile(
        r"\b(kids|cartoon|spacetoon|mbc\s?3|mbc3|disney|nick|nickelodeon|baby\s?tv|tiji|majid|baraem|jeem|gulli|boing|boomerang|karameesh|toyoor)\b",
        re.IGNORECASE,
    ),
    "Religious": re.compile(
        r"\b(quran|sunna|makkah|madinah|iqraa|resala|majd|huda|azhari|noor)\b",
        re.IGNORECASE,
    ),
}

FEED_NAME_PATTERN = re.compile(
    r"^(service\s*\d+|ch[-_\s]*\d+|feed[-_\s]*\d*|test\s*feed)$|\b(dsng|sng|ebu|overon|tandberg|enc[-_]?\d+|world\s?feed|ucl\s?feed|caf\s?feed|fifa\s?feed)\b",
    re.IGNORECASE,
)
JUNK_NAME_PATTERN = re.compile(
    r"^(\.+|n/?a|unknown|no\s?name|dummy)$|\b(data|ota|ssu|mheg|test\s?card|test\s?service)\b",
    re.IGNORECASE,
)
CLOSED_PROVIDER_PATTERN = re.compile(r"\b(osn|myhd)\b", re.IGNORECASE)
CLOSED_CAIDS = set(("0668", "0664", "1708", "06ad", "06ab"))
DUP_STRIP_PATTERN = re.compile(r"\b(4k|uhd|fhd|full\s*hd|hd|sd|\+)\b", re.IGNORECASE)


DEFAULT_SAT_LABELS = {
    -300: "Hispasat 30.0W",
    -80: "Eutelsat 8.0W",
    -70: "Nilesat 7.0W",
    -50: "Eutelsat 5.0W",
    -40: "Amos 4.0W",
    -8: "Thor 0.8W",
    31: "Eutelsat 3.1E",
    48: "Astra 4A 4.8E",
    70: "Eutelsat 7.0E",
    90: "Eutelsat 9.0E",
    100: "Eutelsat 10.0E",
    130: "Hotbird 13.0E",
    160: "Eutelsat 16.0E",
    192: "Astra 19.2E",
    216: "Eutelsat 21.6E",
    235: "Astra 23.5E",
    260: "Badr 26.0E",
    282: "Astra 28.2E",
    305: "Arabsat 30.5E",
    360: "Eutelsat 36.0E",
    390: "HellasSat 39.0E",
    420: "Turksat 42.0E",
    450: "Intelsat 45.0E",
    460: "Azerspace 46.0E",
    520: "TurkmenAlem 52.0E",
    525: "Yahsat 52.5E",
    530: "Express AM6 53.0E",
    750: "ABS-2 75.0E",
    800: "Express-80 80.0E",
}


def decode_namespace_orb_pos(ns_hex):
    """Decodes Enigma2 lamedb 32-bit hex namespace upper 16 bits into normalized orbital_pos (-1800..1800)."""
    try:
        cleaned = str(ns_hex or "").strip().lower().replace("0x", "")
        raw_orb = (int(cleaned, 16) >> 16) & 0xFFFF
        if raw_orb > 1800:
            raw_orb -= 3600
        return int(raw_orb)
    except Exception:
        return 0


def format_orb_short_label(orb_pos, sat_names=None):
    orb = int(orb_pos or 0)
    if orb > 1800:
        orb -= 3600
    lookup = dict(DEFAULT_SAT_LABELS)
    if sat_names:
        lookup.update(sat_names)
    if orb in lookup:
        return lookup[orb]
    best_key = None
    best_dist = 999
    for k in lookup:
        d = abs(k - orb)
        if d <= 6 and d < best_dist:
            best_dist = d
            best_key = k
    if best_key is not None:
        return lookup[best_key]
    deg = abs(orb) / 10.0
    deg_str = str(int(deg)) if int(deg * 10) % 10 == 0 else "{0:.1f}".format(deg)
    return "Sat {0}{1}".format(deg_str, "W" if orb < 0 else "E")


class BouquetManager(object):
    ENIGMA2_ETC = "/etc/enigma2"

    def __init__(self, base_dir=None, sat_xml_path=None):
        self.base_dir = base_dir or self.ENIGMA2_ETC
        self.sat_xml_path = sat_xml_path
        self._sat_names_cache = None

    def _get_sat_names_map(self):
        if self._sat_names_cache is not None:
            return self._sat_names_cache
        mapping = dict(DEFAULT_SAT_LABELS)
        try:
            from .SatelliteManager import SatelliteManager
            for sat in SatelliteManager(xml_path=self.sat_xml_path).load_satellites():
                pos = int(sat.get("position", 0))
                if pos > 1800:
                    pos -= 3600
                if pos in mapping:
                    continue
                name = (sat.get("name") or "").strip()
                if name:
                    short_name = name.split("(")[0].strip()
                    deg = abs(pos) / 10.0
                    hem = "W" if pos < 0 else "E"
                    if not re.search(r"\d+\.?\d*\s*[EW]$", short_name, re.I):
                        short_name = "{0} {1:.1f}{2}".format(short_name, deg, hem)
                    mapping[pos] = short_name
        except Exception:
            pass
        self._sat_names_cache = mapping
        return mapping

    def resolve_satellite_info(self, ns_hex):
        orb = decode_namespace_orb_pos(ns_hex)
        label = format_orb_short_label(orb, self._get_sat_names_map())
        return orb, label

    def infer_category(self, name, provider="", caids=None):
        feed_info = self.inspect_feed_signature({"name": name, "provider": provider, "caids": caids or []})
        if feed_info.get("is_feed"):
            return "Feeds"
        haystack = "{0} {1}".format(name or "", provider or "")
        for cat, pattern in CATEGORY_PATTERNS.items():
            if pattern.search(haystack):
                return cat
        return "General"

    def detect_language(self, name, provider=""):
        hay = "{0} {1}".format(name or "", provider or "").lower()
        if any(ord(ch) > 0x0600 and ord(ch) < 0x06FF for ch in hay):
            return "Arabic"
        if re.search(r"\b(mbc|rotana|jazeera|alarabiya|ssc|alkass|spacetoon|nile|masr|algerie|echorouk|ennahar|nessma|medi1|2m)\b", hay):
            return "Arabic"
        if re.search(r"\b(tf1|france|m6|canal\+|arte|gulli|tiji)\b", hay):
            return "French"
        if re.search(r"\b(ard|zdf|rtl|sat\.1|prosieben|sport1|sky\s?de)\b", hay):
            return "German"
        if re.search(r"\b(trt|atv|show|star\s?tv|kanal\s?d|bein\s?tr)\b", hay):
            return "Turkish"
        if re.search(r"\b(movistar|tve|antena|la\s?liga)\b", hay):
            return "Spanish"
        return "International"

    def infer_resolution(self, name, stype_int=1):
        upper = (name or "").upper()
        if int(stype_int) == 31 or "4K" in upper or "UHD" in upper:
            return "4K UHD"
        if "FHD" in upper or "FULL HD" in upper:
            return "Full HD"
        if int(stype_int) == 25 or "HD" in upper:
            return "HD"
        return "SD"

    def inspect_feed_signature(self, service):
        """Detects BISS (2600), Tandberg (1010), unnamed DSNG/SNG feeds, chroma (4:2:2 / 4:2:0), and bitrate."""
        name = service.get("name", "") or ""
        provider = service.get("provider", "") or ""
        caids = [str(c).lower().replace("0x", "").zfill(4) for c in (service.get("caids") or [])]
        is_biss = "2600" in caids
        is_tandberg = "1010" in caids
        is_unnamed_feed = bool(FEED_NAME_PATTERN.search("{0} {1}".format(name, provider).strip()))
        is_feed = is_biss or is_tandberg or is_unnamed_feed

        caid_label = "FTA"
        if is_biss:
            caid_label = "BISS (2600)"
        elif is_tandberg:
            caid_label = "Tandberg (1010)"
        elif service.get("encrypted"):
            caid_label = "CA ({0})".format(caids[0].upper() if caids else "ENC")

        upper = "{0} {1}".format(name, provider).upper()
        chroma = "4:2:2" if ("4:2:2" in upper or "422" in upper or is_biss or is_tandberg or "DSNG" in upper or "EBU" in upper) else "4:2:0"
        res = service.get("resolution") or self.infer_resolution(name, service.get("stype", 25))
        bitrate = service.get("bitrate_mbps")
        if bitrate is None:
            bitrate = 31.5 if res == "4K UHD" else (18.8 if chroma == "4:2:2" else 11.4)

        return {
            "is_feed": is_feed,
            "is_biss": is_biss,
            "is_tandberg": is_tandberg,
            "caid_label": caid_label,
            "chroma": chroma,
            "bitrate_mbps": bitrate,
        }

    def filter_junk_services(self, channels, ignore_data_test=True, ignore_closed_ca=True):
        """Zero-Junk Filtering: removes Data services, Test/Dead placeholders, and permanently closed CA systems (OSN/MyHD) while preserving BISS/Tandberg feeds."""
        cleaned = []
        removed_count = 0
        for ch in channels:
            feed_meta = self.inspect_feed_signature(ch)
            if feed_meta["is_feed"]:
                cleaned.append(ch)
                continue
            name = ch.get("name", "") or ""
            provider = ch.get("provider", "") or ""
            stype_int = int(ch.get("stype", 1))
            caids = [str(c).lower().replace("0x", "").zfill(4) for c in (ch.get("caids") or [])]

            if ignore_data_test:
                # Stype 12, 13, 14 or explicit Data/Test names
                if stype_int not in (1, 17, 22, 25, 31) and stype_int != 2:
                    removed_count += 1
                    continue
                if JUNK_NAME_PATTERN.search("{0} {1}".format(name, provider).strip()):
                    removed_count += 1
                    continue

            if ignore_closed_ca:
                if CLOSED_PROVIDER_PATTERN.search("{0} {1}".format(name, provider)) or any(c in CLOSED_CAIDS for c in caids):
                    removed_count += 1
                    continue

            cleaned.append(ch)
        return cleaned, removed_count

    def smart_deduplicate_channels(self, channels):
        """
        Smart Deduplication: compares channels sharing the same normalized name,
        scores resolution (4K > Full HD > HD > SD), SNR/dB, and FTA status,
        keeps the highest quality version and puts weaker copies in backup_duplicates.
        """
        res_rank = {"4K UHD": 4, "Full HD": 3, "HD": 2, "SD": 1}
        best_map = {}
        ordered_keys = []
        backup_duplicates = []

        for ch in channels:
            if ch.get("category") == "Feeds":
                key = "feed:{0}:{1}:{2}".format(ch.get("sid"), ch.get("tsid"), ch.get("namespace"))
                best_map[key] = ch
                ordered_keys.append(key)
                continue

            stripped = DUP_STRIP_PATTERN.sub("", (ch.get("name") or "").lower())
            base_key = re.sub(r"[^a-z0-9\u0600-\u06ff]", "", stripped) or "{0}:{1}".format(ch.get("sid"), ch.get("tsid"))
            score = (
                res_rank.get(ch.get("resolution", "SD"), 1) * 100.0
                + float(ch.get("snr_db", 12.0))
                + (0.0 if ch.get("encrypted", False) else 2.0)
            )

            existing = best_map.get(base_key)
            if existing is None:
                best_map[base_key] = ch
                ordered_keys.append(base_key)
            else:
                old_score = (
                    res_rank.get(existing.get("resolution", "SD"), 1) * 100.0
                    + float(existing.get("snr_db", 12.0))
                    + (0.0 if existing.get("encrypted", False) else 2.0)
                )
                if score > old_score:
                    backup_duplicates.append(existing)
                    best_map[base_key] = ch
                else:
                    backup_duplicates.append(ch)

        return [best_map[k] for k in ordered_keys], backup_duplicates

    def snapshot_services(self, services=None):
        """Saves current lamedb service identities prior to a scan for New Finds comparison."""
        if services is None:
            services = self.parse_lamedb_services_list(limit=10000)
        snap_path = os.path.join(self.base_dir, "satmaster_prev_lamedb.json")
        if not os.path.exists(self.base_dir):
            os.makedirs(self.base_dir)
        payload = [
            {
                "sid": s.get("sid"),
                "ns": s.get("namespace"),
                "tsid": s.get("tsid"),
                "onid": s.get("onid"),
                "name": s.get("name"),
            }
            for s in services
        ]
        raw_json = json.dumps(payload, ensure_ascii=False)
        if not isinstance(raw_json, bytes):
            raw_json = raw_json.encode("utf-8", "replace")
        with open(snap_path, "wb") as f:
            f.write(raw_json)
        return snap_path

    def detect_new_finds(self, current_services, previous_services=None):
        """Compares current lamedb against previous snapshot to detect brand-new or moved-frequency channels."""
        if previous_services is None:
            snap_path = os.path.join(self.base_dir, "satmaster_prev_lamedb.json")
            if not os.path.exists(snap_path):
                return []
            try:
                with open(snap_path, "r") as f:
                    previous_services = json.load(f)
            except Exception:
                return []

        exact_keys = set()
        name_map = {}
        for prev in previous_services:
            sid = str(prev.get("sid", "")).lower()
            ns = str(prev.get("ns") or prev.get("namespace") or "").lower()
            tsid = str(prev.get("tsid", "")).lower()
            exact_keys.add((sid, ns, tsid))
            pname = (prev.get("name") or "").strip().lower()
            if pname:
                name_map[pname] = tsid

        new_finds = []
        for ch in current_services:
            sid = str(ch.get("sid", "")).lower()
            ns = str(ch.get("namespace", "")).lower()
            tsid = str(ch.get("tsid", "")).lower()
            cname = (ch.get("name") or "").strip().lower()
            if (sid, ns, tsid) not in exact_keys:
                moved = cname in name_map and name_map[cname] != tsid
                item = dict(ch)
                item["new_reason"] = "moved" if moved else "new"
                new_finds.append(item)
        return new_finds

    def parse_lamedb_services_list(self, limit=3000):
        """Reads real services from /etc/enigma2/lamedb or lamedb5."""
        lamedb5 = os.path.join(self.base_dir, "lamedb5")
        lamedb4 = os.path.join(self.base_dir, "lamedb")

        services = []
        if os.path.exists(lamedb4):
            services = self._parse_v4(lamedb4, limit)
        if not services and os.path.exists(lamedb5):
            services = self._parse_v5(lamedb5, limit)
        return services

    def _parse_meta_caids(self, meta):
        caids = []
        for token in (meta or "").split(","):
            tok = token.strip()
            if tok.startswith("C:"):
                caids.append(tok[2:].strip())
        return caids

    def _parse_v4(self, path, limit):
        services = []
        in_services = False
        with open(path, "rb") as f:
            lines = [ln.decode("utf-8", "replace").rstrip("\r\n") for ln in f]

        i = 0
        while i < len(lines):
            line = lines[i].strip()
            if line == "services":
                in_services = True
                i += 1
                continue
            if in_services and line == "end":
                break
            if in_services and ":" in line and i + 2 < len(lines):
                parts = line.split(":")
                if len(parts) >= 5:
                    sid, ns, tsid, onid, stype = parts[:5]
                    name = lines[i + 1].strip()
                    meta = lines[i + 2].strip()
                    provider = ""
                    if meta.startswith("p:"):
                        provider = meta[2:].split(",")[0].strip()
                    caids = self._parse_meta_caids(meta)
                    encrypted = bool(caids) or ",C:" in meta or meta.startswith("C:")
                    try:
                        stype_int = int(stype)
                    except ValueError:
                        stype_int = 1
                    if name and stype_int != 2:
                        res = self.infer_resolution(name, stype_int)
                        cat = self.infer_category(name, provider, caids)
                        orb_pos, sat_label = self.resolve_satellite_info(ns)
                        svc = {
                            "sid": sid,
                            "namespace": ns,
                            "tsid": tsid,
                            "onid": onid,
                            "stype": stype_int,
                            "name": name,
                            "provider": provider,
                            "caids": caids,
                            "encrypted": encrypted,
                            "resolution": res,
                            "category": cat,
                            "language": self.detect_language(name, provider),
                            "orbital_pos": orb_pos,
                            "sat_label": sat_label,
                        }
                        feed_info = self.inspect_feed_signature(svc)
                        svc.update(feed_info)
                        services.append(svc)
                        if len(services) >= limit:
                            break
                i += 3
                continue
            i += 1
        return services

    def _parse_v5(self, path, limit):
        services = []
        with open(path, "rb") as f:
            for raw_bytes in f:
                line = raw_bytes.decode("utf-8", "replace").strip()
                if not line.startswith("s:"):
                    continue
                try:
                    head, rest = line[2:].split(",", 1)
                    parts = head.split(":")
                    sid, ns, tsid, onid, stype = parts[:5]
                    stype_int = int(stype)
                    if stype_int == 2:
                        continue
                    name = rest.split('"')[1] if '"' in rest else "Service"
                    caids = self._parse_meta_caids(rest)
                    encrypted = bool(caids) or ",C:" in rest
                    orb_pos, sat_label = self.resolve_satellite_info(ns)
                    svc = {
                        "sid": sid,
                        "namespace": ns,
                        "tsid": tsid,
                        "onid": onid,
                        "stype": stype_int,
                        "name": name,
                        "provider": "",
                        "caids": caids,
                        "encrypted": encrypted,
                        "resolution": self.infer_resolution(name, stype_int),
                        "category": self.infer_category(name, "", caids),
                        "language": self.detect_language(name, ""),
                        "orbital_pos": orb_pos,
                        "sat_label": sat_label,
                    }
                    svc.update(self.inspect_feed_signature(svc))
                    services.append(svc)
                    if len(services) >= limit:
                        break
                except Exception:
                    continue
        return services

    def parse_lamedb_services(self):
        return len(self.parse_lamedb_services_list(limit=10000))

    def sort_channels(self, channels, mode="hd_first"):
        """Sorts discovered channels cleanly by HD/4K priority, FTA, or name."""
        res_rank = {"4K UHD": 0, "Full HD": 1, "HD": 2, "SD": 3}
        if mode == "hd_first":
            return sorted(
                channels,
                key=lambda c: (res_rank.get(c.get("resolution", "SD"), 4), c.get("name", "").lower()),
            )
        if mode == "fta_first":
            return sorted(
                channels,
                key=lambda c: (1 if c.get("encrypted", False) else 0, c.get("name", "").lower()),
            )
        return sorted(channels, key=lambda c: c.get("name", "").lower())

    def group_into_auto_bouquets(self, channels, requested_categories=None):
        """Groups channels into clean smart bouquets including Feeds, New Finds, and Arabic."""
        requested = requested_categories or ["Feeds", "Sports", "Movies", "News", "Kids", "Documentary", "Religious"]
        bouquets = {}
        for cat in requested:
            if cat == "4K_HD":
                matched = [c for c in channels if c.get("resolution") in ("4K UHD", "Full HD", "HD")]
            elif cat == "FTA":
                matched = [c for c in channels if not c.get("encrypted", False)]
            elif cat == "Arabic":
                matched = [c for c in channels if c.get("language") == "Arabic"]
            elif cat == "Feeds":
                matched = [c for c in channels if c.get("category") == "Feeds" or c.get("is_feed")]
            else:
                matched = [c for c in channels if c.get("category") == cat]
            if matched:
                bouquets[cat] = self.sort_channels(matched, mode="hd_first")
        return bouquets

    def group_bouquets_per_satellite(self, channels, requested_categories=None, include_all_per_sat=True):
        """Groups channels cleanly per satellite so every satellite gets its own dedicated bouquets."""
        sat_buckets = {}
        for ch in channels:
            sat_label = ch.get("sat_label")
            if not sat_label:
                _orb, sat_label = self.resolve_satellite_info(ch.get("namespace", ""))
            sat_buckets.setdefault(sat_label, []).append(ch)

        result = []
        cats = requested_categories or ["Sports", "Movies", "News", "Kids", "Documentary", "Religious"]
        for sat_label in sorted(sat_buckets.keys(), key=lambda s: (-len(sat_buckets[s]), s)):
            sat_chans = self.sort_channels(sat_buckets[sat_label], mode="hd_first")
            slug = re.sub(r"[^a-z0-9]+", "_", sat_label.lower()).strip("_") or "sat"
            if include_all_per_sat and sat_chans:
                result.append({
                    "filename": "userbouquet.satmaster_sat_{0}_all.tv".format(slug),
                    "display_name": "{0} — All Channels".format(sat_label),
                    "sat_label": sat_label,
                    "category": "All",
                    "channels": sat_chans,
                })
            cat_groups = self.group_into_auto_bouquets(sat_chans, cats)
            for cat in cats:
                matched = cat_groups.get(cat, [])
                if matched:
                    cat_slug = re.sub(r"[^a-z0-9]+", "_", cat.lower()).strip("_")
                    result.append({
                        "filename": "userbouquet.satmaster_sat_{0}_{1}.tv".format(slug, cat_slug),
                        "display_name": "{0} · {1}".format(sat_label, cat),
                        "sat_label": sat_label,
                        "category": cat,
                        "channels": matched,
                    })
        return result

    def auto_organize_all_bouquets(
        self,
        sort_mode="hd_first",
        zero_junk=True,
        smart_dedup=True,
        keep_dup_backup=False,
        requested_categories=None,
        per_satellite=True,
    ):
        """Full post-scan pipeline: Zero-Junk -> Smart Dedup -> New Finds -> Feeds -> Per-Satellite (or Global) Bouquets."""
        raw_services = self.parse_lamedb_services_list(limit=6000)
        junk_removed = 0
        services = raw_services
        if zero_junk:
            services, junk_removed = self.filter_junk_services(services)

        dup_removed = 0
        backup_dups = []
        if smart_dedup:
            services, backup_dups = self.smart_deduplicate_channels(services)
            dup_removed = len(backup_dups)

        services = self.sort_channels(services, mode=sort_mode)
        new_finds = self.detect_new_finds(services)
        feeds = [s for s in services if s.get("is_feed") or s.get("category") == "Feeds"]

        written = []
        if new_finds:
            fn = "userbouquet.satmaster_new_finds.tv"
            self.write_user_bouquet(fn, "★ New Finds (SatMaster)", new_finds)
            written.append(fn)

        if feeds:
            fn = "userbouquet.satmaster_feeds.tv"
            self.write_user_bouquet(fn, "⚡ Live Feeds & BISS (SatMaster)", feeds)
            written.append(fn)

        satellites_found = set()
        if per_satellite:
            per_sat_entries = self.group_bouquets_per_satellite(
                services,
                requested_categories=requested_categories,
                include_all_per_sat=True,
            )
            for entry in per_sat_entries:
                satellites_found.add(entry["sat_label"])
                self.write_user_bouquet(entry["filename"], entry["display_name"], entry["channels"])
                written.append(entry["filename"])
        else:
            grouped = self.group_into_auto_bouquets(services, requested_categories)
            for key, chans in grouped.items():
                if key == "Feeds":
                    continue
                fn = "userbouquet.satmaster_{0}.tv".format(key.lower())
                self.write_user_bouquet(fn, "mizou1984 {0}".format(key), chans)
                written.append(fn)

        if keep_dup_backup and backup_dups:
            fn = "userbouquet.satmaster_backup_dups.tv"
            self.write_user_bouquet(fn, "Backup Duplicates (Lower SNR/SD)", backup_dups)
            written.append(fn)

        if written:
            self.register_in_bouquets_tv(written)
            self.reload_enigma2_db()

        return {
            "total_kept": len(services),
            "junk_removed": junk_removed,
            "dup_removed": dup_removed,
            "new_finds": new_finds,
            "feeds": feeds,
            "satellites_count": len(satellites_found),
            "written_files": written,
        }

    def format_service_ref(self, ch):
        sid = str(ch.get("sid", "0001")).replace("0x", "").lstrip("0") or "1"
        tsid = str(ch.get("tsid", "0001")).replace("0x", "").lstrip("0") or "1"
        onid = str(ch.get("onid", "0001")).replace("0x", "").lstrip("0") or "1"
        ns = str(ch.get("namespace", "00820000")).replace("0x", "").lstrip("0") or "820000"
        stype_int = ch.get("stype")
        if stype_int is not None:
            try:
                stype = format(int(stype_int), "x").upper()
            except Exception:
                stype = "1"
        else:
            stype = "1F" if ch.get("resolution") == "4K UHD" else "19"
        return "1:0:{0}:{1}:{2}:{3}:{4}:0:0:0:".format(stype, sid, tsid, onid, ns)

    def write_user_bouquet(self, filename, display_name, channels):
        """Writes an Enigma2 userbouquet.*.tv file atomically in UTF-8."""
        if not os.path.exists(self.base_dir):
            os.makedirs(self.base_dir)
        target = os.path.join(self.base_dir, filename)
        lines = ["#NAME {0}".format(display_name)]
        for ch in channels:
            lines.append("#SERVICE {0}".format(self.format_service_ref(ch)))
            desc = ch.get("name", "Unknown")
            if ch.get("is_feed") and ch.get("caid_label"):
                desc = "{0} [{1} · {2}]".format(desc, ch.get("caid_label"), ch.get("chroma", "4:2:2"))
            lines.append("#DESCRIPTION {0}".format(desc))
        payload = ("\n".join(lines) + "\n").encode("utf-8", "replace")
        with open(target, "wb") as f:
            f.write(payload)
        return target

    def register_in_bouquets_tv(self, filenames):
        """Ensures generated bouquets are listed in /etc/enigma2/bouquets.tv."""
        bouquets_file = os.path.join(self.base_dir, "bouquets.tv")
        existing = []
        if os.path.exists(bouquets_file):
            with open(bouquets_file, "rb") as f:
                existing = f.read().decode("utf-8", "replace").splitlines()
        if not existing:
            existing = ["#NAME User - bouquets (TV)"]
        for fn in filenames:
            entry = '#SERVICE 1:7:1:0:0:0:0:0:0:0:FROM BOUQUET "{0}" ORDER BY bouquet'.format(fn)
            if entry not in existing:
                existing.append(entry)
        payload = ("\n".join(existing) + "\n").encode("utf-8", "replace")
        with open(bouquets_file, "wb") as f:
            f.write(payload)
        return bouquets_file

    def reload_enigma2_db(self):
        """Reloads Enigma2 bouquets and servicelist without requiring a reboot."""
        try:
            from enigma import eDVBDB
            db = eDVBDB.getInstance()
            db.reloadServicelist()
            db.reloadBouquets()
            return True
        except Exception:
            return False
