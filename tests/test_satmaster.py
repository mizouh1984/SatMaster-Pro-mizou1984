# -*- coding: utf-8 -*-
import os
import shutil
import tempfile
import unittest
import sys

PLUGIN_ROOT = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "usr", "lib", "enigma2", "python", "Plugins", "Extensions")
)
if PLUGIN_ROOT not in sys.path:
    sys.path.insert(0, PLUGIN_ROOT)

from SatMasterPro import set_plugin_language, _
from SatMasterPro.CompatLayer import e2str
from SatMasterPro.BlindScanEngine import BlindScanConfig, BlindScanEngine
from SatMasterPro.BouquetManager import BouquetManager
from SatMasterPro.SatelliteManager import SatelliteManager
from SatMasterPro.BackupRestore import BackupRestoreManager
from SatMasterPro.OTAUpdater import is_newer_version, parse_semver
from SatMasterPro.TransponderAIUpdater import TransponderAIUpdater


class TestSatMasterProSuite(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_builtin_multilang_translations(self):
        set_plugin_language("ar")
        self.assertEqual(_("Start Scan"), "بدء البحث")
        set_plugin_language("fr")
        self.assertEqual(_("Start Scan"), "Lancer Scan")
        set_plugin_language("en")

    def test_e2str_conversion(self):
        self.assertEqual(e2str("SatMaster"), "SatMaster")
        self.assertEqual(e2str(None), "")

    def test_blind_scan_frequency_grid_and_dedup(self):
        cfg = BlindScanConfig(freq_start=11700, freq_end=11720, step_mhz=10, polarizations=("H", "V"))
        engine = BlindScanEngine(cfg)
        grid = engine.build_frequency_grid()
        self.assertEqual(len(grid), 6)
        self.assertTrue(engine.deduplicate_transponder(11747, "V", 27500))
        self.assertFalse(engine.deduplicate_transponder(11747, "V", 27500))

    def test_lamedb_v4_parsing_and_bouquets(self):
        lamedb_path = os.path.join(self.tmp_dir, "lamedb")
        with open(lamedb_path, "w") as f:
            f.write("eDVB services /4/\ntransponders\nend\nservices\n0101:00820000:0514:013e:25:0\nbeIN Sports 4K\np:beIN,C:0604\n0102:00820000:0514:013e:25:0\nMBC 2 HD\np:MBC Group\nend\n")
        bm = BouquetManager(base_dir=self.tmp_dir)
        svcs = bm.parse_lamedb_services_list()
        self.assertEqual(len(svcs), 2)
        self.assertEqual(svcs[0]["category"], "Sports")
        self.assertEqual(svcs[1]["category"], "Movies")
        grouped = bm.group_into_auto_bouquets(svcs, ["Sports", "Movies"])
        self.assertEqual(len(grouped["Sports"]), 1)
        self.assertEqual(len(grouped["Movies"]), 1)

    def test_satellites_xml_roundtrip(self):
        xml_path = os.path.join(self.tmp_dir, "satellites.xml")
        sm = SatelliteManager(xml_path=xml_path)
        sample = [{
            "name": "Nilesat 7.0W",
            "position": -70,
            "flags": 1,
            "transponders": [{"frequency": 11747, "symbol_rate": 27500, "polarization": 1, "fec_inner": 4, "system": 0, "modulation": 1}],
        }]
        sm.save_satellites(sample)
        loaded = sm.load_satellites()
        self.assertEqual(len(loaded), 1)
        self.assertEqual(loaded[0]["position"], -70)

    def test_backup_and_restore_archive(self):
        e2_dir = os.path.join(self.tmp_dir, "enigma2")
        tb_dir = os.path.join(self.tmp_dir, "tuxbox")
        bk_dir = os.path.join(self.tmp_dir, "backups")
        os.makedirs(e2_dir)
        os.makedirs(tb_dir)
        with open(os.path.join(e2_dir, "lamedb"), "w") as f:
            f.write("eDVB services /4/\n")
        with open(os.path.join(tb_dir, "satellites.xml"), "w") as f:
            f.write("<satellites/>")

        mgr = BackupRestoreManager(e2_dir, tb_dir, bk_dir)
        archive = mgr.create_backup("unit")
        self.assertTrue(os.path.exists(archive))

        os.remove(os.path.join(e2_dir, "lamedb"))
        mgr.restore_backup(archive)
        self.assertTrue(os.path.exists(os.path.join(e2_dir, "lamedb")))

    def test_ota_semver_comparison(self):
        self.assertEqual(parse_semver("v2.5.1"), (2, 5, 1))
        self.assertTrue(is_newer_version("v2.6.0", "2.5.0"))
        self.assertFalse(is_newer_version("2.5.0", "2.5.0"))

    def test_enigma2_tlist_uses_correct_tuple_indices_and_stream_filters(self):
        import types
        class DummySatParm(object):
            Inversion_Unknown = 2
            FEC_Auto = 0
            System_DVB_S = 0
            System_DVB_S2 = 1
            Modulation_QPSK = 1
            Modulation_8PSK = 2
            RollOff_alpha_0_35 = 0
            RollOff_Auto = 3
            Pilot_Unknown = 2
            No_Stream_Id_Filter = -1
            PLS_Gold = 1
            PLS_Default_Gold_Code = 0
            No_T2MI_PLP_Id = -1
            T2MI_Default_Pid = 4096
            def __init__(self):
                self.is_id = 0
                self.t2mi_plp_id = 0
        dummy_enigma = types.ModuleType("enigma")
        dummy_enigma.eDVBFrontendParametersSatellite = DummySatParm
        old_enigma = sys.modules.get("enigma")
        sys.modules["enigma"] = dummy_enigma
        try:
            cfg = BlindScanConfig(orbital_pos=-70, freq_start=11700, freq_end=11850, step_mhz=3)
            engine = BlindScanEngine(cfg)
            # Standard NimManager tuple: (freq, sr, pol, fec, inversion, orb_pos, sys, mod, rolloff, pilot)
            nim_tps = [(11747000, 27500000, 1, 3, 2, -70, 1, 2, 0, 2)]
            tlist_exact = engine.build_enigma2_tlist(nim_tps=nim_tps, expand_blind=False, use_native_initial=False, accurate_probe=False)
            self.assertEqual(len(tlist_exact), 1)
            self.assertEqual(tlist_exact[0].system, 1)
            self.assertEqual(tlist_exact[0].modulation, 2)
            self.assertEqual(tlist_exact[0].orbital_position, -70)
            self.assertEqual(tlist_exact[0].is_id, -1)
            self.assertEqual(tlist_exact[0].t2mi_plp_id, -1)

            # With accurate_probe=True + extra_tps: keeps nim_tps + adds FEC_Auto probe + merges extra_tps
            extra = [{"frequency": 11843, "polarization": "H", "symbolRate": 27500, "system": "DVB-S2", "modulation": "8PSK"}]
            tlist_merged = engine.build_enigma2_tlist(nim_tps=nim_tps, extra_tps=extra, expand_blind=False, use_native_initial=False, accurate_probe=True)
            freqs = sorted(set(p.frequency // 1000 for p in tlist_merged))
            self.assertEqual(freqs, [11747, 11843])
            self.assertIn(0, [p.fec for p in tlist_merged])
        finally:
            if old_enigma is not None:
                sys.modules["enigma"] = old_enigma
            else:
                del sys.modules["enigma"]

    def test_blind_sweep_respects_fine_3mhz_step(self):
        import types
        class DummySatParm(object):
            Inversion_Unknown = 2
            FEC_Auto = 0
            System_DVB_S = 0
            System_DVB_S2 = 1
            Modulation_QPSK = 1
            Modulation_8PSK = 2
            RollOff_alpha_0_35 = 0
            RollOff_Auto = 3
            Pilot_Unknown = 2
            No_Stream_Id_Filter = -1
            PLS_Gold = 1
            PLS_Default_Gold_Code = 0
            No_T2MI_PLP_Id = -1
            T2MI_Default_Pid = 4096
        dummy_enigma = types.ModuleType("enigma")
        dummy_enigma.eDVBFrontendParametersSatellite = DummySatParm
        old_enigma = sys.modules.get("enigma")
        sys.modules["enigma"] = dummy_enigma
        try:
            cfg = BlindScanConfig(orbital_pos=-70, freq_start=11840, freq_end=11846, step_mhz=3, polarizations=("H",))
            engine = BlindScanEngine(cfg)
            tlist = engine.build_enigma2_tlist(nim_tps=[], expand_blind=True, use_native_initial=False)
            freqs = sorted(set(p.frequency // 1000 for p in tlist))
            self.assertEqual(freqs, [11840, 11843, 11846])
        finally:
            if old_enigma is not None:
                sys.modules["enigma"] = old_enigma
            else:
                del sys.modules["enigma"]

    def test_plugin_assigns_postScanService_before_ServiceScan(self):
        plugin_path = os.path.join(PLUGIN_ROOT, "SatMasterPro", "plugin.py")
        with open(plugin_path, "rb") as f:
            src = f.read().decode("utf-8", "replace")
        # Every ServiceScan open path must assign postScanService to prevent AttributeError in ServiceScan.keySave
        self.assertGreaterEqual(src.count("postScanService"), 5)

    def test_ai_transponder_updater_inserts_new_modern_transponders(self):
        xml_path = os.path.join(self.tmp_dir, "satellites.xml")
        cache_xml = os.path.join(self.tmp_dir, "global_cache.xml")
        sync_state = os.path.join(self.tmp_dir, "sync_state.json")
        sm = SatelliteManager(xml_path=xml_path)
        sm.save_satellites([{
            "name": "Nilesat 7.0W",
            "position": -70,
            "flags": 1,
            "transponders": [{"frequency": 11747, "symbol_rate": 27500, "polarization": 1, "fec_inner": 4, "system": 0, "modulation": 1}],
        }])
        updater = TransponderAIUpdater(xml_path=xml_path, feed_url="", cache_xml_path=cache_xml, sync_state_path=sync_state)
        res1 = updater.check_and_update_satellite(orb_pos=-70, sat_name="Nilesat 7.0W", auto_save=True, allow_web=False)
        self.assertGreaterEqual(len(res1["added"]), 1)
        # Running a second time must find zero new transponders because XML was updated automatically
        res2 = updater.check_and_update_satellite(orb_pos=-70, sat_name="Nilesat 7.0W", auto_save=True, allow_web=False)
        self.assertEqual(len(res2["added"]), 0)

    def test_global_xml_and_kingofsat_parsers(self):
        from SatMasterPro.TransponderAIUpdater import (
            parse_global_satellites_xml_text,
            parse_kingofsat_html,
            format_kingofsat_pos,
        )
        self.assertEqual(format_kingofsat_pos(-70), "7W")
        self.assertEqual(format_kingofsat_pos(130), "13E")
        self.assertEqual(format_kingofsat_pos(3530), "7W")

        sample_xml = '''<satellites>
            <sat name="Nilesat 201 (7.0W)" flags="1" position="-70">
                <transponder frequency="11747000" symbol_rate="27500000" polarization="1" fec_inner="3" system="1" modulation="2"/>
                <transponder frequency="12322000" symbol_rate="30000000" polarization="1" fec_inner="3" system="1" modulation="2"/>
            </sat>
        </satellites>'''
        xml_tps = parse_global_satellites_xml_text(sample_xml, 3530)
        self.assertEqual(len(xml_tps), 2)
        self.assertEqual(xml_tps[0]["frequency"], 11747)
        self.assertEqual(xml_tps[1]["symbolRate"], 30000)

        sample_kos = '''<table><tr><td>11747.00</td><td>V</td><td>QPSK</td><td>27500 5/6</td></tr>
            <tr><td>12476.00</td><td>H</td><td>8PSK</td><td>29900 3/4</td></tr></table>'''
        kos_tps = parse_kingofsat_html(sample_kos, "7W")
        self.assertEqual(len(kos_tps), 2)
        self.assertEqual((kos_tps[1]["frequency"], kos_tps[1]["polarization"], kos_tps[1]["symbolRate"]), (12476, "H", 29900))

    def test_periodic_sync_due_and_mark_synced(self):
        sync_state = os.path.join(self.tmp_dir, "sync_state.json")
        updater = TransponderAIUpdater(sync_state_path=sync_state)
        self.assertTrue(updater.is_sync_due(-70, 24))
        updater.mark_synced(-70)
        self.assertFalse(updater.is_sync_due(-70, 24))
        self.assertFalse(updater.is_sync_due(-70, 0))

    def test_wide_blind_sweep_stays_compact_and_skips_known_tps(self):
        import types
        class DummySatParm(object):
            Inversion_Unknown = 2
            FEC_Auto = 0
            System_DVB_S = 0
            System_DVB_S2 = 1
            Modulation_QPSK = 1
            Modulation_8PSK = 2
            RollOff_alpha_0_35 = 0
            RollOff_Auto = 3
            Pilot_Unknown = 2
            No_Stream_Id_Filter = -1
            PLS_Gold = 1
            PLS_Default_Gold_Code = 0
            No_T2MI_PLP_Id = -1
            T2MI_Default_Pid = 4096
        dummy_enigma = types.ModuleType("enigma")
        dummy_enigma.eDVBFrontendParametersSatellite = DummySatParm
        old_enigma = sys.modules.get("enigma")
        sys.modules["enigma"] = dummy_enigma
        try:
            cfg = BlindScanConfig(orbital_pos=-70, freq_start=10700, freq_end=12750, step_mhz=3, polarizations=("H", "V"))
            engine = BlindScanEngine(cfg)
            extra = [
                {"frequency": 11747, "polarization": "V", "symbolRate": 27500, "system": "DVB-S2", "modulation": "8PSK"},
                {"frequency": 11843, "polarization": "H", "symbolRate": 27500, "system": "DVB-S2", "modulation": "8PSK"},
            ]
            tlist = engine.build_enigma2_tlist(nim_tps=[], extra_tps=extra, expand_blind=True, use_native_initial=False)
            # Must stay compact (< 550 TPs -> finishes in minutes, NOT 6800 TPs!)
            self.assertLess(len(tlist), 550)
            self.assertTrue(all(p.fec == 0 for p in tlist))
        finally:
            if old_enigma is not None:
                sys.modules["enigma"] = old_enigma
            else:
                del sys.modules["enigma"]

    def test_smart_regex_categorizer_and_zero_junk_filter(self):
        bm = BouquetManager(base_dir=self.tmp_dir)
        self.assertEqual(bm.infer_category("SSC 1 HD"), "Sports")
        self.assertEqual(bm.infer_category("Alkass Four HD"), "Sports")
        self.assertEqual(bm.infer_category("Movistar Liga de Campeones"), "Sports")
        self.assertEqual(bm.infer_category("Service 1", caids=["2600"]), "Feeds")

        channels = [
            {"sid": "1", "tsid": "1", "namespace": "82", "name": "SSC 1 HD", "provider": "SSC", "stype": 25, "caids": []},
            {"sid": "2", "tsid": "1", "namespace": "82", "name": "Test Service", "provider": "Test", "stype": 1, "caids": []},
            {"sid": "3", "tsid": "1", "namespace": "82", "name": "OTA Data", "provider": "Humax", "stype": 12, "caids": []},
            {"sid": "4", "tsid": "1", "namespace": "82", "name": "OSN Movies Action", "provider": "OSN", "stype": 25, "caids": ["0668"]},
            {"sid": "5", "tsid": "1", "namespace": "82", "name": "Service 1", "provider": "DSNG", "stype": 25, "caids": ["2600"]},
        ]
        cleaned, removed = bm.filter_junk_services(channels, ignore_data_test=True, ignore_closed_ca=True)
        self.assertEqual(removed, 3)
        self.assertEqual([c["name"] for c in cleaned], ["SSC 1 HD", "Service 1"])

    def test_smart_deduplication_prefers_higher_res_and_snr(self):
        bm = BouquetManager(base_dir=self.tmp_dir)
        channels = [
            {"sid": "1", "tsid": "1", "namespace": "82", "name": "Al Jazeera SD", "resolution": "SD", "snr_db": 10.5, "encrypted": False, "category": "News"},
            {"sid": "2", "tsid": "2", "namespace": "82", "name": "Al Jazeera HD", "resolution": "Full HD", "snr_db": 14.8, "encrypted": False, "category": "News"},
            {"sid": "3", "tsid": "3", "namespace": "82", "name": "beIN Sports HD", "resolution": "HD", "snr_db": 12.1, "encrypted": False, "category": "Sports"},
            {"sid": "4", "tsid": "4", "namespace": "82", "name": "beIN Sports HD", "resolution": "HD", "snr_db": 15.2, "encrypted": False, "category": "Sports"},
        ]
        kept, dups = bm.smart_deduplicate_channels(channels)
        self.assertEqual(len(kept), 2)
        self.assertEqual(len(dups), 2)
        self.assertEqual(kept[0]["sid"], "2")
        self.assertEqual(kept[1]["sid"], "4")

    def test_live_feeds_hunter_biss_tandberg_and_tlist(self):
        import types
        class DummySatParm(object):
            Inversion_Unknown = 2
            FEC_Auto = 0
            System_DVB_S2 = 1
            Modulation_8PSK = 2
            RollOff_alpha_0_35 = 0
            Pilot_Unknown = 2
            No_Stream_Id_Filter = -1
            PLS_Gold = 1
            PLS_Default_Gold_Code = 0
            No_T2MI_PLP_Id = -1
            T2MI_Default_Pid = 4096
        dummy_enigma = types.ModuleType("enigma")
        dummy_enigma.eDVBFrontendParametersSatellite = DummySatParm
        old_enigma = sys.modules.get("enigma")
        sys.modules["enigma"] = dummy_enigma
        try:
            cfg = BlindScanConfig(orbital_pos=70, freq_start=11000, freq_end=11020, step_mhz=10)
            engine = BlindScanEngine(cfg)
            nim_tps = [(11000000, 27500000, 0), (11010000, 7200000, 0)]
            tlist = engine.build_feeds_hunter_tlist(nim_tps=nim_tps)
            srs = set(p.symbol_rate for p in tlist)
            self.assertNotIn(27500000, srs)
            self.assertIn(7200000, srs)
        finally:
            if old_enigma is not None:
                sys.modules["enigma"] = old_enigma
            else:
                del sys.modules["enigma"]

        bm = BouquetManager(base_dir=self.tmp_dir)
        sig_biss = bm.inspect_feed_signature({"name": "Ch-01", "provider": "EBU", "caids": ["2600"], "encrypted": True, "stype": 25})
        self.assertTrue(sig_biss["is_feed"])
        self.assertEqual(sig_biss["caid_label"], "BISS (2600)")
        self.assertEqual(sig_biss["chroma"], "4:2:2")

    def test_new_finds_detection_compares_previous_lamedb(self):
        bm = BouquetManager(base_dir=self.tmp_dir)
        prev = [{"sid": "1", "namespace": "82", "tsid": "10", "onid": "1", "name": "MBC 1 HD"}]
        bm.snapshot_services(prev)
        curr = [
            {"sid": "1", "namespace": "82", "tsid": "10", "onid": "1", "name": "MBC 1 HD"},
            {"sid": "1", "namespace": "82", "tsid": "11", "onid": "1", "name": "MBC 1 HD"},
            {"sid": "9", "namespace": "82", "tsid": "20", "onid": "1", "name": "SSC Extra 1 HD"},
        ]
        finds = bm.detect_new_finds(curr)
        self.assertEqual(len(finds), 2)
        self.assertEqual(finds[0]["new_reason"], "moved")
        self.assertEqual(finds[1]["new_reason"], "new")

    def test_nim_tps_priority_preserves_dvbs_qpsk_and_kingofsat_system_detection(self):
        import types
        from SatMasterPro.TransponderAIUpdater import parse_kingofsat_html
        class DummySatParm(object):
            Inversion_Unknown = 2
            FEC_Auto = 0
            System_DVB_S = 0
            System_DVB_S2 = 1
            Modulation_QPSK = 1
            Modulation_8PSK = 2
            RollOff_alpha_0_35 = 0
            RollOff_Auto = 3
            Pilot_Unknown = 2
            No_Stream_Id_Filter = -1
            PLS_Gold = 1
            PLS_Default_Gold_Code = 0
            No_T2MI_PLP_Id = -1
            T2MI_Default_Pid = 4096
        dummy_enigma = types.ModuleType("enigma")
        dummy_enigma.eDVBFrontendParametersSatellite = DummySatParm
        old_enigma = sys.modules.get("enigma")
        sys.modules["enigma"] = dummy_enigma
        try:
            cfg = BlindScanConfig(orbital_pos=-70, freq_start=11700, freq_end=12000)
            engine = BlindScanEngine(cfg)
            nim_tps = [(11747000, 27500000, 1, 3, 2, -70, 0, 1, 0, 2)]
            extra_tps = [{"frequency": 11747, "polarization": "V", "symbolRate": 27500, "system": "DVB-S2", "modulation": "8PSK"}]
            tlist = engine.build_enigma2_tlist(nim_tps=nim_tps, extra_tps=extra_tps, expand_blind=False, use_native_initial=False, accurate_probe=False)
            # nim_tps DVB-S QPSK must come first and keep its DVB-S QPSK parameters
            self.assertEqual(tlist[0].system, 0)
            self.assertEqual(tlist[0].modulation, 1)

            sample_html = '''<table>
                <tr><td>11747.00</td><td>V</td><td>DVB-S</td><td>QPSK</td><td>27500 5/6</td></tr>
                <tr><td>11843.00</td><td>H</td><td>DVB-S2</td><td>8PSK</td><td>27500 3/4</td></tr>
            </table>'''
            parsed = parse_kingofsat_html(sample_html, "7W")
            self.assertEqual(parsed[0]["system"], "DVB-S")
            self.assertEqual(parsed[0]["modulation"], "QPSK")
            self.assertEqual(parsed[1]["system"], "DVB-S2")
            self.assertEqual(parsed[1]["modulation"], "8PSK")
        finally:
            if old_enigma is not None:
                sys.modules["enigma"] = old_enigma
            else:
                del sys.modules["enigma"]

    def test_per_satellite_bouquets_and_global_catalog_sync_v3(self):
        from SatMasterPro import PLUGIN_VERSION
        self.assertEqual(PLUGIN_VERSION, "3.5.1")

        xml_path = os.path.join(self.tmp_dir, "satellites.xml")
        sm = SatelliteManager(xml_path=xml_path)
        sm.save_satellites([
            {"name": "Astra 4A (4.8E)", "position": 48, "flags": 1, "transponders": []},
            {"name": "Express-80 (80.0E)", "position": 800, "flags": 1, "transponders": []},
        ])
        updater = TransponderAIUpdater(xml_path=xml_path)
        sync_res = updater.sync_all_global_satellites(allow_web=False)
        self.assertGreater(sync_res["total_satellites"], 15)

        lamedb_path = os.path.join(self.tmp_dir, "lamedb")
        with open(lamedb_path, "w") as f:
            f.write(
                "eDVB services /4/\ntransponders\nend\nservices\n"
                "0101:00820000:0514:013e:25:0\nRAI 1 HD\np:RAI\n"
                "0102:0dca0000:0514:013e:25:0\nbeIN Sports 1 HD\np:beIN\n"
                "0103:03200000:0514:013e:25:0\nExpress Cinema\np:Telekarta\nend\n"
            )
        bm = BouquetManager(base_dir=self.tmp_dir, sat_xml_path=xml_path)
        svcs = bm.parse_lamedb_services_list()
        self.assertEqual(svcs[0]["sat_label"], "Hotbird 13.0E")
        self.assertEqual(svcs[1]["sat_label"], "Nilesat 7.0W")
        self.assertEqual(svcs[2]["sat_label"], "Express-80 80.0E")

        org = bm.auto_organize_all_bouquets(per_satellite=True)
        self.assertEqual(org["satellites_count"], 3)
        self.assertTrue(any("hotbird_13_0e" in f for f in org["written_files"]))
        self.assertTrue(any("nilesat_7_0w" in f for f in org["written_files"]))
        self.assertTrue(any("express_80_80_0e" in f for f in org["written_files"]))

    def test_ota_404_falls_back_gracefully_without_crashing(self):
        from SatMasterPro import OTAUpdater as ota_mod
        from SatMasterPro.CompatLayer import HTTPError

        orig_get = ota_mod.http_get_json
        orig_raw = ota_mod.OTAUpdater._try_github_raw_branch
        try:
            def _raise_404(url, timeout=8):
                raise HTTPError(url, 404, "Not Found", {}, None)

            ota_mod.http_get_json = _raise_404
            ota_mod.OTAUpdater._try_github_raw_branch = lambda self: None
            updater = ota_mod.OTAUpdater(repo="mizou1984/unreleased-repo", current_version="3.5.1", fallback_url="")
            res = updater.check_for_updates()
            self.assertFalse(res["update_available"])
            self.assertTrue(res["repo_not_found"])
            self.assertEqual(res["latest_version"], "3.5.1")

            # Also verify tags fallback detects newer tag when /releases/latest returns 404
            def _releases_404_tags_ok(url, timeout=8):
                if url.endswith("/releases/latest"):
                    raise HTTPError(url, 404, "Not Found", {}, None)
                if url.endswith("/tags"):
                    return [{"name": "v3.6.0"}]
                return {}

            ota_mod.http_get_json = _releases_404_tags_ok
            res_tag = updater.check_for_updates()
            self.assertTrue(res_tag["update_available"])
            self.assertEqual(res_tag["latest_version"], "3.6.0")
            self.assertEqual(res_tag["source"], "github-tags")
        finally:
            ota_mod.http_get_json = orig_get
            ota_mod.OTAUpdater._try_github_raw_branch = orig_raw

    def test_blue_button_and_startup_auto_ota_wired(self):
        plugin_path = os.path.join(PLUGIN_ROOT, "SatMasterPro", "plugin.py")
        with open(plugin_path, "rb") as f:
            src = f.read().decode("utf-8", "replace")
        self.assertIn('"blue": self.check_ota_now', src)
        self.assertIn('_("OTA Update")', src)
        self.assertIn("_auto_check_ota_on_enter", src)
        self.assertIn("silent_if_latest=True", src)

    def test_clean_changelog_and_pure_python_ipk_fallback_installer(self):
        import io
        import tarfile
        from SatMasterPro.OTAUpdater import clean_ota_changelog, extract_ipk_data_to_root

        dirty = "### SatMaster Pro v3.5.1\n- **Full HD** update\n```sh\nwget [link](https://example.com)\n```\n- Clean line"
        cleaned = clean_ota_changelog(dirty)
        self.assertNotIn("###", cleaned)
        self.assertNotIn("**", cleaned)
        self.assertNotIn("```", cleaned)
        self.assertIn("SatMaster Pro v3.5.1", cleaned)

        tar_buf = io.BytesIO()
        with tarfile.open(fileobj=tar_buf, mode="w:gz") as tf:
            payload_py = b"# v3.5.1\nPLUGIN_VERSION = '3.5.1'\n"
            ti = tarfile.TarInfo("./usr/lib/enigma2/python/Plugins/Extensions/SatMasterPro/__init__.py")
            ti.size = len(payload_py)
            ti.mode = 0o755
            tf.addfile(ti, io.BytesIO(payload_py))
        data_gz = tar_buf.getvalue()

        def _ar_entry(name, data):
            hdr = (name.ljust(16)[:16] + "1700000000  0     0     100644  " + str(len(data)).ljust(10)[:10] + "`\n").encode("ascii")
            return hdr + data + (b"\n" if len(data) % 2 == 1 else b"")

        ipk_bytes = b"!<arch>\n" + _ar_entry("debian-binary", b"2.0\n") + _ar_entry("data.tar.gz", data_gz)

        stale_cache = os.path.join(self.tmp_dir, "usr", "lib", "enigma2", "python", "Plugins", "Extensions", "SatMasterPro", "__pycache__")
        os.makedirs(stale_cache)
        with open(os.path.join(stale_cache, "__init__.cpython-311.pyc"), "wb") as sf:
            sf.write(b"stale")

        installed_files = extract_ipk_data_to_root(ipk_bytes, root_dir=self.tmp_dir)
        self.assertEqual(installed_files, 1)
        self.assertFalse(os.path.exists(stale_cache))
        installed_init = os.path.join(self.tmp_dir, "usr", "lib", "enigma2", "python", "Plugins", "Extensions", "SatMasterPro", "__init__.py")
        with open(installed_init, "rb") as rf:
            self.assertIn(b"3.5.1", rf.read())

    def test_no_public_github_store_in_receiver_plugin(self):
        plugin_path = os.path.join(PLUGIN_ROOT, "SatMasterPro", "plugin.py")
        with open(plugin_path, "rb") as f:
            src = f.read().decode("utf-8", "replace")
        self.assertNotIn("SatMasterGitHubStoreScreen", src)
        self.assertNotIn("SatMasterAddGitHubRepoScreen", src)
        self.assertNotIn('"github_store"', src)

    def test_kingofsat_ini_parser_and_multi_sr_retention(self):
        from SatMasterPro.TransponderAIUpdater import parse_kingofsat_ini

        sample_ini = """[SATTYPE]
1=0800
2=Express 80
[DVB]
0=4
1=10981,V,44950,23,S2,QPSK
2=11481,H,45000,23,S2,QPSK
3=11481,V,45000,23,S2,QPSK
4=3675,R,33483,78,S2,8PSK
5=12522,H,1667,34,S2,16APSK
"""
        parsed = parse_kingofsat_ini(sample_ini, "80E")
        self.assertEqual(len(parsed), 5)
        self.assertEqual(parsed[0]["symbolRate"], 44950)
        self.assertEqual(parsed[0]["fec"], "2/3")
        self.assertEqual(parsed[3]["frequency"], 3675)
        self.assertEqual(parsed[3]["polarization"], "R")
        self.assertEqual(parsed[4]["symbolRate"], 1667)
        self.assertEqual(parsed[4]["modulation"], "16APSK")

        xml_path = os.path.join(self.tmp_dir, "satellites.xml")
        sm = SatelliteManager(xml_path=xml_path)
        sm.save_satellites([{
            "name": "Astra 4A",
            "position": 48,
            "flags": 1,
            "transponders": [
                {"frequency": 11766, "symbol_rate": 27500, "polarization": 0, "fec_inner": 3, "system": 0, "modulation": 1},
            ],
        }])
        updater = TransponderAIUpdater(xml_path=xml_path)
        res = updater.check_and_update_satellite(orb_pos=48, sat_name="Astra 4A", auto_save=True, allow_web=False)
        added_keys = set((t["frequency"], t["pol_label"], t["symbol_rate"]) for t in res["added"])
        self.assertIn((11766, "H", 30000), added_keys)

    def test_ai_update_filters_to_tuner_satellites_only(self):
        plugin_path = os.path.join(PLUGIN_ROOT, "SatMasterPro", "plugin.py")
        with open(plugin_path, "rb") as f:
            src = f.read().decode("utf-8", "replace")
        self.assertIn("def _collect_tuner_satellites", src)
        self.assertIn("tuner_sats = self._collect_tuner_satellites()", src)
        self.assertIn("ALL_TUNER", src)

    def test_pro_fullhd_skins_valid_and_widgets_bound(self):
        import xml.etree.ElementTree as ET
        import re as _re

        plugin_path = os.path.join(PLUGIN_ROOT, "SatMasterPro", "plugin.py")
        with open(plugin_path, "rb") as f:
            src = f.read().decode("utf-8", "replace")

        fullhd_screens = [
            "SatMasterMainScreen",
            "SatMasterBlindScanScreen",
            "SatMasterFeedsHunterScreen",
            "SatMasterBouquetBuilderScreen",
            "SatMasterChannelPickerScreen",
            "SatMasterSatelliteScreen",
            "SatMasterBackupScreen",
            "SatMasterSettingsScreen",
        ]
        for sname in fullhd_screens:
            self.assertIn('size="1920,1080"', src)
            m = _re.search(
                r'class ' + sname + r'\([^)]+\):\s+skin = """(.*?)"""(.*?)(?=\n# ---|\nclass |\ndef |$)',
                src,
                _re.S,
            )
            self.assertIsNotNone(m, "Missing skin block for " + sname)
            root = ET.fromstring(m.group(1).strip())
            self.assertEqual(root.attrib.get("size"), "1920,1080", sname)
            class_body = m.group(2)
            for w in root.findall("widget"):
                wname = w.attrib.get("name")
                if wname:
                    if wname == "config" and "ConfigListScreen.__init__" in class_body:
                        continue
                    self.assertIn('self["' + wname + '"]', class_body, sname + " missing widget " + wname)

        m_modal = _re.search(
            r'class SatMasterAddTransponderScreen\([^)]+\):\s+skin = """(.*?)"""(.*?)(?=\n# ---|\nclass |$)',
            src,
            _re.S,
        )
        self.assertIsNotNone(m_modal)
        modal_root = ET.fromstring(m_modal.group(1).strip())
        for w in modal_root.findall("widget"):
            wname = w.attrib.get("name")
            if wname:
                if wname == "config" and "ConfigListScreen.__init__" in m_modal.group(2):
                    continue
                self.assertIn('self["' + wname + '"]', m_modal.group(2))


if __name__ == "__main__":
    unittest.main()
