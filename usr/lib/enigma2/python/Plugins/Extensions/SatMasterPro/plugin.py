# -*- coding: utf-8 -*-
"""
plugin.py
Full interactive Enigma2 GUI for SatMaster Pro:
1. SatMasterBlindScanScreen: Real Tuner/Satellite selector, frequency/step/pol/FTA/NIT settings -> launches native ServiceScan
2. SatMasterBouquetBuilderScreen: Auto-create favorite bouquets from real /etc/enigma2/lamedb + custom bouquet name
3. SatMasterChannelPickerScreen: Search & manually toggle channels into favorite bouquets
4. SatMasterSatelliteScreen: Inspect & add/delete transponders in /etc/tuxbox/satellites.xml
5. SatMasterBackupScreen: Create, restore, and delete .tar.gz channel backups
6. SatMasterSettingsScreen: Customize language, theme, OTA repo, and scan behavior
"""
from __future__ import print_function, unicode_literals
import os
from Plugins.Plugin import PluginDescriptor
from Screens.Screen import Screen
from Screens.MessageBox import MessageBox
from Screens.VirtualKeyBoard import VirtualKeyBoard
from Components.ActionMap import ActionMap
from Components.Label import Label
from Components.MenuList import MenuList
from Components.ConfigList import ConfigListScreen
from Components.config import (
    config,
    ConfigSubsection,
    ConfigYesNo,
    ConfigText,
    ConfigSelection,
    ConfigInteger,
    getConfigListEntry,
)
from enigma import eTimer

from . import _, PLUGIN_VERSION, set_plugin_language
from .CompatLayer import detect_enigma2_image, connect_timer, e2str, get_screen_resolution
from .BlindScanEngine import BlindScanConfig, BlindScanEngine
from .BouquetManager import BouquetManager
from .SatelliteManager import SatelliteManager
from .BackupRestore import BackupRestoreManager
from .OTAUpdater import OTAUpdater, GitHubStoreManager, clean_ota_changelog
from .TransponderAIUpdater import TransponderAIUpdater, BUILTIN_SATELLITE_CATALOG_NAMES, normalize_orb_pos

config.plugins.satmasterpro = ConfigSubsection()
config.plugins.satmasterpro.language = ConfigSelection(
    default="auto",
    choices=[
        ("auto", "Auto (System)"),
        ("ar", "Arabic"),
        ("en", "English"),
        ("fr", "French"),
        ("de", "German"),
        ("es", "Spanish"),
        ("tr", "Turkish"),
    ],
)
config.plugins.satmasterpro.auto_ota = ConfigYesNo(default=True)
config.plugins.satmasterpro.auto_tp_update = ConfigYesNo(default=True)
config.plugins.satmasterpro.sync_interval_hours = ConfigSelection(
    default="24",
    choices=[
        ("0", "Disabled"),
        ("6", "Every 6 Hours"),
        ("12", "Every 12 Hours"),
        ("24", "Daily (24 Hours)"),
        ("168", "Weekly (7 Days)"),
    ],
)
config.plugins.satmasterpro.auto_scan_new_tp = ConfigSelection(
    default="prompt",
    choices=[
        ("prompt", "Prompt Before Scanning New TPs"),
        ("auto", "Auto-Scan New Global TPs Automatically"),
    ],
)
config.plugins.satmasterpro.ai_feed_url = ConfigText(
    default=e2str("https://ais-dev-5htvjpj7ikbwbpve3n2yai-301137660676.europe-west3.run.app/api/ai/transponder-feed"), fixed_size=False
)
config.plugins.satmasterpro.fta_only = ConfigYesNo(default=False)
config.plugins.satmasterpro.backup_before_scan = ConfigYesNo(default=True)
config.plugins.satmasterpro.smart_dedup = ConfigYesNo(default=True)
config.plugins.satmasterpro.zero_junk = ConfigYesNo(default=True)
config.plugins.satmasterpro.bouquets_per_sat = ConfigYesNo(default=True)
config.plugins.satmasterpro.keep_dup_backup = ConfigYesNo(default=False)
config.plugins.satmasterpro.sort_mode = ConfigSelection(
    default="hd_first",
    choices=[("hd_first", "4K / HD First"), ("fta_first", "FTA First"), ("alphabetical", "A - Z")],
)
config.plugins.satmasterpro.github_repo = ConfigText(
    default=e2str("mizouh1984/SatMaster-Pro-mizou1984"), fixed_size=False
)

set_plugin_language(config.plugins.satmasterpro.language.value)


