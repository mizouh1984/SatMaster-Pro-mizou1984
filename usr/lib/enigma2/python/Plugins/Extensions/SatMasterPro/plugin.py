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
from .OTAUpdater import OTAUpdater
from .TransponderAIUpdater import TransponderAIUpdater, BUILTIN_SATELLITE_CATALOG_NAMES, normalize_orb_pos

DEFAULT_GITHUB_REPO = "mizouh1984/SatMaster-Pro-mizou1984"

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
    default=e2str(DEFAULT_GITHUB_REPO), fixed_size=False
)

# Auto-migrate legacy repository setting if stored in /etc/enigma2/settings
if not config.plugins.satmasterpro.github_repo.value or "satmaster-team" in config.plugins.satmasterpro.github_repo.value:
    config.plugins.satmasterpro.github_repo.value = e2str(DEFAULT_GITHUB_REPO)
    try:
        config.plugins.satmasterpro.github_repo.save()
    except Exception:
        pass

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
                "yellow": self.open