# ---------------------------------------------------------------------------
# 1. REAL BLIND SCAN & TRANSPONDER SCAN SETUP SCREEN (FULL HD 1920x1080)
# ---------------------------------------------------------------------------
class SatMasterBlindScanScreen(ConfigListScreen, Screen):
    skin = """
    <screen name="SatMasterBlindScanScreen" position="0,0" size="1920,1080" flags="wfNoBorder" backgroundColor="#070b14" title="SatMaster Pro mizou1984 - Blind Scan">
        <eLabel position="0,0" size="1920,125" backgroundColor="#0f172a" zPosition="-1" />
        <ePixmap pixmap="/usr/lib/enigma2/python/Plugins/Extensions/SatMasterPro/plugin.png" position="48,18" size="180,90" alphatest="blend" />
        <widget name="header" position="255,34" size="1580,55" font="Regular;40" foregroundColor="#38bdf8" backgroundColor="#0f172a" transparent="1" />
        <eLabel position="48,155" size="1824,625" backgroundColor="#0f172a" zPosition="-1" />
        <widget name="config" position="80,185" size="1760,565" font="Regular;30" itemHeight="56" scrollbarMode="showOnDemand" backgroundColor="#0f172a" />
        <eLabel position="48,805" size="1824,125" backgroundColor="#111827" zPosition="-1" />
        <widget name="info_box" position="80,825" size="1760,85" font="Regular;26" foregroundColor="#cbd5e1" backgroundColor="#111827" transparent="1" />
        <widget name="key_red" position="48,965" size="430,70" font="Regular;28" halign="center" valign="center" backgroundColor="#991b1b" foregroundColor="#ffffff" />
        <widget name="key_green" position="512,965" size="430,70" font="Regular;28" halign="center" valign="center" backgroundColor="#166534" foregroundColor="#ffffff" />
        <widget name="key_yellow" position="976,965" size="430,70" font="Regular;28" halign="center" valign="center" backgroundColor="#854d0e" foregroundColor="#ffffff" />
        <widget name="key_blue" position="1440,965" size="432,70" font="Regular;28" halign="center" valign="center" backgroundColor="#1e40af" foregroundColor="#ffffff" />
    </screen>
    """
    skin_hd = """
    <screen name="SatMasterBlindScanScreen" position="center,center" size="1080,650" title="SatMaster Pro mizou1984 - Blind Scan">
        <widget name="header" position="30,20" size="1020,40" font="Regular;28" foregroundColor="#38bdf8" />
        <widget name="config" position="30,75" size="1020,370" itemHeight="40" scrollbarMode="showOnDemand" />
        <widget name="info_box" position="30,460" size="1020,105" font="Regular;20" foregroundColor="#cbd5e1" />
        <widget name="key_red" position="30,585" size="240,42" font="Regular;21" halign="center" valign="center" backgroundColor="#991b1b" foregroundColor="#ffffff" />
        <widget name="key_green" position="295,585" size="240,42" font="Regular;21" halign="center" valign="center" backgroundColor="#166534" foregroundColor="#ffffff" />
        <widget name="key_yellow" position="560,585" size="240,42" font="Regular;21" halign="center" valign="center" backgroundColor="#854d0e" foregroundColor="#ffffff" />
        <widget name="key_blue" position="825,585" size="225,42" font="Regular;21" halign="center" valign="center" backgroundColor="#1e40af" foregroundColor="#ffffff" />
    </screen>
    """

    def __init__(self, session):
        if get_screen_resolution()[0] < 1600:
            self.skin = self.skin_hd
        Screen.__init__(self, session)
        self["header"] = Label(e2str("SatMaster Pro mizou1984 — " + _("Blind Scan & Transponder Search")))
        self["info_box"] = Label(e2str("Use Left/Right or OK to change options. Press GREEN to Launch Scan."))
        self["key_red"] = Label(e2str(_("Cancel")))
        self["key_green"] = Label(e2str(_("Start Scan")))
        self["key_yellow"] = Label(e2str(_("Create Bouquets")))
        self["key_blue"] = Label(e2str(_("Pick Channels")))

        self._prev_service = None
        self._pending_ai_scan = None
        self.nim_choices = self._discover_dvbs_nims()
        self.cfg_tuner = ConfigSelection(choices=self.nim_choices)
        self.sat_choices = self._discover_satellites(int(self.cfg_tuner.value))
        self.cfg_sat = ConfigSelection(choices=self.sat_choices)
        self.cfg_mode = ConfigSelection(
            default="global_web_fast",
            choices=[
                ("global_web_fast", "Global Live Web Sync + Fast NIT (~1-2 min)"),
                ("tp_nit", "Fast NIT Transponder Scan (~1-2 min)"),
                ("ai_smart", "AI & Web Discovery + Prompt New TPs"),
                ("feeds_hunter", "Live Feeds Hunter (Low/High SR · BISS · 4:2:2)"),
                ("blind_sweep", "Smart Gap Blind Sweep (Skip Known TPs, ~3-5 min)"),
            ],
        )
        self.cfg_start = ConfigInteger(default=10700, limits=(3400, 12750))
        self.cfg_end = ConfigInteger(default=12750, limits=(3400, 12750))
        self.cfg_step = ConfigSelection(
            default="8",
            choices=[
                ("8", "8 MHz (Fast Full Band)"),
                ("10", "10 MHz (Quick Wide Band)"),
                ("6", "6 MHz (Medium Sub-Band)"),
                ("3", "3 MHz (Narrow Sub-Band <=400 MHz)"),
                ("2", "2 MHz (Ultra Fine Sub-Band <=400 MHz)"),
            ],
        )
        self.cfg_pol = ConfigSelection(default="HV", choices=[("HV", "H + V"), ("H", "Horizontal (H)"), ("V", "Vertical (V)")])
        self.cfg_fta = ConfigYesNo(default=config.plugins.satmasterpro.fta_only.value)
        self.cfg_nit = ConfigYesNo(default=True)
        self.cfg_clear = ConfigYesNo(default=False)
        self.cfg_prompt_fav = ConfigYesNo(default=True)
        self.cfg_smart_dedup = ConfigYesNo(default=config.plugins.satmasterpro.smart_dedup.value)
        self.cfg_zero_junk = ConfigYesNo(default=config.plugins.satmasterpro.zero_junk.value)

        self.list = []
        ConfigListScreen.__init__(self, self.list, session=session, on_change=self._on_config_changed)
        self._build_rows()

        self["actions"] = ActionMap(
            ["OkCancelActions", "ColorActions"],
            {
                "cancel": self.close,
                "red": self.close,
                "green": self.run_hardware_scan,
                "ok": self._on_ok_pressed,
                "yellow": self.open_bouquet_builder,
                "blue": self.open_channel_picker,
            },
            -1,
        )

    def _on_ok_pressed(self):
        if hasattr(self, "keyOK"):
            try:
                self.keyOK()
                return
            except Exception:
                pass
        self.run_hardware_scan()

    def _discover_dvbs_nims(self):
        configured = []
        fallback = []
        try:
            from Components.NimManager import nimmanager
            for idx in nimmanager.getNimListOfType("DVB-S"):
                nim = nimmanager.nim_slots[idx]
                sats = []
                try:
                    sats = nimmanager.getSatListForNim(idx) or []
                except Exception:
                    sats = []
                mode_val = ""
                try:
                    mode_val = str(nim.config.configMode.value)
                except Exception:
                    mode_val = ""
                if mode_val == "nothing":
                    continue
                entry = (
                    str(idx),
                    e2str("Tuner {0}: {1} ({2} sats)".format(nim.slot_name, nim.description, len(sats))),
                )
                if sats:
                    configured.append(entry)
                else:
                    fallback.append(entry)
        except Exception:
            pass
        choices = configured or fallback
        if not choices:
            choices.append(("0", "Tuner A (Check Tuner Config)"))
        return choices

    def _format_orb_label(self, orb):
        if orb > 1800:
            deg = (3600 - orb) / 10.0
            hem = "W"
        elif orb < 0:
            deg = abs(orb) / 10.0
            hem = "W"
        else:
            deg = orb / 10.0
            hem = "E"
        return "{0:.1f}{1}".format(deg, hem)

    def _discover_satellites(self, nim_idx):
        choices = []
        seen_norms = set()

        def _add_sat_choice(orb_val, label_text):
            norm = normalize_orb_pos(int(orb_val))
            if norm in seen_norms:
                return
            seen_norms.add(norm)
            choices.append((str(int(orb_val)), e2str(label_text)))

        try:
            from Components.NimManager import nimmanager
            for sat in (nimmanager.getSatListForNim(nim_idx) or []):
                orb = int(sat[0])
                _add_sat_choice(orb, "{0} ({1}) [Tuner]".format(sat[1], self._format_orb_label(orb)))
            for other_idx in nimmanager.getNimListOfType("DVB-S"):
                if int(other_idx) == int(nim_idx):
                    continue
                for sat in (nimmanager.getSatListForNim(other_idx) or []):
                    orb = int(sat[0])
                    _add_sat_choice(orb, "{0} ({1})".format(sat[1], self._format_orb_label(orb)))
        except Exception:
            pass

        try:
            for s in SatelliteManager().load_satellites():
                orb = int(s["position"])
                _add_sat_choice(orb, "{0} ({1})".format(s["name"], self._format_orb_label(orb)))
        except Exception:
            pass

        for orb_pos, sat_name in sorted(BUILTIN_SATELLITE_CATALOG_NAMES.items()):
            _add_sat_choice(orb_pos, sat_name)

        if not choices:
            choices.append(("-70", "Nilesat 7.0W"))
        return choices

    def _on_config_changed(self):
        current = self["config"].getCurrent()
        if current and current[1] == self.cfg_tuner:
            self.sat_choices = self._discover_satellites(int(self.cfg_tuner.value))
            self.cfg_sat.setChoices(self.sat_choices)
            self._build_rows()

    def _build_rows(self):
        self.list = [
            getConfigListEntry(e2str(_("Tuner")), self.cfg_tuner),
            getConfigListEntry(e2str(_("Satellite")), self.cfg_sat),
            getConfigListEntry(e2str(_("Scan Mode")), self.cfg_mode),
            getConfigListEntry(e2str(_("Start Frequency (MHz)")), self.cfg_start),
            getConfigListEntry(e2str(_("End Frequency (MHz)")), self.cfg_end),
            getConfigListEntry(e2str(_("Step (MHz)")), self.cfg_step),
            getConfigListEntry(e2str(_("Polarization")), self.cfg_pol),
            getConfigListEntry(e2str(_("FTA Only (Free Channels)")), self.cfg_fta),
            getConfigListEntry(e2str(_("Network Search (NIT)")), self.cfg_nit),
            getConfigListEntry(e2str(_("Clear Before Scan")), self.cfg_clear),
            getConfigListEntry(e2str(_("Prompt Favorites After Scan")), self.cfg_prompt_fav),
            getConfigListEntry(e2str(_("Smart Deduplication (Keep Best HD/SNR)")), self.cfg_smart_dedup),
            getConfigListEntry(e2str(_("Zero-Junk Filter (Skip Data/Test/Closed CA)")), self.cfg_zero_junk),
        ]
        self["config"].list = self.list
        self["config"].setList(self.list)

    def _launch_service_scan(self, tlist, slot, flags):
        from Screens.ServiceScan import ServiceScan
        if not tlist:
            self.session.open(MessageBox, e2str("No transponders in selected range."), MessageBox.TYPE_ERROR)
            return
        try:
            BouquetManager().snapshot_services()
        except Exception:
            pass
        prev_svc = None
        try:
            if hasattr(self.session.nav, "getCurrentlyPlayingServiceOrGroup"):
                prev_svc = self.session.nav.getCurrentlyPlayingServiceOrGroup()
            elif hasattr(self.session.nav, "getCurrentlyPlayingServiceReference"):
                prev_svc = self.session.nav.getCurrentlyPlayingServiceReference()
        except Exception:
            prev_svc = None
        self._prev_service = prev_svc
        try:
            # Required by EGAMI / OpenPLi / OpenATV Screens.ServiceScan.keySave() on exit
            self.session.postScanService = prev_svc
        except Exception:
            pass
        try:
            self.session.nav.stopService()
        except Exception:
            pass
        self.session.openWithCallback(
            self.on_scan_finished,
            ServiceScan,
            [{"transponders": tlist, "feid": slot, "flags": flags}],
        )

    def _run_ai_smart_discovery(self, slot, orb_pos, flags):
        sat_name = "Satellite"
        for k, v in self.sat_choices:
            if str(k) == str(orb_pos):
                sat_name = v
                break

        updater = TransponderAIUpdater(feed_url=config.plugins.satmasterpro.ai_feed_url.value)
        result = updater.check_and_update_satellite(orb_pos=orb_pos, sat_name=sat_name, force=True, auto_save=True)
        added = result.get("added", [])
        if added:
            preview = ", ".join(["{0} {1} {2}".format(tp["frequency"], tp["pol_label"], tp["symbol_rate"]) for tp in added[:3]])
            self._pending_ai_scan = {"slot": slot, "orb_pos": orb_pos, "added": added, "flags": flags}
            self["info_box"].setText(e2str("AI added {0} new transponder(s): {1}".format(len(added), preview)))
            msg = (
                "New modern transponder(s) discovered by AI on {0}:\n"
                "{1}\n\n"
                "Added automatically to satellites.xml. Do you want to scan these new frequencies now?\n"
                "(No = run full satellite NIT scan)"
            ).format(result.get("satellite_name", sat_name), preview)
            self.session.openWithCallback(self._on_ai_scan_prompt, MessageBox, e2str(msg), MessageBox.TYPE_YESNO)
            return True
        return False

    def _on_ai_scan_prompt(self, scan_new_only):
        pending = self._pending_ai_scan
        self._pending_ai_scan = None
        if not pending:
            return
        if scan_new_only:
            updater = TransponderAIUpdater()
            tlist = updater.build_tlist_for_transponders(pending["orb_pos"], pending["added"])
            self._launch_service_scan(tlist, pending["slot"], pending["flags"])
        else:
            self._execute_standard_scan(pending["slot"], pending["orb_pos"], expand_blind=False)

    def run_hardware_scan(self):
        if config.plugins.satmasterpro.backup_before_scan.value:
            try:
                BackupRestoreManager().create_backup(label="prescan")
            except Exception:
                pass

        slot = int(self.cfg_tuner.value)
        orb_pos = int(self.cfg_sat.value)

        if self.cfg_mode.value == "ai_smart":
            cfg = BlindScanConfig(
                orbital_pos=orb_pos,
                fta_only=bool(self.cfg_fta.value),
                clear_before_scan=bool(self.cfg_clear.value),
                network_search=bool(self.cfg_nit.value),
            )
            flags = BlindScanEngine(cfg).build_enigma2_scan_flags()
            if self._run_ai_smart_discovery(slot, orb_pos, flags):
                return

        self._execute_standard_scan(
            slot,
            orb_pos,
            expand_blind=(self.cfg_mode.value == "blind_sweep"),
            feeds_mode=(self.cfg_mode.value == "feeds_hunter"),
            sync_global=(self.cfg_mode.value == "global_web_fast"),
        )

    def _execute_standard_scan(self, slot, orb_pos, expand_blind=False, feeds_mode=False, sync_global=False):
        pols = ("H", "V") if self.cfg_pol.value == "HV" else (self.cfg_pol.value,)
        cfg = BlindScanConfig(
            orbital_pos=orb_pos,
            freq_start=int(self.cfg_start.value),
            freq_end=int(self.cfg_end.value),
            step_mhz=int(self.cfg_step.value),
            polarizations=pols,
            fta_only=bool(self.cfg_fta.value),
            clear_before_scan=bool(self.cfg_clear.value),
            network_search=bool(self.cfg_nit.value),
        )
        engine = BlindScanEngine(cfg)

        sat_name = "Satellite"
        for k, v in self.sat_choices:
            if str(k) == str(orb_pos):
                sat_name = v
                break

        updater = TransponderAIUpdater(feed_url=config.plugins.satmasterpro.ai_feed_url.value)
        sync_added = 0
        sync_source = "local"
        if sync_global:
            try:
                self["info_box"].setText(e2str("Syncing live transponders from Global Sites (KingOfSat / OE-Alliance / OpenPLi)..."))
                sync_res = updater.check_and_update_satellite(
                    orb_pos=orb_pos,
                    sat_name=sat_name,
                    force=True,
                    auto_save=True,
                    allow_web=True,
                )
                sync_added = len(sync_res.get("added", []))
                sync_source = sync_res.get("source", "global-web")
            except Exception:
                pass

        nim_tps = []
        try:
            from Components.NimManager import nimmanager
            nim_tps = list(nimmanager.getTransponders(orb_pos) or [])
            alt_orb = (orb_pos - 3600) if orb_pos > 1800 else (3600 + orb_pos if orb_pos < 0 else orb_pos)
            if alt_orb != orb_pos:
                nim_tps.extend(list(nimmanager.getTransponders(alt_orb) or []))
        except Exception:
            nim_tps = []

        # Merge satellites.xml FIRST (exact DVB-S/S2 params), then Global Web / AI candidates so every TP locks
        extra_tps = []
        try:
            sats = SatelliteManager().load_satellites()
            sat_entry = updater._find_satellite_entry(sats, orb_pos)
            if sat_entry and sat_entry.get("transponders"):
                extra_tps.extend(sat_entry.get("transponders", []))
            ai_cands, cand_src = updater.fetch_ai_candidates(orb_pos=orb_pos, sat_name=sat_name, force=False, allow_web=True)
            if ai_cands:
                extra_tps.extend(ai_cands)
                if cand_src:
                    sync_source = cand_src
            elif not extra_tps:
                extra_tps.extend(updater.get_satellite_transponders(orb_pos))
        except Exception:
            pass

        # Automatically widen lower bound if all known transponders on this satellite are C-Band (< 6000 MHz)
        try:
            if int(self.cfg_start.value) == 10700 and int(self.cfg_end.value) == 12750:
                freqs_check = [int(t[0]) // 1000 for t in nim_tps if len(t) > 0]
                freqs_check.extend([int(t.get("frequency", 0)) for t in extra_tps if t.get("frequency")])
                if freqs_check and max(freqs_check) < 6000:
                    engine.config.freq_start = 3400
        except Exception:
            pass

        try:
            if feeds_mode:
                tlist = engine.build_feeds_hunter_tlist(nim_tps=nim_tps)
                eta_msg = "Feeds Hunter: {0} feed steps prepared.".format(len(tlist))
            else:
                tlist = engine.build_enigma2_tlist(
                    nim_tps=nim_tps,
                    expand_blind=expand_blind,
                    use_native_initial=True,
                    extra_tps=extra_tps,
                    accurate_probe=False,
                    use_auto_fec=True,
                )
                eta_label = "~3-5 min" if expand_blind else "~1-2 min"
                eta_msg = "Ready: {0} active TPs ({1}, +{2} new from {3}) · Est: {4}".format(
                    len(tlist), sat_name, sync_added, sync_source, eta_label
                )
            self["info_box"].setText(e2str(eta_msg))
            flags = engine.build_enigma2_scan_flags()
            self._launch_service_scan(tlist, slot, flags)
        except Exception as err:
            self.session.open(MessageBox, e2str("Hardware scan error: {0}".format(err)), MessageBox.TYPE_ERROR)

    def on_scan_finished(self, answer=None):
        try:
            if hasattr(self.session, "postScanService"):
                delattr(self.session, "postScanService")
        except Exception:
            pass
        if self._prev_service is not None:
            try:
                cur = None
                if hasattr(self.session.nav, "getCurrentlyPlayingServiceOrGroup"):
                    cur = self.session.nav.getCurrentlyPlayingServiceOrGroup()
                elif hasattr(self.session.nav, "getCurrentlyPlayingServiceReference"):
                    cur = self.session.nav.getCurrentlyPlayingServiceReference()
                if not cur:
                    self.session.nav.playService(self._prev_service)
            except Exception:
                pass
            self._prev_service = None
        bm = BouquetManager()
        summary = None
        try:
            summary = bm.auto_organize_all_bouquets(
                sort_mode=config.plugins.satmasterpro.sort_mode.value,
                zero_junk=bool(self.cfg_zero_junk.value),
                smart_dedup=bool(self.cfg_smart_dedup.value),
                keep_dup_backup=bool(config.plugins.satmasterpro.keep_dup_backup.value),
                per_satellite=bool(config.plugins.satmasterpro.bouquets_per_sat.value),
            )
        except Exception:
            bm.reload_enigma2_db()

        if summary:
            info_txt = "Kept {0} CH ({1} sats) | New: {2} | Feeds: {3} | Filtered: {4} junk, {5} dup".format(
                summary["total_kept"],
                summary.get("satellites_count", 0),
                len(summary["new_finds"]),
                len(summary["feeds"]),
                summary["junk_removed"],
                summary["dup_removed"],
            )
            self["info_box"].setText(e2str(info_txt))

        if self.cfg_prompt_fav.value:
            prompt_msg = _("Scan finished! Open Interactive Favorites Builder now?")
            if summary and summary.get("new_finds"):
                prompt_msg = "New Finds: {0} new/moved channels added to ★ New Finds! Open Favorites Builder now?".format(len(summary["new_finds"]))
            self.session.openWithCallback(
                self._maybe_open_bouquets,
                MessageBox,
                e2str(prompt_msg),
                MessageBox.TYPE_YESNO,
            )

    def _maybe_open_bouquets(self, confirmed):
        if confirmed:
            self.open_bouquet_builder()

    def open_bouquet_builder(self):
        self.session.open(SatMasterBouquetBuilderScreen)

    def open_channel_picker(self):
        self.session.open(SatMasterChannelPickerScreen)


# ---------------------------------------------------------------------------
# 1B. LIVE FEEDS HUNTER & BISS / TANDBERG / 4:2:2 RADAR SCREEN (FULL HD)
# ---------------------------------------------------------------------------
class SatMasterFeedsHunterScreen(Screen):
    skin = """
    <screen name="SatMasterFeedsHunterScreen" position="0,0" size="1920,1080" flags="wfNoBorder" backgroundColor="#070b14" title="SatMaster Pro mizou1984 - Live Feeds Hunter">
        <eLabel position="0,0" size="1920,125" backgroundColor="#0f172a" zPosition="-1" />
        <ePixmap pixmap="/usr/lib/enigma2/python/Plugins/Extensions/SatMasterPro/plugin.png" position="48,18" size="180,90" alphatest="blend" />
        <widget name="header" position="255,26" size="1600,48" font="Regular;38" foregroundColor="#38bdf8" backgroundColor="#0f172a" transparent="1" />
        <widget name="summary" position="255,76" size="1600,34" font="Regular;24" foregroundColor="#fbbf24" backgroundColor="#0f172a" transparent="1" />
        <eLabel position="48,155" size="1824,775" backgroundColor="#0f172a" zPosition="-1" />
        <widget name="menu" position="75,180" size="1770,725" font="Regular;28" itemHeight="58" scrollbarMode="showOnDemand" backgroundColor="#0f172a" />
        <widget name="key_red" position="48,965" size="430,70" font="Regular;28" halign="center" valign="center" backgroundColor="#991b1b" foregroundColor="#ffffff" />
        <widget name="key_green" position="512,965" size="430,70" font="Regular;28" halign="center" valign="center" backgroundColor="#166534" foregroundColor="#ffffff" />
        <widget name="key_yellow" position="976,965" size="430,70" font="Regular;28" halign="center" valign="center" backgroundColor="#854d0e" foregroundColor="#ffffff" />
        <widget name="key_blue" position="1440,965" size="432,70" font="Regular;28" halign="center" valign="center" backgroundColor="#1e40af" foregroundColor="#ffffff" />
    </screen>
    """
    skin_hd = """
    <screen name="SatMasterFeedsHunterScreen" position="center,center" size="1080,650" title="SatMaster Pro mizou1984 - Live Feeds Hunter">
        <widget name="header" position="30,20" size="1020,40" font="Regular;28" foregroundColor="#38bdf8" />
        <widget name="summary" position="30,66" size="1020,30" font="Regular;20" foregroundColor="#fbbf24" />
        <widget name="menu" position="30,108" size="1020,445" font="Regular;21" itemHeight="42" scrollbarMode="showOnDemand" />
        <widget name="key_red" position="30,585" size="240,42" font="Regular;21" halign="center" valign="center" backgroundColor="#991b1b" foregroundColor="#ffffff" />
        <widget name="key_green" position="295,585" size="240,42" font="Regular;21" halign="center" valign="center" backgroundColor="#166534" foregroundColor="#ffffff" />
        <widget name="key_yellow" position="560,585" size="240,42" font="Regular;21" halign="center" valign="center" backgroundColor="#854d0e" foregroundColor="#ffffff" />
        <widget name="key_blue" position="825,585" size="225,42" font="Regular;21" halign="center" valign="center" backgroundColor="#1e40af" foregroundColor="#ffffff" />
    </screen>
    """

    def __init__(self, session):
        if get_screen_resolution()[0] < 1600:
            self.skin = self.skin_hd
        Screen.__init__(self, session)
        self.bm = BouquetManager()
        self["header"] = Label(e2str("SatMaster Pro mizou1984 — " + _("Live Feeds Hunter & BISS Radar")))
        self["summary"] = Label("")
        self["menu"] = MenuList([])
        self["key_red"] = Label(e2str(_("Exit")))
        self["key_green"] = Label(e2str("Save Feeds Bouquet"))
        self["key_yellow"] = Label(e2str("Scan Feeds Mode"))
        self["key_blue"] = Label(e2str("Refresh"))
        self.feeds = []
        self._load_feeds()
        self["actions"] = ActionMap(
            ["OkCancelActions", "ColorActions"],
            {
                "cancel": self.close,
                "red": self.close,
                "green": self.save_feeds_bouquet,
                "yellow": self.open_feeds_scanner,
                "blue": self._load_feeds,
                "ok": self.inspect_selected,
            },
            -1,
        )

    def _load_feeds(self):
        all_svcs = self.bm.parse_lamedb_services_list(limit=6000)
        self.feeds = [s for s in all_svcs if s.get("is_feed") or s.get("category") == "Feeds"]
        rows = []
        for f in self.feeds:
            rows.append(
                e2str(
                    "[{0}] {1}  |  {2} {3}  |  {4:.1f} Mbps".format(
                        f.get("caid_label", "FTA"),
                        f.get("name", "Feed"),
                        f.get("resolution", "HD"),
                        f.get("chroma", "4:2:2"),
                        float(f.get("bitrate_mbps", 18.0)),
                    )
                )
            )
        if not rows:
            rows.append(e2str("No BISS (2600), Tandberg (1010) or DSNG Feeds found in lamedb yet. Press YELLOW to run Feeds Hunter scan!"))
        self["menu"].setList(rows)
        biss_cnt = len([f for f in self.feeds if f.get("is_biss")])
        self["summary"].setText(
            e2str("Detected {0} Live Feed(s) ({1} BISS 2600) in lamedb · Press OK for details".format(len(self.feeds), biss_cnt))
        )

    def inspect_selected(self):
        idx = self["menu"].getSelectionIndex()
        if 0 <= idx < len(self.feeds):
            f = self.feeds[idx]
            msg = (
                "Feed: {0}\nProvider: {1}\nEncryption / CAID: {2}\n"
                "Format: {3} {4}\nEst. Bitrate: {5:.1f} Mbps\n"
                "SID: {6} | TSID: {7}"
            ).format(
                f.get("name"),
                f.get("provider") or "DSNG",
                f.get("caid_label", "FTA"),
                f.get("resolution", "HD"),
                f.get("chroma", "4:2:2"),
                float(f.get("bitrate_mbps", 18.0)),
                f.get("sid"),
                f.get("tsid"),
            )
            self.session.open(MessageBox, e2str(msg), MessageBox.TYPE_INFO)

    def save_feeds_bouquet(self):
        if not self.feeds:
            self.session.open(MessageBox, e2str("No feeds to save yet. Press YELLOW to scan for live feeds."), MessageBox.TYPE_INFO)
            return
        fn = "userbouquet.satmaster_feeds.tv"
        self.bm.write_user_bouquet(fn, "⚡ Live Feeds & BISS (SatMaster)", self.feeds)
        self.bm.register_in_bouquets_tv([fn])
        self.bm.reload_enigma2_db()
        self.session.open(MessageBox, e2str("Saved {0} feeds into ⚡ Live Feeds & BISS bouquet!".format(len(self.feeds))), MessageBox.TYPE_INFO)

    def open_feeds_scanner(self):
        scr = self.session.open(SatMasterBlindScanScreen)
        try:
            scr.cfg_mode.value = "feeds_hunter"
        except Exception:
            pass


# ---------------------------------------------------------------------------
# 2. INTERACTIVE FAVORITE BOUQUETS BUILDER SCREEN (FULL HD 1920x1080)
# ---------------------------------------------------------------------------
class SatMasterBouquetBuilderScreen(Screen):
    skin = """
    <screen name="SatMasterBouquetBuilderScreen" position="0,0" size="1920,1080" flags="wfNoBorder" backgroundColor="#070b14" title="SatMaster Pro mizou1984 - Favorite Bouquets">
        <eLabel position="0,0" size="1920,125" backgroundColor="#0f172a" zPosition="-1" />
        <ePixmap pixmap="/usr/lib/enigma2/python/Plugins/Extensions/SatMasterPro/plugin.png" position="48,18" size="180,90" alphatest="blend" />
        <widget name="header" position="255,26" size="1600,48" font="Regular;38" foregroundColor="#38bdf8" backgroundColor="#0f172a" transparent="1" />
        <widget name="summary" position="255,76" size="1600,34" font="Regular;24" foregroundColor="#94a3b8" backgroundColor="#0f172a" transparent="1" />
        <eLabel position="48,155" size="1140,775" backgroundColor="#0f172a" zPosition="-1" />
        <widget name="menu" position="75,180" size="1086,725" font="Regular;30" itemHeight="60" scrollbarMode="showOnDemand" backgroundColor="#0f172a" />
        <eLabel position="1220,155" size="652,775" backgroundColor="#111827" zPosition="-1" />
        <widget name="details" position="1255,190" size="582,700" font="Regular;28" foregroundColor="#cbd5e1" backgroundColor="#111827" transparent="1" />
        <widget name="key_red" position="48,965" size="430,70" font="Regular;28" halign="center" valign="center" backgroundColor="#991b1b" foregroundColor="#ffffff" />
        <widget name="key_green" position="512,965" size="430,70" font="Regular;28" halign="center" valign="center" backgroundColor="#166534" foregroundColor="#ffffff" />
        <widget name="key_yellow" position="976,965" size="430,70" font="Regular;28" halign="center" valign="center" backgroundColor="#854d0e" foregroundColor="#ffffff" />
        <widget name="key_blue" position="1440,965" size="432,70" font="Regular;28" halign="center" valign="center" backgroundColor="#1e40af" foregroundColor="#ffffff" />
    </screen>
    """
    skin_hd = """
    <screen name="SatMasterBouquetBuilderScreen" position="center,center" size="1080,650" title="SatMaster Pro mizou1984 - Favorite Bouquets">
        <widget name="header" position="30,20" size="1020,40" font="Regular;28" foregroundColor="#38bdf8" />
        <widget name="summary" position="30,68" size="1020,35" font="Regular;21" foregroundColor="#94a3b8" />
        <widget name="menu" position="30,115" size="650,435" font="Regular;23" itemHeight="44" scrollbarMode="showOnDemand" />
        <widget name="details" position="705,115" size="345,435" font="Regular;20" foregroundColor="#cbd5e1" />
        <widget name="key_red" position="30,585" size="240,42" font="Regular;21" halign="center" valign="center" backgroundColor="#991b1b" foregroundColor="#ffffff" />
        <widget name="key_green" position="295,585" size="240,42" font="Regular;21" halign="center" valign="center" backgroundColor="#166534" foregroundColor="#ffffff" />
        <widget name="key_yellow" position="560,585" size="240,42" font="Regular;21" halign="center" valign="center" backgroundColor="#854d0e" foregroundColor="#ffffff" />
        <widget name="key_blue" position="825,585" size="225,42" font="Regular;21" halign="center" valign="center" backgroundColor="#1e40af" foregroundColor="#ffffff" />
    </screen>
    """

    def __init__(self, session):
        if get_screen_resolution()[0] < 1600:
            self.skin = self.skin_hd
        Screen.__init__(self, session)
        self.bm = BouquetManager()
        raw_svcs = self.bm.parse_lamedb_services_list(limit=4000)
        if config.plugins.satmasterpro.zero_junk.value:
            raw_svcs, _junk_cnt = self.bm.filter_junk_services(raw_svcs)
        if config.plugins.satmasterpro.smart_dedup.value:
            raw_svcs, _dup_cnt = self.bm.smart_deduplicate_channels(raw_svcs)
        self.services = self.bm.sort_channels(
            raw_svcs,
            mode=config.plugins.satmasterpro.sort_mode.value,
        )

        self.per_sat_mode = bool(config.plugins.satmasterpro.bouquets_per_sat.value)
        self.categories = [
            ("PER_SAT", "★ Per-Satellite Favorites Mode (Each Satellite Own Bouquets)", self.per_sat_mode),
            ("Feeds", "⚡ Live Feeds & BISS (2600 / 4:2:2)", True),
            ("4K_HD", "SatMaster mizou1984 4K & HD", False),
            ("Sports", "SatMaster Sports (SSC / beIN / Alkass)", True),
            ("Movies", "SatMaster Movies & Cinema", True),
            ("News", "SatMaster World News", True),
            ("Documentary", "SatMaster Documentaries", True),
            ("Kids", "SatMaster Kids & Family", True),
            ("Religious", "SatMaster Quran & Religious", True),
            ("Arabic", "SatMaster Arabic Channels", False),
            ("FTA", "SatMaster Free-To-Air (FTA)", False),
        ]

        sats_detected = sorted(set(s.get("sat_label", "Satellite") for s in self.services))
        self["header"] = Label(e2str("SatMaster Pro mizou1984 — " + _("Channel Organizer & Favorites Picker")))
        self["summary"] = Label(
            e2str("Loaded {0} services across {1} satellite(s) ({2}). Press OK to toggle, Green to build.".format(
                len(self.services), len(sats_detected), ", ".join(sats_detected[:4]) or "lamedb"
            ))
        )
        self["menu"] = MenuList([])
        self["details"] = Label(e2str(
            "Per-Satellite Mode ON: builds dedicated favorite bouquets for EACH satellite separately ({0}). Toggle row 1 to switch modes or press Blue to pick individual channels.".format(
                ", ".join(sats_detected[:5]) or "All Satellites"
            )
        ))
        self["key_red"] = Label(e2str(_("Cancel")))
        self["key_green"] = Label(e2str(_("Create Bouquets")))
        self["key_yellow"] = Label(e2str("Custom Name"))
        self["key_blue"] = Label(e2str(_("Pick Channels")))

        self._refresh_list()
        self["actions"] = ActionMap(
            ["OkCancelActions", "ColorActions"],
            {
                "ok": self.toggle_selected,
                "cancel": self.close,
                "red": self.close,
                "green": self.generate_selected_bouquets,
                "yellow": self.prompt_custom_bouquet,
                "blue": self.open_manual_picker,
            },
            -1,
        )

    def _refresh_list(self):
        grouped = self.bm.group_into_auto_bouquets(self.services, [c[0] for c in self.categories if c[0] != "PER_SAT"])
        sats_cnt = len(set(s.get("sat_label", "Sat") for s in self.services))
        labels = []
        for key, label, enabled in self.categories:
            mark = "[X]" if enabled else "[ ]"
            if key == "PER_SAT":
                labels.append(e2str("{0} {1}  ({2} sats)".format(mark, label, sats_cnt)))
            else:
                cnt = len(grouped.get(key, []))
                labels.append(e2str("{0} {1}  ({2} ch)".format(mark, label, cnt)))
        self["menu"].setList(labels)

    def toggle_selected(self):
        idx = self["menu"].getSelectionIndex()
        if 0 <= idx < len(self.categories):
            key, label, enabled = self.categories[idx]
            new_state = not enabled
            self.categories[idx] = (key, label, new_state)
            if key == "PER_SAT":
                self.per_sat_mode = new_state
            self._refresh_list()

    def generate_selected_bouquets(self):
        if not self.services:
            self.session.open(MessageBox, e2str("No services found in /etc/enigma2/lamedb yet. Run a channel scan first."), MessageBox.TYPE_INFO)
            return
        selected_keys = [c[0] for c in self.categories if c[2] and c[0] != "PER_SAT"]
        written = []
        if self.per_sat_mode:
            feeds = [s for s in self.services if s.get("is_feed") or s.get("category") == "Feeds"]
            if "Feeds" in selected_keys and feeds:
                fn_feeds = "userbouquet.satmaster_feeds.tv"
                self.bm.write_user_bouquet(fn_feeds, "⚡ Live Feeds & BISS (SatMaster)", feeds)
                written.append(fn_feeds)
            sat_cats = [k for k in selected_keys if k not in ("Feeds", "4K_HD", "Arabic", "FTA")]
            per_sat_entries = self.bm.group_bouquets_per_satellite(
                self.services,
                requested_categories=sat_cats or ["Sports", "Movies", "News", "Kids"],
                include_all_per_sat=True,
            )
            for entry in per_sat_entries:
                self.bm.write_user_bouquet(entry["filename"], entry["display_name"], entry["channels"])
                written.append(entry["filename"])
        else:
            grouped = self.bm.group_into_auto_bouquets(self.services, selected_keys)
            for key, label, enabled in self.categories:
                if not enabled or key == "PER_SAT":
                    continue
                chans = grouped.get(key, [])
                if not chans:
                    continue
                fn = "userbouquet.satmaster_{0}.tv".format(key.lower())
                self.bm.write_user_bouquet(fn, label, chans)
                written.append(fn)

        if written:
            self.bm.register_in_bouquets_tv(written)
            self.bm.reload_enigma2_db()
            self.session.open(
                MessageBox,
                e2str("Created and reloaded {0} Favorite Bouquets in Enigma2! Press FAV on your remote to view them.".format(len(written))),
                MessageBox.TYPE_INFO,
            )
        else:
            self.session.open(MessageBox, e2str("No matching channels found for the selected bouquets."), MessageBox.TYPE_INFO)

    def prompt_custom_bouquet(self):
        self.session.openWithCallback(
            self._create_custom_bouquet_by_name,
            VirtualKeyBoard,
            title=e2str("Enter Custom Favorite Bouquet Name"),
            text=e2str("mizou1984 Favorites"),
        )

    def _create_custom_bouquet_by_name(self, name):
        if not name:
            return
        self.session.open(SatMasterChannelPickerScreen, custom_bouquet_name=name)

    def open_manual_picker(self):
        self.session.open(SatMasterChannelPickerScreen, custom_bouquet_name="mizou1984 Custom Favorites")


# ---------------------------------------------------------------------------
# 3. MANUAL CHANNEL SEARCH & FAVORITES PICKER SCREEN (FULL HD 1920x1080)
# ---------------------------------------------------------------------------
class SatMasterChannelPickerScreen(Screen):
    skin = """
    <screen name="SatMasterChannelPickerScreen" position="0,0" size="1920,1080" flags="wfNoBorder" backgroundColor="#070b14" title="SatMaster Pro mizou1984 - Pick Favorite Channels">
        <eLabel position="0,0" size="1920,125" backgroundColor="#0f172a" zPosition="-1" />
        <ePixmap pixmap="/usr/lib/enigma2/python/Plugins/Extensions/SatMasterPro/plugin.png" position="48,18" size="180,90" alphatest="blend" />
        <widget name="header" position="255,34" size="1580,55" font="Regular;38" foregroundColor="#38bdf8" backgroundColor="#0f172a" transparent="1" />
        <eLabel position="48,155" size="1824,775" backgroundColor="#0f172a" zPosition="-1" />
        <widget name="menu" position="75,180" size="1770,725" font="Regular;30" itemHeight="56" scrollbarMode="showOnDemand" backgroundColor="#0f172a" />
        <widget name="key_red" position="48,965" size="430,70" font="Regular;28" halign="center" valign="center" backgroundColor="#991b1b" foregroundColor="#ffffff" />
        <widget name="key_green" position="512,965" size="430,70" font="Regular;28" halign="center" valign="center" backgroundColor="#166534" foregroundColor="#ffffff" />
        <widget name="key_yellow" position="976,965" size="430,70" font="Regular;28" halign="center" valign="center" backgroundColor="#854d0e" foregroundColor="#ffffff" />
        <widget name="key_blue" position="1440,965" size="432,70" font="Regular;28" halign="center" valign="center" backgroundColor="#1e40af" foregroundColor="#ffffff" />
    </screen>
    """
    skin_hd = """
    <screen name="SatMasterChannelPickerScreen" position="center,center" size="1080,650" title="SatMaster Pro mizou1984 - Pick Favorite Channels">
        <widget name="header" position="30,20" size="1020,40" font="Regular;28" foregroundColor="#38bdf8" />
        <widget name="menu" position="30,75" size="1020,480" font="Regular;22" itemHeight="42" scrollbarMode="showOnDemand" />
        <widget name="key_red" position="30,585" size="240,42" font="Regular;21" halign="center" valign="center" backgroundColor="#991b1b" foregroundColor="#ffffff" />
        <widget name="key_green" position="295,585" size="240,42" font="Regular;21" halign="center" valign="center" backgroundColor="#166534" foregroundColor="#ffffff" />
        <widget name="key_yellow" position="560,585" size="240,42" font="Regular;21" halign="center" valign="center" backgroundColor="#854d0e" foregroundColor="#ffffff" />
        <widget name="key_blue" position="825,585" size="225,42" font="Regular;21" halign="center" valign="center" backgroundColor="#1e40af" foregroundColor="#ffffff" />
    </screen>
    """

    def __init__(self, session, custom_bouquet_name="mizou1984 Custom Favorites"):
        if get_screen_resolution()[0] < 1600:
            self.skin = self.skin_hd
        Screen.__init__(self, session)
        self.bm = BouquetManager()
        self.bouquet_name = custom_bouquet_name
        self.all_services = self.bm.sort_channels(
            self.bm.parse_lamedb_services_list(limit=3000),
            mode=config.plugins.satmasterpro.sort_mode.value,
        )
        self.filtered = list(self.all_services)
        self.selected_keys = set()
        self.search_query = ""

        self["header"] = Label(e2str("Pick Channels -> {0} (0 selected)".format(self.bouquet_name)))
        self["menu"] = MenuList([])
        self["key_red"] = Label(e2str(_("Cancel")))
        self["key_green"] = Label(e2str(_("Save")))
        self["key_yellow"] = Label(e2str("Filter HD/FTA"))
        self["key_blue"] = Label(e2str("Search Name"))

        self._filter_mode = 0
        self._refresh()

        self["actions"] = ActionMap(
            ["OkCancelActions", "ColorActions"],
            {
                "ok": self.toggle_channel,
                "cancel": self.close,
                "red": self.close,
                "green": self.save_custom_bouquet,
                "yellow": self.cycle_filter,
                "blue": self.open_search_kb,
            },
            -1,
        )

    def _service_key(self, ch):
        return "{0}:{1}:{2}".format(ch.get("sid"), ch.get("tsid"), ch.get("namespace"))

    def _refresh(self):
        labels = []
        for ch in self.filtered[:800]:
            k = self._service_key(ch)
            star = "[*]" if k in self.selected_keys else "[ ]"
            tag = "FTA" if not ch.get("encrypted") else "CA"
            sat_lbl = ch.get("sat_label", "Sat")
            labels.append(e2str("{0} {1}  [{2} · {3} · {4}]".format(star, ch.get("name"), sat_lbl, ch.get("resolution"), tag)))
        if not labels:
            labels.append(e2str("No channels found. Run a satellite scan first."))
        self["menu"].setList(labels)
        self["header"].setText(e2str("Pick Channels -> {0} ({1} selected)".format(self.bouquet_name, len(self.selected_keys))))

    def toggle_channel(self):
        idx = self["menu"].getSelectionIndex()
        if 0 <= idx < len(self.filtered):
            k = self._service_key(self.filtered[idx])
            if k in self.selected_keys:
                self.selected_keys.remove(k)
            else:
                self.selected_keys.add(k)
            self._refresh()

    def cycle_filter(self):
        sats = sorted(set(c.get("sat_label", "Sat") for c in self.all_services))
        total_modes = 3 + len(sats)
        self._filter_mode = (self._filter_mode + 1) % max(3, total_modes)
        base = self.all_services
        if self._filter_mode == 1:
            base = [c for c in base if c.get("resolution") in ("4K UHD", "Full HD", "HD")]
        elif self._filter_mode == 2:
            base = [c for c in base if not c.get("encrypted")]
        elif self._filter_mode >= 3:
            target_sat = sats[self._filter_mode - 3]
            base = [c for c in base if c.get("sat_label") == target_sat]
        if self.search_query:
            q = self.search_query.lower()
            base = [c for c in base if q in c.get("name", "").lower()]
        self.filtered = base
        self._refresh()

    def open_search_kb(self):
        self.session.openWithCallback(
            self._apply_search,
            VirtualKeyBoard,
            title=e2str("Search Channel Name"),
            text=e2str(self.search_query),
        )

    def _apply_search(self, text):
        self.search_query = text or ""
        q = self.search_query.lower()
        self.filtered = [c for c in self.all_services if not q or q in c.get("name", "").lower()]
        self._refresh()

    def save_custom_bouquet(self):
        chosen = [c for c in self.all_services if self._service_key(c) in self.selected_keys]
        if not chosen:
            self.session.open(MessageBox, e2str("Press OK on channels first to mark them [*] for your bouquet."), MessageBox.TYPE_INFO)
            return
        slug = "".join(ch if ch.isalnum() else "_" for ch in self.bouquet_name.lower()).strip("_") or "custom"
        fn = "userbouquet.satmaster_{0}.tv".format(slug)
        self.bm.write_user_bouquet(fn, self.bouquet_name, chosen)
        self.bm.register_in_bouquets_tv([fn])
        self.bm.reload_enigma2_db()
        self.session.open(
            MessageBox,
            e2str("Saved {0} favorite channels to '{1}' and reloaded Enigma2 bouquets!".format(len(chosen), self.bouquet_name)),
            MessageBox.TYPE_INFO,
        )
        self.close()


# ---------------------------------------------------------------------------
# 4. SATELLITE & TRANSPONDER MANAGER SCREEN (FULL HD 1920x1080)
# ---------------------------------------------------------------------------
class SatMasterSatelliteScreen(Screen):
    skin = """
    <screen name="SatMasterSatelliteScreen" position="0,0" size="1920,1080" flags="wfNoBorder" backgroundColor="#070b14" title="SatMaster Pro mizou1984 - Satellite Manager">
        <eLabel position="0,0" size="1920,125" backgroundColor="#0f172a" zPosition="-1" />
        <ePixmap pixmap="/usr/lib/enigma2/python/Plugins/Extensions/SatMasterPro/plugin.png" position="48,18" size="180,90" alphatest="blend" />
        <widget name="header" position="255,34" size="1580,55" font="Regular;38" foregroundColor="#38bdf8" backgroundColor="#0f172a" transparent="1" />
        <eLabel position="48,155" size="1824,775" backgroundColor="#0f172a" zPosition="-1" />
        <widget name="menu" position="75,180" size="1770,725" font="Regular;30" itemHeight="56" scrollbarMode="showOnDemand" backgroundColor="#0f172a" />
        <widget name="key_red" position="48,965" size="430,70" font="Regular;28" halign="center" valign="center" backgroundColor="#991b1b" foregroundColor="#ffffff" />
        <widget name="key_green" position="512,965" size="430,70" font="Regular;28" halign="center" valign="center" backgroundColor="#166534" foregroundColor="#ffffff" />
        <widget name="key_yellow" position="976,965" size="430,70" font="Regular;28" halign="center" valign="center" backgroundColor="#854d0e" foregroundColor="#ffffff" />
        <widget name="key_blue" position="1440,965" size="432,70" font="Regular;28" halign="center" valign="center" backgroundColor="#1e40af" foregroundColor="#ffffff" />
    </screen>
    """
    skin_hd = """
    <screen name="SatMasterSatelliteScreen" position="center,center" size="1080,650" title="SatMaster Pro mizou1984 - Satellite Manager">
        <widget name="header" position="30,20" size="1020,40" font="Regular;28" foregroundColor="#38bdf8" />
        <widget name="menu" position="30,75" size="1020,480" font="Regular;22" itemHeight="42" scrollbarMode="showOnDemand" />
        <widget name="key_red" position="30,585" size="240,42" font="Regular;21" halign="center" valign="center" backgroundColor="#991b1b" foregroundColor="#ffffff" />
        <widget name="key_green" position="295,585" size="240,42" font="Regular;21" halign="center" valign="center" backgroundColor="#166534" foregroundColor="#ffffff" />
        <widget name="key_yellow" position="560,585" size="240,42" font="Regular;21" halign="center" valign="center" backgroundColor="#854d0e" foregroundColor="#ffffff" />
        <widget name="key_blue" position="825,585" size="225,42" font="Regular;21" halign="center" valign="center" backgroundColor="#1e40af" foregroundColor="#ffffff" />
    </screen>
    """

    def __init__(self, session):
        if get_screen_resolution()[0] < 1600:
            self.skin = self.skin_hd
        Screen.__init__(self, session)
        self.sm = SatelliteManager()
        self.updater = TransponderAIUpdater()
        self.satellites = self.sm.load_satellites()
        if len(self.satellites) < 5:
            try:
                self.updater.sync_all_global_satellites(allow_web=False)
                self.satellites = self.sm.load_satellites()
            except Exception:
                pass
        self._prev_service = None
        self["header"] = Label(e2str("SatMaster Pro mizou1984 — Satellite Manager ({0} satellites)".format(len(self.satellites))))
        self["menu"] = MenuList([])
        self["key_red"] = Label(e2str(_("Exit")))
        self["key_green"] = Label(e2str("Add Transponder"))
        self["key_yellow"] = Label(e2str(_("Sync Global Sats")))
        self["key_blue"] = Label(e2str(_("Scan Sat")))

        self._refresh()
        self["actions"] = ActionMap(
            ["OkCancelActions", "ColorActions"],
            {
                "ok": self.inspect_selected,
                "blue": self.scan_selected_satellite,
                "green": self.open_add_tp,
                "yellow": self.sync_global_catalog,
                "cancel": self.close,
                "red": self.close,
            },
            -1,
        )

    def _refresh(self):
        items = []
        for s in self.satellites:
            orb = int(s.get("position", 0))
            pos_str = "{0:.1f}{1}".format(abs(orb) / 10.0, "W" if orb < 0 else "E")
            items.append(e2str("{0}  [{1}]  ·  {2} transponders".format(s.get("name"), pos_str, len(s.get("transponders", [])))))
        if not items:
            items.append(e2str("Press YELLOW to sync all global satellites into /etc/tuxbox/satellites.xml"))
        self["menu"].setList(items)
        self["header"].setText(e2str("SatMaster Pro mizou1984 — Satellite Manager ({0} satellites)".format(len(self.satellites))))

    def inspect_selected(self):
        idx = self["menu"].getSelectionIndex()
        if 0 <= idx < len(self.satellites):
            sat = self.satellites[idx]
            tps = sat.get("transponders", [])[:15]
            lines = ["{0} ({1} TPs total — Press BLUE to scan):".format(sat["name"], len(sat.get("transponders", [])))]
            for tp in tps:
                pol = "H" if tp["polarization"] == 0 else "V"
                lines.append("  {0} MHz · {1} · SR {2}".format(tp["frequency"], pol, tp["symbol_rate"]))
            self.session.open(MessageBox, e2str("\n".join(lines)), MessageBox.TYPE_INFO)

    def open_add_tp(self):
        idx = self["menu"].getSelectionIndex()
        if 0 <= idx < len(self.satellites):
            self.session.openWithCallback(self._on_tp_added, SatMasterAddTransponderScreen, sat_idx=idx, satellites=self.satellites)

    def _on_tp_added(self, updated=False):
        if updated:
            try:
                self.sm.save_satellites(self.satellites)
            except Exception:
                pass
            self._refresh()

    def sync_global_catalog(self):
        try:
            res = self.updater.sync_all_global_satellites(allow_web=True, force=True)
            self.satellites = self.sm.load_satellites()
            self._refresh()
            self.session.open(
                MessageBox,
                e2str("Synced {0} global satellites (+{1} satellites, +{2} transponders) from {3} into /etc/tuxbox/satellites.xml!".format(
                    res["total_satellites"], res["added_sats"], res["added_tps"], res["source"]
                )),
                MessageBox.TYPE_INFO,
            )
        except Exception as err:
            self.session.open(MessageBox, e2str("Global sync error: {0}".format(err)), MessageBox.TYPE_ERROR)

    def scan_selected_satellite(self):
        idx = self["menu"].getSelectionIndex()
        if idx < 0 or idx >= len(self.satellites):
            return
        sat = self.satellites[idx]
        orb_pos = int(sat.get("position", 0))
        tp_list = self.updater.get_satellite_transponders(orb_pos)
        if not tp_list:
            self.session.open(MessageBox, e2str("No transponders found on {0}. Press YELLOW to sync global TPs first.".format(sat.get("name"))), MessageBox.TYPE_INFO)
            return
        try:
            from Screens.ServiceScan import ServiceScan
            from Components.NimManager import nimmanager
            slot = 0
            dvbs_nims = nimmanager.getNimListOfType("DVB-S")
            if dvbs_nims:
                slot = int(dvbs_nims[0])
            tlist = self.updater.build_tlist_for_transponders(orb_pos, tp_list)
            if not tlist:
                return
            try:
                BouquetManager().snapshot_services()
            except Exception:
                pass
            prev_svc = None
            try:
                if hasattr(self.session.nav, "getCurrentlyPlayingServiceOrGroup"):
                    prev_svc = self.session.nav.getCurrentlyPlayingServiceOrGroup()
                elif hasattr(self.session.nav, "getCurrentlyPlayingServiceReference"):
                    prev_svc = self.session.nav.getCurrentlyPlayingServiceReference()
            except Exception:
                prev_svc = None
            self._prev_service = prev_svc
            try:
                self.session.postScanService = prev_svc
            except Exception:
                pass
            try:
                self.session.nav.stopService()
            except Exception:
                pass
            flags = BlindScanEngine(BlindScanConfig(orbital_pos=orb_pos, network_search=True)).build_enigma2_scan_flags()
            self.session.openWithCallback(
                self._on_sat_scan_done,
                ServiceScan,
                [{"transponders": tlist, "feid": slot, "flags": flags}],
            )
        except Exception as err:
            self.session.open(MessageBox, e2str("Scan error: {0}".format(err)), MessageBox.TYPE_ERROR)

    def _on_sat_scan_done(self, answer=None):
        try:
            if hasattr(self.session, "postScanService"):
                delattr(self.session, "postScanService")
        except Exception:
            pass
        if getattr(self, "_prev_service", None) is not None:
            try:
                self.session.nav.playService(self._prev_service)
            except Exception:
                pass
            self._prev_service = None
        BouquetManager().auto_organize_all_bouquets(
            sort_mode=config.plugins.satmasterpro.sort_mode.value,
            zero_junk=bool(config.plugins.satmasterpro.zero_junk.value),
            smart_dedup=bool(config.plugins.satmasterpro.smart_dedup.value),
            keep_dup_backup=bool(config.plugins.satmasterpro.keep_dup_backup.value),
            per_satellite=bool(config.plugins.satmasterpro.bouquets_per_sat.value),
        )
        self.session.open(MessageBox, e2str("Satellite scan complete! Per-satellite favorites updated."), MessageBox.TYPE_INFO)


class SatMasterAddTransponderScreen(ConfigListScreen, Screen):
    skin = """
    <screen name="SatMasterAddTransponderScreen" position="center,center" size="1160,580" backgroundColor="#070b14" title="SatMaster Pro mizou1984 - Add Transponder">
        <widget name="config" position="40,40" size="1080,410" font="Regular;30" itemHeight="54" />
        <widget name="key_red" position="40,485" size="320,64" font="Regular;26" halign="center" valign="center" backgroundColor="#991b1b" foregroundColor="#ffffff" />
        <widget name="key_green" position="390,485" size="320,64" font="Regular;26" halign="center" valign="center" backgroundColor="#166534" foregroundColor="#ffffff" />
    </screen>
    """
    skin_hd = """
    <screen name="SatMasterAddTransponderScreen" position="center,center" size="780,420" backgroundColor="#070b14" title="SatMaster Pro mizou1984 - Add Transponder">
        <widget name="config" position="25,25" size="730,290" itemHeight="40" />
        <widget name="key_red" position="25,345" size="220,42" font="Regular;21" halign="center" valign="center" backgroundColor="#991b1b" foregroundColor="#ffffff" />
        <widget name="key_green" position="265,345" size="220,42" font="Regular;21" halign="center" valign="center" backgroundColor="#166534" foregroundColor="#ffffff" />
    </screen>
    """

    def __init__(self, session, sat_idx, satellites):
        if get_screen_resolution()[0] < 1600:
            self.skin = self.skin_hd
        Screen.__init__(self, session)
        self.sat_idx = sat_idx
        self.satellites = satellites
        self.cfg_freq = ConfigInteger(default=11747, limits=(3400, 12750))
        self.cfg_sr = ConfigInteger(default=27500, limits=(1000, 45000))
        self.cfg_pol = ConfigSelection(default="1", choices=[("0", "H"), ("1", "V")])
        self.cfg_sys = ConfigSelection(default="1", choices=[("0", "DVB-S"), ("1", "DVB-S2")])
        self.cfg_mod = ConfigSelection(default="2", choices=[("1", "QPSK"), ("2", "8PSK")])
        rows = [
            getConfigListEntry(e2str("Frequency (MHz)"), self.cfg_freq),
            getConfigListEntry(e2str("Symbol Rate (kSym/s)"), self.cfg_sr),
            getConfigListEntry(e2str("Polarization"), self.cfg_pol),
            getConfigListEntry(e2str("System"), self.cfg_sys),
            getConfigListEntry(e2str("Modulation"), self.cfg_mod),
        ]
        ConfigListScreen.__init__(self, rows, session=session)
        self["key_red"] = Label(e2str(_("Cancel")))
        self["key_green"] = Label(e2str(_("Add TP")))
        self["actions"] = ActionMap(["OkCancelActions", "ColorActions"], {"cancel": self._cancel, "red": self._cancel, "green": self._save, "ok": self._save}, -1)

    def _cancel(self):
        self.close(False)

    def _save(self):
        self.satellites[self.sat_idx].setdefault("transponders", []).append({
            "frequency": int(self.cfg_freq.value),
            "symbol_rate": int(self.cfg_sr.value),
            "polarization": int(self.cfg_pol.value),
            "fec_inner": 0,
            "system": int(self.cfg_sys.value),
            "modulation": int(self.cfg_mod.value),
        })
        self.close(True)


# ---------------------------------------------------------------------------
# 5. BACKUP & RESTORE MANAGER SCREEN (FULL HD 1920x1080)
# ---------------------------------------------------------------------------
class SatMasterBackupScreen(Screen):
    skin = """
    <screen name="SatMasterBackupScreen" position="0,0" size="1920,1080" flags="wfNoBorder" backgroundColor="#070b14" title="SatMaster Pro mizou1984 - Backups">
        <eLabel position="0,0" size="1920,125" backgroundColor="#0f172a" zPosition="-1" />
        <ePixmap pixmap="/usr/lib/enigma2/python/Plugins/Extensions/SatMasterPro/plugin.png" position="48,18" size="180,90" alphatest="blend" />
        <widget name="header" position="255,34" size="1580,55" font="Regular;38" foregroundColor="#38bdf8" backgroundColor="#0f172a" transparent="1" />
        <eLabel position="48,155" size="1824,775" backgroundColor="#0f172a" zPosition="-1" />
        <widget name="menu" position="75,180" size="1770,725" font="Regular;30" itemHeight="56" scrollbarMode="showOnDemand" backgroundColor="#0f172a" />
        <widget name="key_red" position="48,965" size="430,70" font="Regular;28" halign="center" valign="center" backgroundColor="#991b1b" foregroundColor="#ffffff" />
        <widget name="key_green" position="512,965" size="430,70" font="Regular;28" halign="center" valign="center" backgroundColor="#166534" foregroundColor="#ffffff" />
        <widget name="key_yellow" position="976,965" size="430,70" font="Regular;28" halign="center" valign="center" backgroundColor="#854d0e" foregroundColor="#ffffff" />
        <widget name="key_blue" position="1440,965" size="432,70" font="Regular;28" halign="center" valign="center" backgroundColor="#1e40af" foregroundColor="#ffffff" />
    </screen>
    """
    skin_hd = """
    <screen name="SatMasterBackupScreen" position="center,center" size="1020,620" title="SatMaster Pro mizou1984 - Backups">
        <widget name="header" position="30,20" size="960,40" font="Regular;28" foregroundColor="#38bdf8" />
        <widget name="menu" position="30,75" size="960,450" font="Regular;22" itemHeight="42" scrollbarMode="showOnDemand" />
        <widget name="key_red" position="30,555" size="220,42" font="Regular;21" halign="center" valign="center" backgroundColor="#991b1b" foregroundColor="#ffffff" />
        <widget name="key_green" position="275,555" size="220,42" font="Regular;21" halign="center" valign="center" backgroundColor="#166534" foregroundColor="#ffffff" />
        <widget name="key_yellow" position="520,555" size="220,42" font="Regular;21" halign="center" valign="center" backgroundColor="#854d0e" foregroundColor="#ffffff" />
        <widget name="key_blue" position="765,555" size="225,42" font="Regular;21" halign="center" valign="center" backgroundColor="#1e40af" foregroundColor="#ffffff" />
    </screen>
    """

    def __init__(self, session):
        if get_screen_resolution()[0] < 1600:
            self.skin = self.skin_hd
        Screen.__init__(self, session)
        self.mgr = BackupRestoreManager()
        self.archives = []
        self["header"] = Label(e2str("SatMaster Pro mizou1984 — Backups ({0})".format(self.mgr.backup_dir)))
        self["menu"] = MenuList([])
        self["key_red"] = Label(e2str(_("Delete")))
        self["key_green"] = Label(e2str("Create Backup"))
        self["key_yellow"] = Label(e2str(_("Restore")))
        self["key_blue"] = Label(e2str(_("Exit")))

        self._refresh()
        self["actions"] = ActionMap(
            ["OkCancelActions", "ColorActions"],
            {
                "green": self.create_now,
                "ok": self.restore_selected,
                "yellow": self.restore_selected,
                "red": self.delete_selected,
                "cancel": self.close,
                "blue": self.close,
            },
            -1,
        )

    def _refresh(self):
        self.archives = self.mgr.list_backups()
        if not self.archives:
            self["menu"].setList([e2str("No backups found yet. Press Green to create one.")])
        else:
            self["menu"].setList([e2str(a) for a in self.archives])

    def create_now(self):
        try:
            path = self.mgr.create_backup(label="manual")
            self._refresh()
            self.session.open(MessageBox, e2str("Backup saved:\n{0}".format(path)), MessageBox.TYPE_INFO)
        except Exception as err:
            self.session.open(MessageBox, e2str("Backup failed: {0}".format(err)), MessageBox.TYPE_ERROR)

    def restore_selected(self):
        idx = self["menu"].getSelectionIndex()
        if 0 <= idx < len(self.archives):
            fpath = os.path.join(self.mgr.backup_dir, self.archives[idx])
            try:
                self.mgr.restore_backup(fpath)
                BouquetManager().reload_enigma2_db()
                self.session.open(MessageBox, e2str("Restored backup and reloaded Enigma2 channels!"), MessageBox.TYPE_INFO)
            except Exception as err:
                self.session.open(MessageBox, e2str("Restore failed: {0}".format(err)), MessageBox.TYPE_ERROR)

    def delete_selected(self):
        idx = self["menu"].getSelectionIndex()
        if 0 <= idx < len(self.archives):
            fpath = os.path.join(self.mgr.backup_dir, self.archives[idx])
            try:
                os.remove(fpath)
                self._refresh()
            except Exception:
                pass


# ---------------------------------------------------------------------------
# 6. SETTINGS & LANGUAGE SCREEN (FULL HD 1920x1080)
# ---------------------------------------------------------------------------
class SatMasterSettingsScreen(ConfigListScreen, Screen):
    skin = """
    <screen name="SatMasterSettingsScreen" position="0,0" size="1920,1080" flags="wfNoBorder" backgroundColor="#070b14" title="SatMaster Pro mizou1984 - Settings">
        <eLabel position="0,0" size="1920,125" backgroundColor="#0f172a" zPosition="-1" />
        <ePixmap pixmap="/usr/lib/enigma2/python/Plugins/Extensions/SatMasterPro/plugin.png" position="48,18" size="180,90" alphatest="blend" />
        <widget name="header" position="255,34" size="1580,55" font="Regular;38" foregroundColor="#38bdf8" backgroundColor="#0f172a" transparent="1" />
        <eLabel position="48,155" size="1824,775" backgroundColor="#0f172a" zPosition="-1" />
        <widget name="config" position="80,185" size="1760,715" font="Regular;30" itemHeight="58" scrollbarMode="showOnDemand" backgroundColor="#0f172a" />
        <widget name="key_red" position="48,965" size="430,70" font="Regular;28" halign="center" valign="center" backgroundColor="#991b1b" foregroundColor="#ffffff" />
        <widget name="key_green" position="512,965" size="430,70" font="Regular;28" halign="center" valign="center" backgroundColor="#166534" foregroundColor="#ffffff" />
    </screen>
    """
    skin_hd = """
    <screen name="SatMasterSettingsScreen" position="center,center" size="980,520" title="SatMaster Pro mizou1984 - Settings">
        <widget name="header" position="30,20" size="920,40" font="Regular;28" foregroundColor="#38bdf8" />
        <widget name="config" position="30,75" size="920,340" itemHeight="42" />
        <widget name="key_red" position="30,445" size="240,42" font="Regular;21" halign="center" valign="center" backgroundColor="#991b1b" foregroundColor="#ffffff" />
        <widget name="key_green" position="295,445" size="240,42" font="Regular;21" halign="center" valign="center" backgroundColor="#166534" foregroundColor="#ffffff" />
    </screen>
    """

    def __init__(self, session):
        if get_screen_resolution()[0] < 1600:
            self.skin = self.skin_hd
        Screen.__init__(self, session)
        self["header"] = Label(e2str("SatMaster Pro mizou1984 — " + _("Settings, Language & UI Theme")))
        self["key_red"] = Label(e2str(_("Cancel")))
        self["key_green"] = Label(e2str(_("Save")))
        rows = [
            getConfigListEntry(e2str("Plugin Language"), config.plugins.satmasterpro.language),
            getConfigListEntry(e2str("Auto-Check Online OTA Updates"), config.plugins.satmasterpro.auto_ota),
            getConfigListEntry(e2str("AI Auto-Update Transponders"), config.plugins.satmasterpro.auto_tp_update),
            getConfigListEntry(e2str(_("Periodic Global Sync Interval")), config.plugins.satmasterpro.sync_interval_hours),
            getConfigListEntry(e2str(_("Auto-Scan New Global Transponders")), config.plugins.satmasterpro.auto_scan_new_tp),
            getConfigListEntry(e2str(_("Per-Satellite Favorites Mode")), config.plugins.satmasterpro.bouquets_per_sat),
            getConfigListEntry(e2str(_("Smart Deduplication (Keep Best HD/SNR)")), config.plugins.satmasterpro.smart_dedup),
            getConfigListEntry(e2str(_("Zero-Junk Filter (Skip Data/Test/Closed CA)")), config.plugins.satmasterpro.zero_junk),
            getConfigListEntry(e2str("Backup Lower-SNR Duplicates Bouquet"), config.plugins.satmasterpro.keep_dup_backup),
            getConfigListEntry(e2str("AI Transponder Feed URL"), config.plugins.satmasterpro.ai_feed_url),
            getConfigListEntry(e2str("Default Channel Sort Order"), config.plugins.satmasterpro.sort_mode),
            getConfigListEntry(e2str("Auto-Backup Before Scan"), config.plugins.satmasterpro.backup_before_scan),
            getConfigListEntry(e2str("Default FTA-Only Filter"), config.plugins.satmasterpro.fta_only),
            getConfigListEntry(e2str("GitHub OTA Repository (owner/repo)"), config.plugins.satmasterpro.github_repo),
        ]
        ConfigListScreen.__init__(self, rows, session=session)
        self["actions"] = ActionMap(["OkCancelActions", "ColorActions"], {"cancel": self.cancel, "red": self.cancel, "green": self.save, "ok": self.save}, -1)

    def cancel(self):
        for x in self["config"].list:
            x[1].cancel()
        self.close(False)

    def save(self):
        for x in self["config"].list:
            x[1].save()
        set_plugin_language(config.plugins.satmasterpro.language.value)
        self.close(True)


# ---------------------------------------------------------------------------
# 6B. E2STORE-STYLE GITHUB REPOSITORY STORE SCREEN (FULL HD 1920x1080)
# ---------------------------------------------------------------------------
class SatMasterAddGitHubRepoScreen(ConfigListScreen, Screen):
    skin = """
    <screen name="SatMasterAddGitHubRepoScreen" position="center,center" size="1280,620" backgroundColor="#070b14" title="Add GitHub Repository (E2Store)">
        <eLabel position="0,0" size="1280,95" backgroundColor="#0f172a" zPosition="-1" />
        <widget name="header" position="30,22" size="1220,50" font="Regular;34" foregroundColor="#38bdf8" backgroundColor="#0f172a" transparent="1" />
        <widget name="config" position="40,120" size="1200,400" font="Regular;28" itemHeight="56" scrollbarMode="showOnDemand" />
        <widget name="key_red" position="40,545" size="280,55" font="Regular;24" halign="center" valign="center" backgroundColor="#991b1b" foregroundColor="#ffffff" />
        <widget name="key_green" position="350,545" size="340,55" font="Regular;24" halign="center" valign="center" backgroundColor="#166534" foregroundColor="#ffffff" />
    </screen>
    """

    def __init__(self, session):
        Screen.__init__(self, session)
        self["header"] = Label(e2str("Add GitHub Repository (E2Store Style)"))
        self["key_red"] = Label(e2str(_("Cancel")))
        self["key_green"] = Label(e2str(_("Save")))
        self.cfg_repo = ConfigText(default=e2str("mizouh1984/SatMaster-Pro-mizou1984"), fixed_size=False)
        self.cfg_name = ConfigText(default=e2str("mizouh1984 Enigma2 Store"), fixed_size=False)
        self.cfg_branch = ConfigSelection(default="main", choices=[("main", "main"), ("master", "master")])
        self.cfg_category = ConfigSelection(
            default="Plugins",
            choices=[("Plugins", "Plugins"), ("Settings", "Settings"), ("Skins", "Skins"), ("Feeds", "Feeds")],
        )
        self.cfg_maintainer = ConfigText(default=e2str("mizouh1984"), fixed_size=False)
        rows = [
            getConfigListEntry(e2str("GitHub Repo (owner/repo or URL)"), self.cfg_repo),
            getConfigListEntry(e2str("Store Display Name"), self.cfg_name),
            getConfigListEntry(e2str("GitHub Branch"), self.cfg_branch),
            getConfigListEntry(e2str("Package Category"), self.cfg_category),
            getConfigListEntry(e2str("Maintainer / Author"), self.cfg_maintainer),
        ]
        ConfigListScreen.__init__(self, rows, session=session)
        self["actions"] = ActionMap(["OkCancelActions", "ColorActions"], {"cancel": self._cancel, "red": self._cancel, "green": self._save, "ok": self._save}, -1)

    def _cancel(self):
        self.close(None)

    def _save(self):
        try:
            entry = GitHubStoreManager().add_repo(
                raw_repo=self.cfg_repo.value,
                name=self.cfg_name.value,
                branch=self.cfg_branch.value,
                category=self.cfg_category.value,
                maintainer=self.cfg_maintainer.value,
            )
            config.plugins.satmasterpro.github_repo.value = e2str(entry["repo"])
            config.plugins.satmasterpro.github_repo.save()
            self.close(entry)
        except Exception as err:
            self.session.open(MessageBox, e2str(str(err)), MessageBox.TYPE_ERROR)


class SatMasterGitHubStoreScreen(Screen):
    skin = """
    <screen name="SatMasterGitHubStoreScreen" position="0,0" size="1920,1080" flags="wfNoBorder" backgroundColor="#070b14" title="SatMaster Pro mizou1984 - GitHub Store">
        <eLabel position="0,0" size="1920,125" backgroundColor="#0f172a" zPosition="-1" />
        <ePixmap pixmap="/usr/lib/enigma2/python/Plugins/Extensions/SatMasterPro/plugin.png" position="48,18" size="180,90" alphatest="blend" />
        <widget name="header" position="255,34" size="1580,55" font="Regular;38" foregroundColor="#38bdf8" backgroundColor="#0f172a" transparent="1" />
        <eLabel position="48,155" size="1824,640" backgroundColor="#0f172a" zPosition="-1" />
        <widget name="menu" position="75,180" size="1770,590" font="Regular;30" itemHeight="60" scrollbarMode="showOnDemand" backgroundColor="#0f172a" />
        <widget name="details" position="48,815" size="1824,115" font="Regular;26" foregroundColor="#cbd5e1" backgroundColor="#111827" />
        <widget name="key_red" position="48,965" size="430,70" font="Regular;28" halign="center" valign="center" backgroundColor="#991b1b" foregroundColor="#ffffff" />
        <widget name="key_green" position="512,965" size="430,70" font="Regular;28" halign="center" valign="center" backgroundColor="#166534" foregroundColor="#ffffff" />
        <widget name="key_yellow" position="976,965" size="430,70" font="Regular;28" halign="center" valign="center" backgroundColor="#854d0e" foregroundColor="#ffffff" />
        <widget name="key_blue" position="1440,965" size="432,70" font="Regular;28" halign="center" valign="center" backgroundColor="#1e40af" foregroundColor="#ffffff" />
    </screen>
    """
    skin_hd = """
    <screen name="SatMasterGitHubStoreScreen" position="center,center" size="1060,640" title="SatMaster Pro mizou1984 - GitHub Store">
        <widget name="header" position="30,20" size="1000,40" font="Regular;26" foregroundColor="#38bdf8" />
        <widget name="menu" position="30,75" size="1000,370" font="Regular;22" itemHeight="44" scrollbarMode="showOnDemand" />
        <widget name="details" position="30,455" size="1000,75" font="Regular;18" foregroundColor="#cbd5e1" />
        <widget name="key_red" position="30,555" size="230,42" font="Regular;20" halign="center" valign="center" backgroundColor="#991b1b" foregroundColor="#ffffff" />
        <widget name="key_green" position="280,555" size="230,42" font="Regular;20" halign="center" valign="center" backgroundColor="#166534" foregroundColor="#ffffff" />
        <widget name="key_yellow" position="530,555" size="230,42" font="Regular;20" halign="center" valign="center" backgroundColor="#854d0e" foregroundColor="#ffffff" />
        <widget name="key_blue" position="780,555" size="250,42" font="Regular;20" halign="center" valign="center" backgroundColor="#1e40af" foregroundColor="#ffffff" />
    </screen>
    """

    def __init__(self, session):
        if get_screen_resolution()[0] < 1600:
            self.skin = self.skin_hd
        Screen.__init__(self, session)
        self.store = GitHubStoreManager()
        self.repos = []
        self["header"] = Label(e2str("SatMaster Pro mizou1984 — " + _("GitHub Store & Add Repo (E2Store)")))
        self["menu"] = MenuList([])
        self["details"] = Label("")
        self["key_red"] = Label(e2str(_("Delete")))
        self["key_green"] = Label(e2str("Add GitHub Repo"))
        self["key_yellow"] = Label(e2str("Check Store OTA"))
        self["key_blue"] = Label(e2str(_("Exit")))

        self._refresh()
        self["actions"] = ActionMap(
            ["OkCancelActions", "ColorActions"],
            {
                "ok": self.activate_selected,
                "green": self.add_repo_dialog,
                "yellow": self.check_selected_store,
                "red": self.delete_selected,
                "blue": self.close,
                "cancel": self.close,
            },
            -1,
        )
        self["menu"].onSelectionChanged.append(self._update_details)

    def _refresh(self):
        self.repos = self.store.load_repos()
        active_repo = str(config.plugins.satmasterpro.github_repo.value)
        items = []
        for r in self.repos:
            mark = "[ACTIVE] " if r.get("repo") == active_repo else ""
            items.append(e2str("{0}{1}  ({2} · {3})".format(mark, r.get("name", r.get("repo")), r.get("repo"), r.get("category", "Plugins"))))
        self["menu"].setList(items)
        self._update_details()

    def _update_details(self):
        idx = self["menu"].getSelectionIndex()
        if 0 <= idx < len(self.repos):
            r = self.repos[idx]
            self["details"].setText(e2str(
                "Repo: github.com/{0} | Branch: {1} | Maintainer: {2}\nPress OK to set active OTA repo, Green to add a new GitHub repo, Yellow to check e2store.json / Releases.".format(
                    r.get("repo", ""), r.get("branch", "main"), r.get("maintainer", "mizouh1984")
                )
            ))

    def activate_selected(self):
        idx = self["menu"].getSelectionIndex()
        if 0 <= idx < len(self.repos):
            r = self.repos[idx]
            config.plugins.satmasterpro.github_repo.value = e2str(r["repo"])
            config.plugins.satmasterpro.github_repo.save()
            self._refresh()
            self.session.open(MessageBox, e2str("Active GitHub OTA Repository set to:\n{0}".format(r["repo"])), MessageBox.TYPE_INFO)

    def add_repo_dialog(self):
        self.session.openWithCallback(self._on_repo_added, SatMasterAddGitHubRepoScreen)

    def _on_repo_added(self, entry=None):
        if entry:
            self._refresh()

    def check_selected_store(self):
        idx = self["menu"].getSelectionIndex()
        if 0 <= idx < len(self.repos):
            r = self.repos[idx]
            manifest = self.store.fetch_e2store_manifest(r.get("repo", ""), r.get("branch", "main"))
            if manifest and manifest.get("packages"):
                pkg = manifest["packages"][0]
                msg = "E2Store Feed Found ({0}):\nPackage: {1} v{2}\nURL: {3}".format(
                    manifest.get("store_name", r["repo"]),
                    pkg.get("name", "Plugin"),
                    pkg.get("version", "?"),
                    pkg.get("download_url", ""),
                )
                self.session.open(MessageBox, e2str(msg), MessageBox.TYPE_INFO)
            else:
                info = OTAUpdater(
                    repo=r.get("repo", ""),
                    current_version=PLUGIN_VERSION,
                    fallback_url=config.plugins.satmasterpro.ai_feed_url.value,
                ).check_for_updates()
                self.session.open(
                    MessageBox,
                    e2str("Store Repo: {0}\nLatest Version: v{1} ({2})".format(
                        r.get("repo", ""), info.get("latest_version", PLUGIN_VERSION), info.get("source", "ota")
                    )),
                    MessageBox.TYPE_INFO,
                )

    def delete_selected(self):
        idx = self["menu"].getSelectionIndex()
        if 0 <= idx < len(self.repos):
            self.store.remove_repo(self.repos[idx].get("repo", ""))
            self._refresh()


# ---------------------------------------------------------------------------
# MAIN PLUGIN MENU SCREEN (FULL HD 1920x1080)
# ---------------------------------------------------------------------------
class SatMasterMainScreen(Screen):
    skin = """
    <screen name="SatMasterMainScreen" position="0,0" size="1920,1080" flags="wfNoBorder" backgroundColor="#070b14" title="SatMaster Pro mizou1984">
        <eLabel position="0,0" size="1920,130" backgroundColor="#0f172a" zPosition="-1" />
        <ePixmap pixmap="/usr/lib/enigma2/python/Plugins/Extensions/SatMasterPro/plugin.png" position="48,20" size="180,90" alphatest="blend" />
        <widget name="header" position="255,22" size="1050,52" font="Regular;42" foregroundColor="#f8fafc" backgroundColor="#0f172a" transparent="1" />
        <widget name="subtitle" position="255,78" size="1050,34" font="Regular;24" foregroundColor="#38bdf8" backgroundColor="#0f172a" transparent="1" />
        <widget name="status" position="1280,44" size="590,42" font="Regular;26" halign="right" foregroundColor="#94a3b8" backgroundColor="#0f172a" transparent="1" />

        <eLabel position="48,162" size="920,768" backgroundColor="#0f172a" zPosition="-1" />
        <widget name="menu" position="72,188" size="872,715" font="Regular;33" itemHeight="82" scrollbarMode="showOnDemand" backgroundColor="#0f172a" />

        <eLabel position="1000,162" size="872,768" backgroundColor="#111827" zPosition="-1" />
        <widget name="help_title" position="1036,195" size="800,48" font="Regular;34" foregroundColor="#38bdf8" backgroundColor="#111827" transparent="1" />
        <widget name="help_panel" position="1036,265" size="800,430" font="Regular;28" foregroundColor="#e2e8f0" backgroundColor="#111827" transparent="1" />
        <widget name="box_meta" position="1036,735" size="800,160" font="Regular;24" foregroundColor="#94a3b8" backgroundColor="#111827" transparent="1" />

        <widget name="key_red" position="48,965" size="430,70" font="Regular;28" halign="center" valign="center" backgroundColor="#991b1b" foregroundColor="#ffffff" />
        <widget name="key_green" position="512,965" size="430,70" font="Regular;28" halign="center" valign="center" backgroundColor="#166534" foregroundColor="#ffffff" />
        <widget name="key_yellow" position="976,965" size="430,70" font="Regular;28" halign="center" valign="center" backgroundColor="#854d0e" foregroundColor="#ffffff" />
        <widget name="key_blue" position="1440,965" size="432,70" font="Regular;28" halign="center" valign="center" backgroundColor="#1e40af" foregroundColor="#ffffff" />
    </screen>
    """
    skin_hd = """
    <screen name="SatMasterMainScreen" position="center,center" size="1120,660" title="SatMaster Pro mizou1984">
        <widget name="header" position="30,18" size="700,40" font="Regular;28" foregroundColor="#38bdf8" />
        <widget name="subtitle" position="30,54" size="700,26" font="Regular;18" foregroundColor="#94a3b8" />
        <widget name="menu" position="30,92" size="560,440" font="Regular;23" itemHeight="48" scrollbarMode="showOnDemand" />
        <widget name="help_title" position="615,92" size="475,36" font="Regular;24" foregroundColor="#38bdf8" />
        <widget name="help_panel" position="615,134" size="475,280" font="Regular;21" foregroundColor="#cbd5e1" />
        <widget name="box_meta" position="615,425" size="475,105" font="Regular;18" foregroundColor="#94a3b8" />
        <widget name="status" position="30,548" size="1060,36" font="Regular;20" foregroundColor="#94a3b8" />
        <widget name="key_red" position="30,598" size="245,42" font="Regular;21" halign="center" valign="center" backgroundColor="#991b1b" foregroundColor="#ffffff" />
        <widget name="key_green" position="300,598" size="245,42" font="Regular;21" halign="center" valign="center" backgroundColor="#166534" foregroundColor="#ffffff" />
        <widget name="key_yellow" position="570,598" size="245,42" font="Regular;21" halign="center" valign="center" backgroundColor="#854d0e" foregroundColor="#ffffff" />
        <widget name="key_blue" position="840,598" size="250,42" font="Regular;21" halign="center" valign="center" backgroundColor="#1e40af" foregroundColor="#ffffff" />
    </screen>
    """

    def __init__(self, session):
        if get_screen_resolution()[0] < 1600:
            self.skin = self.skin_hd
        Screen.__init__(self, session)
        self.image_name = detect_enigma2_image()
        self["header"] = Label(e2str("SatMaster Pro mizou1984"))
        self["subtitle"] = Label(e2str("v{0} · Full HD Edition · {1}".format(PLUGIN_VERSION, self.image_name)))
        self["menu"] = MenuList([])
        self["help_title"] = Label("")
        self["help_panel"] = Label("")
        self["box_meta"] = Label("")
        self["status"] = Label("")
        self["key_red"] = Label(e2str(_("Exit")))
        self["key_green"] = Label(e2str(_("Open")))
        self["key_yellow"] = Label(e2str(_("Quick Backup")))
        self["key_blue"] = Label(e2str(_("OTA Update")))

        self._build_menu()
        self["actions"] = ActionMap(
            ["OkCancelActions", "ColorActions"],
            {
                "ok": self.on_select,
                "green": self.on_select,
                "cancel": self.close,
                "red": self.close,
                "yellow": self.run_quick_backup,
                "blue": self.check_ota_now,
            },
            -1,
        )
        self["menu"].onSelectionChanged.append(self.on_menu_moved)
        self._startup_ota_timer = eTimer()
        connect_timer(self._startup_ota_timer, self._auto_check_ota_on_enter)
        try:
            self._startup_ota_timer.start(500, True)
        except Exception:
            pass
        if hasattr(self, "onClose"):
            self.onClose.append(self._cleanup_startup_timers)

    def _cleanup_startup_timers(self):
        try:
            if getattr(self, "_startup_ota_timer", None) is not None:
                self._startup_ota_timer.stop()
        except Exception:
            pass

    def _auto_check_ota_on_enter(self):
        if getattr(config.plugins.satmasterpro, "auto_ota", None) and config.plugins.satmasterpro.auto_ota.value:
            self.check_ota_now(silent_if_latest=True)

    def _build_menu(self):
        import sys
        self.menu_entries = [
            ("blind_scan", _("Blind Scan & Transponder Search"),
             "Fast ~1-2 min Global Live Web Sync + NIT Scan, AI Discovery, Live Feeds Hunter, or Smart Gap Blind Sweep (~3-5 min) with native Enigma2 ServiceScan."),
            ("sync_global_now", _("Sync Global Transponders Now (KingOfSat / Web)"),
             "Downloads fresh transponders directly from OE-Alliance, OpenPLi & KingOfSat for all your configured satellites, saves satellites.xml, and scans new channels immediately."),
            ("feeds_hunter", _("Live Feeds Hunter & BISS Radar"),
             "Detects BISS (2600), Tandberg (1010) and unnamed DSNG/SNG match feeds, inspects 4:2:2 / 4:2:0 & Bitrate, and scans low/high feed symbol rates."),
            ("ai_tp_update", _("AI Modern Transponders & Auto-Update"),
             "Uses Global Transponder Sites + Gemini AI to discover new transponders on your active satellite, saves them to satellites.xml automatically, and asks if you want to scan them now."),
            ("bouquets", _("Channel Organizer & Favorites Picker"),
             "Reads real channels from /etc/enigma2/lamedb and auto-builds clean Smart Regex bouquets (Sports, Movies, Docs, News, Kids, Feeds, ★ New Finds)."),
            ("auto_sort", _("Auto-Sort & Update Channel List"),
             "Runs Zero-Junk filter, Smart Deduplication (keeps strongest HD/SNR), builds ★ New Finds + Live Feeds + Smart Bouquets, and reloads lamedb."),
            ("sat_manager", _("Satellite & Transponder Manager"),
             "Browse satellites from /etc/tuxbox/satellites.xml, inspect transponder lists, and add or save new transponders directly."),
            ("backups", _("Backup & Restore Channels"),
             "Manage compressed .tar.gz backups of lamedb, bouquets, and satellites.xml in /media/hdd/SatMasterBackups."),
            ("settings", _("Settings, Language & UI Theme"),
             "Configure Periodic Global Sync Interval (6h/12h/24h/Weekly), Auto-Scan New TPs, language (AR/FR/EN/DE/ES/TR), Zero-Junk, Smart Dedup & OTA."),
            ("ota_update", _("Check Online OTA Updates"),
             "Checks GitHub Releases for newer SatMaster Pro mizou1984 versions."),
            ("github_store", _("GitHub Store & Add Repo (E2Store)"),
             "Add and manage custom GitHub repositories (owner/repo) just like E2Store, inspect e2store.json manifests, and switch OTA sources."),
            ("diagnostics", _("24/7 Quick Help & Box Diagnostics"),
             "Shows receiver image, Python version, lamedb service count, and troubleshooting tips."),
        ]
        self["menu"].setList([e2str("{0}. {1}".format(i + 1, item[1])) for i, item in enumerate(self.menu_entries)])
        self["help_title"].setText(e2str(self.menu_entries[0][1]))
        self["help_panel"].setText(e2str(self.menu_entries[0][2]))
        svc_count = BouquetManager().parse_lamedb_services()
        sat_count = len(SatelliteManager().load_satellites())
        self["status"].setText(e2str("lamedb: {0} services · Ready".format(svc_count)))
        self["box_meta"].setText(e2str(
            "Receiver: {0} | Python {1}.{2}\nSatellites: {3} | Backup: {4}".format(
                self.image_name,
                sys.version_info[0],
                sys.version_info[1],
                sat_count,
                BackupRestoreManager().backup_dir,
            )
        ))

    def on_menu_moved(self):
        idx = self["menu"].getSelectionIndex()
        if 0 <= idx < len(self.menu_entries):
            self["help_title"].setText(e2str(self.menu_entries[idx][1]))
            self["help_panel"].setText(e2str(self.menu_entries[idx][2]))

    def on_select(self):
        idx = self["menu"].getSelectionIndex()
        if idx < 0 or idx >= len(self.menu_entries):
            return
        action = self.menu_entries[idx][0]

        if action == "blind_scan":
            self.session.open(SatMasterBlindScanScreen)
        elif action == "sync_global_now":
            self.run_sync_global_all_sats()
        elif action == "feeds_hunter":
            self.session.open(SatMasterFeedsHunterScreen)
        elif action == "ai_tp_update":
            self.run_ai_tp_auto_update()
        elif action == "bouquets":
            self.session.open(SatMasterBouquetBuilderScreen)
        elif action == "auto_sort":
            bm = BouquetManager()
            res = bm.auto_organize_all_bouquets(
                sort_mode=config.plugins.satmasterpro.sort_mode.value,
                zero_junk=bool(config.plugins.satmasterpro.zero_junk.value),
                smart_dedup=bool(config.plugins.satmasterpro.smart_dedup.value),
                keep_dup_backup=bool(config.plugins.satmasterpro.keep_dup_backup.value),
                per_satellite=bool(config.plugins.satmasterpro.bouquets_per_sat.value),
            )
            self.session.open(
                MessageBox,
                e2str(
                    "Organized {0} channels across {1} satellite(s) into {2} favorite bouquets!\n"
                    "New Finds: {3} | Live Feeds: {4} | Filtered: {5} junk, {6} duplicates.".format(
                        res["total_kept"],
                        res.get("satellites_count", 0),
                        len(res["written_files"]),
                        len(res["new_finds"]),
                        len(res["feeds"]),
                        res["junk_removed"],
                        res["dup_removed"],
                    )
                ),
                MessageBox.TYPE_INFO,
            )
        elif action == "sat_manager":
            self.session.open(SatMasterSatelliteScreen)
        elif action == "backups":
            self.session.open(SatMasterBackupScreen)
        elif action == "settings":
            self.session.openWithCallback(self._on_settings_closed, SatMasterSettingsScreen)
        elif action == "ota_update":
            self.check_ota_now()
        elif action == "github_store":
            self.session.open(SatMasterGitHubStoreScreen)
        elif action == "diagnostics":
            self.show_diagnostics()

    def _collect_configured_satellites(self):
        found = []
        seen_norms = set()
        default_slot = 0
        try:
            from Components.NimManager import nimmanager
            dvbs_nims = nimmanager.getNimListOfType("DVB-S")
            if dvbs_nims:
                default_slot = int(dvbs_nims[0])
            for idx in dvbs_nims:
                for sat in (nimmanager.getSatListForNim(idx) or []):
                    orb = int(sat[0])
                    norm = normalize_orb_pos(orb)
                    if norm not in seen_norms:
                        seen_norms.add(norm)
                        found.append((int(idx), orb, str(sat[1])))
        except Exception:
            pass
        try:
            for sat in SatelliteManager().load_satellites():
                orb = int(sat.get("position", 0))
                norm = normalize_orb_pos(orb)
                if norm not in seen_norms:
                    seen_norms.add(norm)
                    found.append((default_slot, orb, str(sat.get("name", "Satellite"))))
        except Exception:
            pass
        for orb_pos, sat_name in sorted(BUILTIN_SATELLITE_CATALOG_NAMES.items()):
            norm = normalize_orb_pos(orb_pos)
            if norm not in seen_norms:
                seen_norms.add(norm)
                found.append((default_slot, int(orb_pos), sat_name))
        if not found:
            found.append((0, -70, "Nilesat 7.0W"))
        return found

    def _find_first_active_tuner_and_sat(self):
        sats = self._collect_configured_satellites()
        return sats[0]

    def run_sync_global_all_sats(self):
        updater = TransponderAIUpdater(feed_url=config.plugins.satmasterpro.ai_feed_url.value)
        catalog_sync = updater.sync_all_global_satellites(allow_web=True, force=True)
        sats = self._collect_configured_satellites()
        total_added = int(catalog_sync.get("added_tps", 0))
        total_candidates = 0
        first_pending = None
        summary_lines = []
        if catalog_sync.get("added_sats", 0) > 0:
            summary_lines.append("Catalog: +{0} satellites added".format(catalog_sync["added_sats"]))
        for idx, (slot, orb_pos, sat_name) in enumerate(sats[:6]):
            res = updater.check_and_update_satellite(
                orb_pos=orb_pos,
                sat_name=sat_name,
                force=False,
                auto_save=True,
                allow_web=True,
            )
            added = res.get("added", [])
            total_added += len(added)
            total_candidates += int(res.get("all_candidates_count", 0))
            if added:
                summary_lines.append("{0}: +{1} new TP".format(res.get("satellite_name", sat_name), len(added)))
                if first_pending is None:
                    first_pending = {"slot": slot, "orb_pos": res["orbital_pos"], "added": added, "sat_name": res.get("satellite_name", sat_name)}
        if first_pending:
            self._ai_pending = first_pending
            msg = (
                "Global Websites Sync complete ({0} total satellites, {1} TPs checked):\n"
                "{2}\n\n"
                "Added {3} new transponders to satellites.xml! Scan {4} new frequencies now?"
            ).format(
                catalog_sync.get("total_satellites", len(sats)),
                total_candidates,
                "\n".join(summary_lines[:5]),
                total_added,
                first_pending["sat_name"],
            )
            self.session.openWithCallback(self._confirm_ai_tp_scan, MessageBox, e2str(msg), MessageBox.TYPE_YESNO)
        else:
            slot0, orb0, name0 = sats[0]
            all_tps0 = updater.get_satellite_transponders(orb0)
            self._ai_pending = {"slot": slot0, "orb_pos": orb0, "added": all_tps0, "sat_name": name0}
            self.session.openWithCallback(
                self._confirm_ai_tp_scan,
                MessageBox,
                e2str("Synced {0} global satellites ({1} TPs checked). All frequencies in satellites.xml are up to date! Scan all {2} TPs on {3} now?".format(
                    catalog_sync.get("total_satellites", len(sats)), total_candidates, len(all_tps0), name0
                )),
                MessageBox.TYPE_YESNO,
            )

    def run_ai_tp_auto_update(self):
        sats = self._collect_configured_satellites()
        if len(sats) > 1:
            try:
                from Screens.ChoiceBox import ChoiceBox
                choice_list = [(e2str("{0}".format(s[2])), s) for s in sats[:30]]
                self.session.openWithCallback(
                    self._on_ai_sat_chosen,
                    ChoiceBox,
                    title=e2str("Select Satellite for AI Discovery & Auto-Scan"),
                    list=choice_list,
                )
                return
            except Exception:
                pass
        self._execute_ai_for_satellite(sats[0])

    def _on_ai_sat_chosen(self, selected):
        if not selected:
            return
        sat_tuple = selected[1] if isinstance(selected, (list, tuple)) and len(selected) > 1 else selected
        if isinstance(sat_tuple, (list, tuple)) and len(sat_tuple) >= 3:
            self._execute_ai_for_satellite(sat_tuple)

    def _execute_ai_for_satellite(self, sat_tuple):
        slot, orb_pos, sat_name = sat_tuple[0], sat_tuple[1], sat_tuple[2]
        updater = TransponderAIUpdater(feed_url=config.plugins.satmasterpro.ai_feed_url.value)
        res = updater.check_and_update_satellite(orb_pos=orb_pos, sat_name=sat_name, force=True, auto_save=True, allow_web=True)
        added = res.get("added", [])
        resolved_name = res.get("satellite_name", sat_name)
        if added:
            self._ai_pending = {"slot": slot, "orb_pos": res["orbital_pos"], "added": added, "sat_name": resolved_name}
            preview = ", ".join(["{0} {1} {2}".format(tp["frequency"], tp["pol_label"], tp["symbol_rate"]) for tp in added[:4]])
            msg = (
                "AI & Global Web discovered {0} new transponder(s) on {1} ({2}):\n"
                "{3}\n\n"
                "Updated satellites.xml automatically. Scan these new transponders now?"
            ).format(len(added), resolved_name, res.get("source", "global-web"), preview)
            self.session.openWithCallback(self._confirm_ai_tp_scan, MessageBox, e2str(msg), MessageBox.TYPE_YESNO)
        else:
            all_tps = updater.get_satellite_transponders(orb_pos)
            self._ai_pending = {"slot": slot, "orb_pos": res["orbital_pos"], "added": all_tps, "sat_name": resolved_name}
            msg = (
                "AI verified all {0} modern transponders for {1} in satellites.xml.\n\n"
                "Scan all {0} verified transponders for channels now?"
            ).format(len(all_tps), resolved_name)
            self.session.openWithCallback(self._confirm_ai_tp_scan, MessageBox, e2str(msg), MessageBox.TYPE_YESNO)

    def _confirm_ai_tp_scan(self, confirmed):
        pending = getattr(self, "_ai_pending", None)
        self._ai_pending = None
        if not confirmed or not pending:
            return
        try:
            from Screens.ServiceScan import ServiceScan
            updater = TransponderAIUpdater()
            tlist = updater.build_tlist_for_transponders(pending["orb_pos"], pending["added"])
            if not tlist:
                return
            try:
                BouquetManager().snapshot_services()
            except Exception:
                pass
            prev_svc = None
            try:
                if hasattr(self.session.nav, "getCurrentlyPlayingServiceOrGroup"):
                    prev_svc = self.session.nav.getCurrentlyPlayingServiceOrGroup()
                elif hasattr(self.session.nav, "getCurrentlyPlayingServiceReference"):
                    prev_svc = self.session.nav.getCurrentlyPlayingServiceReference()
            except Exception:
                prev_svc = None
            self._prev_service = prev_svc
            try:
                self.session.postScanService = prev_svc
            except Exception:
                pass
            try:
                self.session.nav.stopService()
            except Exception:
                pass
            flags = BlindScanEngine(BlindScanConfig(orbital_pos=pending["orb_pos"], network_search=True)).build_enigma2_scan_flags()
            self.session.openWithCallback(
                self._on_ai_direct_scan_finished,
                ServiceScan,
                [{"transponders": tlist, "feid": pending["slot"], "flags": flags}],
            )
        except Exception as err:
            self.session.open(MessageBox, e2str("Scan error: {0}".format(err)), MessageBox.TYPE_ERROR)

    def _on_ai_direct_scan_finished(self, answer=None):
        try:
            if hasattr(self.session, "postScanService"):
                delattr(self.session, "postScanService")
        except Exception:
            pass
        if getattr(self, "_prev_service", None) is not None:
            try:
                cur = None
                if hasattr(self.session.nav, "getCurrentlyPlayingServiceOrGroup"):
                    cur = self.session.nav.getCurrentlyPlayingServiceOrGroup()
                elif hasattr(self.session.nav, "getCurrentlyPlayingServiceReference"):
                    cur = self.session.nav.getCurrentlyPlayingServiceReference()
                if not cur:
                    self.session.nav.playService(self._prev_service)
            except Exception:
                pass
            self._prev_service = None
        BouquetManager().reload_enigma2_db()
        self.session.openWithCallback(
            self._open_favs_if_yes,
            MessageBox,
            e2str(_("Scan finished! Open Interactive Favorites Builder now?")),
            MessageBox.TYPE_YESNO,
        )

    def _open_favs_if_yes(self, confirmed):
        if confirmed:
            self.session.open(SatMasterBouquetBuilderScreen)

    def _on_settings_closed(self, saved=False):
        if saved:
            self["key_red"].setText(e2str(_("Exit")))
            self["key_green"].setText(e2str(_("Open")))
            self["key_yellow"].setText(e2str(_("Quick Backup")))
            self["key_blue"].setText(e2str(_("OTA Update")))
            self._build_menu()

    def run_quick_backup(self):
        try:
            archive = BackupRestoreManager().create_backup(label="quick")
            self.session.open(MessageBox, e2str("Backup saved to:\n{0}".format(archive)), MessageBox.TYPE_INFO)
        except Exception as err:
            self.session.open(MessageBox, e2str("Backup failed: {0}".format(err)), MessageBox.TYPE_ERROR)

    def check_ota_now(self, silent_if_latest=False):
        try:
            repo = config.plugins.satmasterpro.github_repo.value
            fb_url = config.plugins.satmasterpro.ai_feed_url.value
            info = OTAUpdater(repo=repo, current_version=PLUGIN_VERSION, fallback_url=fb_url).check_for_updates()
            notes = clean_ota_changelog(info.get("changelog") or "")
            if info.get("update_available"):
                self._pending_ota_info = info
                ipk_url = info.get("ipk_url", "")
                if ".ipk" in ipk_url.lower():
                    msg = (
                        "New SatMaster Pro mizou1984 update v{0} is available ({1})!\n\n"
                        "{2}\n\nDownload and install update now?"
                    ).format(info["latest_version"], info.get("source", "online"), notes or "Bug fixes and improvements.")
                    self.session.openWithCallback(self._on_ota_install_confirmed, MessageBox, e2str(msg), MessageBox.TYPE_YESNO)
                else:
                    self.session.open(
                        MessageBox,
                        e2str("New update v{0} detected ({1})!\n\n{2}".format(
                            info["latest_version"], info.get("source", "github"), notes
                        )),
                        MessageBox.TYPE_INFO,
                    )
            elif silent_if_latest:
                try:
                    svc_count = BouquetManager().parse_lamedb_services()
                    self["status"].setText(e2str("lamedb: {0} services · v{1} Up to Date".format(svc_count, PLUGIN_VERSION)))
                except Exception:
                    pass
            elif info.get("repo_not_found"):
                msg = (
                    "SatMaster Pro mizou1984 v{0} (Up to Date Locally)\n\n"
                    "No GitHub Release is published yet at:\n"
                    "github.com/{1}\n\n"
                    "Push your package to GitHub (auto-release runs on main) or update 'GitHub OTA Repository' in Settings."
                ).format(PLUGIN_VERSION, repo)
                self.session.open(MessageBox, e2str(msg), MessageBox.TYPE_INFO)
            elif info.get("network_error"):
                self.session.open(MessageBox, e2str("OTA check could not connect: {0}".format(info["network_error"])), MessageBox.TYPE_ERROR)
            else:
                self.session.open(MessageBox, e2str("You are running the latest version ({0}).".format(PLUGIN_VERSION)), MessageBox.TYPE_INFO)
        except Exception as err:
            if not silent_if_latest:
                self.session.open(MessageBox, e2str("OTA check failed: {0}".format(err)), MessageBox.TYPE_ERROR)

    def _on_ota_install_confirmed(self, confirmed):
        info = getattr(self, "_pending_ota_info", None)
        self._pending_ota_info = None
        if not confirmed or not info:
            return
        ok, detail = OTAUpdater(
            repo=config.plugins.satmasterpro.github_repo.value,
            current_version=PLUGIN_VERSION,
            fallback_url=config.plugins.satmasterpro.ai_feed_url.value,
        ).install_ipk_from_url(info.get("ipk_url", ""))
        if ok:
            latest_v = info.get("latest_version", PLUGIN_VERSION)
            msg = "{0}\n\nRestart Enigma2 GUI now to activate v{1}?".format(detail, latest_v)
            self.session.openWithCallback(self._confirm_restart_after_ota, MessageBox, e2str(msg), MessageBox.TYPE_YESNO)
        else:
            self.session.open(MessageBox, e2str(detail), MessageBox.TYPE_ERROR)

    def _confirm_restart_after_ota(self, confirmed):
        if not confirmed:
            return
        try:
            from Screens.Standby import TryQuitMainloop
            self.session.open(TryQuitMainloop, 3)
        except Exception:
            os.system("(init 4 && sleep 2 && init 3) >/dev/null 2>&1 &")

    def show_diagnostics(self):
        import sys
        svc_count = BouquetManager().parse_lamedb_services()
        sat_count = len(SatelliteManager().load_satellites())
        msg = (
            "SatMaster Pro mizou1984 v{0}\nImage: {1}\nPython: {2}.{3}\n"
            "Satellites in XML: {4}\nServices in lamedb: {5}\n"
            "Backup Dir: {6}"
        ).format(
            PLUGIN_VERSION,
            self.image_name,
            sys.version_info[0],
            sys.version_info[1],
            sat_count,
            svc_count,
            BackupRestoreManager().backup_dir,
        )
        self.session.open(MessageBox, e2str(msg), MessageBox.TYPE_INFO)


def auto_start_ota_check(reason, **kwargs):
    if reason == 0 and "session" in kwargs:
        session = kwargs["session"]
        timer = eTimer()

        def _launch_periodic_tp_scan(updater, slot, orb_pos, added_tps, sat_name):
            from Screens.ServiceScan import ServiceScan
            tlist = updater.build_tlist_for_transponders(orb_pos, added_tps)
            if not tlist:
                return
            try:
                BouquetManager().snapshot_services()
            except Exception:
                pass
            prev_svc = None
            try:
                if hasattr(session.nav, "getCurrentlyPlayingServiceOrGroup"):
                    prev_svc = session.nav.getCurrentlyPlayingServiceOrGroup()
                elif hasattr(session.nav, "getCurrentlyPlayingServiceReference"):
                    prev_svc = session.nav.getCurrentlyPlayingServiceReference()
            except Exception:
                prev_svc = None
            try:
                session.postScanService = prev_svc
            except Exception:
                pass
            try:
                session.nav.stopService()
            except Exception:
                pass
            flags = BlindScanEngine(BlindScanConfig(orbital_pos=orb_pos, network_search=True)).build_enigma2_scan_flags()

            def _on_periodic_scan_done(ans=None):
                try:
                    if hasattr(session, "postScanService"):
                        delattr(session, "postScanService")
                except Exception:
                    pass
                if prev_svc is not None:
                    try:
                        session.nav.playService(prev_svc)
                    except Exception:
                        pass
                try:
                    res_org = BouquetManager().auto_organize_all_bouquets(
                        sort_mode=config.plugins.satmasterpro.sort_mode.value,
                        zero_junk=bool(config.plugins.satmasterpro.zero_junk.value),
                        smart_dedup=bool(config.plugins.satmasterpro.smart_dedup.value),
                        keep_dup_backup=bool(config.plugins.satmasterpro.keep_dup_backup.value),
                        per_satellite=bool(config.plugins.satmasterpro.bouquets_per_sat.value),
                    )
                    session.open(
                        MessageBox,
                        e2str("SatMaster Pro mizou1984: Synced {0} -> {1} channels updated ({2} New Finds).".format(sat_name, res_org["total_kept"], len(res_org["new_finds"]))),
                        MessageBox.TYPE_INFO,
                        timeout=8,
                    )
                except Exception:
                    pass

            session.openWithCallback(
                _on_periodic_scan_done,
                ServiceScan,
                [{"transponders": tlist, "feid": slot, "flags": flags}],
            )

        def _check():
            if config.plugins.satmasterpro.auto_ota.value:
                try:
                    repo = config.plugins.satmasterpro.github_repo.value
                    fb_url = config.plugins.satmasterpro.ai_feed_url.value
                    info = OTAUpdater(repo=repo, current_version=PLUGIN_VERSION, fallback_url=fb_url).check_for_updates()
                    if info.get("update_available"):
                        session.open(
                            MessageBox,
                            e2str("SatMaster Pro mizou1984 update {0} is available online!".format(info["latest_version"])),
                            MessageBox.TYPE_INFO,
                            timeout=10,
                        )
                except Exception:
                    pass

            interval_h = int(getattr(config.plugins.satmasterpro, "sync_interval_hours", None).value or 24)
            if config.plugins.satmasterpro.auto_tp_update.value and interval_h > 0:
                try:
                    from Components.NimManager import nimmanager
                    updater = TransponderAIUpdater(feed_url=config.plugins.satmasterpro.ai_feed_url.value)
                    sat_targets = []
                    seen_orb = set()
                    for idx in nimmanager.getNimListOfType("DVB-S"):
                        for sat in (nimmanager.getSatListForNim(idx) or []):
                            orb = int(sat[0])
                            if orb not in seen_orb:
                                seen_orb.add(orb)
                                sat_targets.append((int(idx), orb, str(sat[1])))
                    if not sat_targets:
                        sat_targets = [(0, -70, "Nilesat 7.0W")]

                    for slot, orb_pos, sat_name in sat_targets:
                        if not updater.is_sync_due(orb_pos, interval_h):
                            continue
                        res = updater.check_and_update_satellite(
                            orb_pos=orb_pos,
                            sat_name=sat_name,
                            force=False,
                            auto_save=True,
                            allow_web=True,
                        )
                        added = res.get("added", [])
                        if added:
                            auto_mode = getattr(config.plugins.satmasterpro, "auto_scan_new_tp", None)
                            if auto_mode and auto_mode.value == "auto":
                                _launch_periodic_tp_scan(updater, slot, res["orbital_pos"], added, res.get("satellite_name", sat_name))
                            else:
                                first = added[0]
                                msg = (
                                    "SatMaster Pro mizou1984 Global Sync:\n"
                                    "{0} new transponder(s) on {1} (e.g. {2} {3} {4}).\n\n"
                                    "Added to satellites.xml automatically. Scan new frequencies now?"
                                ).format(len(added), res.get("satellite_name", sat_name), first["frequency"], first["pol_label"], first["symbol_rate"])

                                def _on_auto_prompt(ok, u=updater, sl=slot, o=res["orbital_pos"], a=added, sn=res.get("satellite_name", sat_name)):
                                    if ok:
                                        _launch_periodic_tp_scan(u, sl, o, a, sn)

                                session.openWithCallback(_on_auto_prompt, MessageBox, e2str(msg), MessageBox.TYPE_YESNO)
                            break
                except Exception:
                    pass

            try:
                timer.start(3600000, True)
            except Exception:
                pass

        connect_timer(timer, _check)
        timer.start(15000, True)


def main(session, **kwargs):
    session.open(SatMasterMainScreen)


def Plugins(**kwargs):
    return [
        PluginDescriptor(
            name=e2str("SatMaster Pro mizou1984"),
            description=e2str("Blind Scan, Auto Channel Sorter, Favorite Bouquets, Backups & OTA"),
            where=[PluginDescriptor.WHERE_PLUGINMENU, PluginDescriptor.WHERE_EXTENSIONSMENU],
            icon="plugin.png",
            fnc=main,
        ),
        PluginDescriptor(
            where=[PluginDescriptor.WHERE_SESSIONSTART],
            fnc=auto_start_ota_check,
        ),
    ]
