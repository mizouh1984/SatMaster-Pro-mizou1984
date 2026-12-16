# -*- coding: utf-8 -*-
"""
BlindScanEngine.py
Builds real Enigma2 eDVBFrontendParametersSatellite scan lists for ServiceScan,
plus Ku/C-Band frequency step generation and transponder deduplication.
"""
from __future__ import print_function, unicode_literals


class BlindScanConfig(object):
    def __init__(
        self,
        orbital_pos=-70,
        freq_start=10700,
        freq_end=12750,
        step_mhz=10,
        polarizations=("H", "V"),
        min_sr=1000,
        max_sr=45000,
        fta_only=False,
        clear_before_scan=False,
        network_search=True,
    ):
        self.orbital_pos = int(orbital_pos)
        self.freq_start = int(freq_start)
        self.freq_end = int(freq_end)
        self.step_mhz = max(1, int(step_mhz))
        self.polarizations = tuple(polarizations)
        self.min_sr = int(min_sr)
        self.max_sr = int(max_sr)
        self.fta_only = bool(fta_only)
        self.clear_before_scan = bool(clear_before_scan)
        self.network_search = bool(network_search)


class BlindScanEngine(object):
    def __init__(self, config):
        self.config = config
        self.discovered_transponders = []
        self.discovered_services = []
        self._seen_tp_keys = set()

    def build_frequency_grid(self):
        """Generates ordered (frequency_mhz, polarization) tuples for the sweep."""
        grid = []
        freq = self.config.freq_start
        while freq <= self.config.freq_end:
            for pol in self.config.polarizations:
                grid.append((freq, pol))
            freq += self.config.step_mhz
        return grid

    def deduplicate_transponder(self, frequency_mhz, polarization, symbol_rate):
        """Prevents duplicate nearby transponder locks within +-2 MHz tolerance."""
        bucket_freq = int(round(frequency_mhz / 2.0) * 2)
        key = (self.config.orbital_pos, bucket_freq, polarization, int(symbol_rate))
        if key in self._seen_tp_keys:
            return False
        self._seen_tp_keys.add(key)
        return True

    def register_found_service(self, service):
        """Filters FTA/encrypted services and stores normalized service metadata."""
        if self.config.fta_only and service.get("encrypted", False):
            return False
        self.discovered_services.append(service)
        return True

    def build_enigma2_scan_flags(self):
        """Computes eComponentScan flags bitmask for real hardware scanning."""
        flags = 0
        try:
            from enigma import eComponentScan
            if self.config.network_search:
                flags |= eComponentScan.scanNetworkSearch
            if self.config.clear_before_scan:
                flags |= eComponentScan.scanRemoveServices
            if self.config.fta_only:
                flags |= eComponentScan.scanOnlyFree
        except Exception:
            pass
        return flags

    def build_enigma2_tlist(
        self,
        nim_tps=None,
        expand_blind=False,
        use_native_initial=True,
        extra_tps=None,
        accurate_probe=False,
        use_auto_fec=True,
    ):
        """
        Builds a fast, deduplicated list of eDVBFrontendParametersSatellite objects for ServiceScan.
        Normalizes FEC_Auto + RollOff_Auto so a single entry per (freq_mhz, pol) locks reliably in ~1-2 min
        without 2x probing bloat. Blind sweep skips +-6 MHz around known transponders on full bands.
        """
        from enigma import eDVBFrontendParametersSatellite

        tlist = []
        seen = set()
        seen_freq_pol = set()
        real_anchors = []

        inv_unknown = getattr(eDVBFrontendParametersSatellite, "Inversion_Unknown", 2)
        fec_auto = getattr(eDVBFrontendParametersSatellite, "FEC_Auto", 0)
        sys_dvbs = getattr(eDVBFrontendParametersSatellite, "System_DVB_S", 0)
        sys_dvbs2 = getattr(eDVBFrontendParametersSatellite, "System_DVB_S2", 1)
        mod_qpsk = getattr(eDVBFrontendParametersSatellite, "Modulation_QPSK", 1)
        mod_8psk = getattr(eDVBFrontendParametersSatellite, "Modulation_8PSK", 2)
        rolloff_35 = getattr(eDVBFrontendParametersSatellite, "RollOff_alpha_0_35", 0)
        rolloff_auto = getattr(eDVBFrontendParametersSatellite, "RollOff_Auto", rolloff_35)
        pilot_unknown = getattr(eDVBFrontendParametersSatellite, "Pilot_Unknown", 2)
        no_is_id = getattr(eDVBFrontendParametersSatellite, "No_Stream_Id_Filter", -1)
        pls_gold = getattr(eDVBFrontendParametersSatellite, "PLS_Gold", 1)
        pls_default_code = getattr(eDVBFrontendParametersSatellite, "PLS_Default_Gold_Code", 0)
        no_t2mi_plp = getattr(eDVBFrontendParametersSatellite, "No_T2MI_PLP_Id", -1)
        t2mi_default_pid = getattr(eDVBFrontendParametersSatellite, "T2MI_Default_Pid", 4096)

        def _make_parm(
            freq_khz,
            sr_hz,
            pol_idx,
            fec_idx=fec_auto,
            inv_idx=inv_unknown,
            orb_pos=None,
            sys_idx=sys_dvbs,
            mod_idx=mod_qpsk,
            rolloff_idx=rolloff_auto,
            pilot_idx=pilot_unknown,
            is_id_val=no_is_id,
            pls_mode_val=pls_gold,
            pls_code_val=pls_default_code,
            t2mi_plp_val=no_t2mi_plp,
            t2mi_pid_val=t2mi_default_pid,
        ):
            parm = eDVBFrontendParametersSatellite()
            parm.frequency = int(freq_khz)
            parm.symbol_rate = int(sr_hz)
            parm.polarisation = int(pol_idx)
            parm.fec = int(fec_auto if use_auto_fec else fec_idx)
            parm.inversion = int(inv_idx)
            parm.orbital_position = int(orb_pos if orb_pos is not None else self.config.orbital_pos)
            parm.system = int(sys_idx)
            parm.modulation = int(mod_idx)
            if hasattr(parm, "rolloff"):
                parm.rolloff = int(rolloff_idx)
            if hasattr(parm, "pilot"):
                parm.pilot = int(pilot_idx)
            if hasattr(parm, "is_id"):
                parm.is_id = int(is_id_val)
            if hasattr(parm, "pls_mode"):
                parm.pls_mode = int(pls_mode_val)
            if hasattr(parm, "pls_code"):
                parm.pls_code = int(pls_code_val)
            if hasattr(parm, "t2mi_plp_id"):
                parm.t2mi_plp_id = int(t2mi_plp_val)
            if hasattr(parm, "t2mi_pid"):
                parm.t2mi_pid = int(t2mi_pid_val)
            return parm

        def _pol_allowed(pol_idx):
            pol_char = "H" if pol_idx == 0 else "V" if pol_idx == 1 else "L" if pol_idx == 2 else "R"
            if pol_char in ("H", "V"):
                return pol_char in self.config.polarizations
            return True

        def _add_parm(parm, record_anchor=True):
            freq_khz = int(getattr(parm, "frequency", 0))
            sr_hz = int(getattr(parm, "symbol_rate", 0))
            pol_idx = int(getattr(parm, "polarisation", 0))
            sys_idx = int(getattr(parm, "system", 0))
            mod_idx = int(getattr(parm, "modulation", 1))
            fec_idx = int(getattr(parm, "fec", fec_auto))
            freq_mhz = freq_khz // 1000
            fp_bucket = (freq_mhz, pol_idx, sys_idx)
            if not accurate_probe and fp_bucket in seen_freq_pol:
                return False
            key = (freq_mhz, sr_hz // 1000, pol_idx, sys_idx, mod_idx, fec_idx)
            if key in seen:
                return False
            seen.add(key)
            seen_freq_pol.add(fp_bucket)
            tlist.append(parm)
            if record_anchor:
                real_anchors.append((freq_mhz, sr_hz, pol_idx, sys_idx))
            return True

        orb_main = int(self.config.orbital_pos)
        orb_alt = (orb_main - 3600) if orb_main > 1800 else ((3600 + orb_main) if orb_main < 0 else orb_main)

        # 1. Prioritize exact NimManager / hardware satellites.xml transponders FIRST so real DVB-S/S2 params lock cleanly
        if nim_tps:
            for tp in nim_tps:
                if len(tp) < 4:
                    continue
                freq_khz = int(tp[0])
                freq_mhz = freq_khz // 1000
                if freq_mhz < self.config.freq_start or freq_mhz > self.config.freq_end:
                    continue
                pol_idx = int(tp[2])
                if not _pol_allowed(pol_idx):
                    continue
                sr_hz = int(tp[1])
                fec_idx = int(tp[3])
                inv_idx = int(tp[4]) if len(tp) > 4 else inv_unknown
                orb_pos = int(tp[5]) if len(tp) > 5 else orb_main
                sys_idx = int(tp[6]) if len(tp) > 6 else sys_dvbs
                mod_idx = int(tp[7]) if len(tp) > 7 else (mod_8psk if sys_idx == sys_dvbs2 else mod_qpsk)
                rolloff_idx = int(tp[8]) if len(tp) > 8 else rolloff_35
                pilot_idx = int(tp[9]) if len(tp) > 9 else pilot_unknown
                is_id_val = int(tp[10]) if len(tp) > 10 else no_is_id
                pls_mode_val = int(tp[11]) if len(tp) > 11 else pls_gold
                pls_code_val = int(tp[12]) if len(tp) > 12 else pls_default_code
                t2mi_plp_val = int(tp[13]) if len(tp) > 13 else no_t2mi_plp
                t2mi_pid_val = int(tp[14]) if len(tp) > 14 else t2mi_default_pid

                _add_parm(
                    _make_parm(
                        freq_khz,
                        sr_hz,
                        pol_idx,
                        fec_idx,
                        inv_idx,
                        orb_pos,
                        sys_idx,
                        mod_idx,
                        rolloff_idx,
                        pilot_idx,
                        is_id_val,
                        pls_mode_val,
                        pls_code_val,
                        t2mi_plp_val,
                        t2mi_pid_val,
                    )
                )
                if accurate_probe and (fec_idx != fec_auto or sys_idx != sys_dvbs2):
                    _add_parm(
                        _make_parm(
                            freq_khz,
                            sr_hz,
                            pol_idx,
                            fec_auto,
                            inv_unknown,
                            orb_pos,
                            sys_dvbs2,
                            mod_8psk,
                            rolloff_35,
                        )
                    )

        # 2. Merge satellites.xml & Global Web / AI extra_tps (preserving both DVB-S and DVB-S2 without overwriting nim_tps)
        if extra_tps:
            for tp in extra_tps:
                raw_freq = int(tp.get("frequency", 0))
                freq_mhz = (raw_freq // 1000) if raw_freq > 100000 else raw_freq
                if freq_mhz < self.config.freq_start or freq_mhz > self.config.freq_end:
                    continue
                pol_raw = tp.get("polarization", 0)
                if isinstance(pol_raw, int):
                    pol_idx = pol_raw
                else:
                    pol_up = str(pol_raw).upper()
                    pol_idx = 1 if pol_up.startswith("V") else (2 if pol_up.startswith("L") else (3 if pol_up.startswith("R") else 0))
                if not _pol_allowed(pol_idx):
                    continue
                raw_sr = int(tp.get("symbolRate") or tp.get("symbol_rate") or 27500)
                sr_hz = raw_sr if raw_sr > 100000 else (raw_sr * 1000)
                sys_raw = tp.get("system", 0)
                if isinstance(sys_raw, int):
                    sys_idx = sys_raw
                else:
                    sys_idx = sys_dvbs2 if "S2" in str(sys_raw).upper() else sys_dvbs
                mod_raw = tp.get("modulation")
                if isinstance(mod_raw, int):
                    mod_idx = mod_raw
                elif mod_raw:
                    mod_up = str(mod_raw).upper()
                    if "8PSK" in mod_up:
                        mod_idx = mod_8psk
                    elif "16APSK" in mod_up:
                        mod_idx = 4
                    elif "32APSK" in mod_up:
                        mod_idx = 5
                    else:
                        mod_idx = mod_qpsk
                else:
                    mod_idx = mod_8psk if sys_idx == sys_dvbs2 else mod_qpsk

                _add_parm(
                    _make_parm(
                        freq_mhz * 1000,
                        sr_hz,
                        pol_idx,
                        fec_auto,
                        inv_unknown,
                        orb_main,
                        sys_idx,
                        mod_idx,
                        rolloff_35,
                    )
                )

        # 3. Pull Enigma2 native ScanSetup.getInitialTransponderList for any remaining entries
        if use_native_initial:
            try:
                from Screens.ScanSetup import getInitialTransponderList
                for candidate_orb in (orb_main, orb_alt):
                    native_raw = []
                    ret = getInitialTransponderList(native_raw, candidate_orb)
                    if not native_raw and isinstance(ret, (list, tuple)):
                        native_raw = list(ret)
                    for parm in native_raw:
                        freq_mhz = int(getattr(parm, "frequency", 0)) // 1000
                        if freq_mhz < self.config.freq_start or freq_mhz > self.config.freq_end:
                            continue
                        pol_idx = int(getattr(parm, "polarisation", 0))
                        if not _pol_allowed(pol_idx):
                            continue
                        if use_auto_fec:
                            try:
                                parm.fec = int(fec_auto)
                            except Exception:
                                pass
                        _add_parm(parm)
            except Exception:
                pass

        # 4. Smart Gap Blind Sweep: skips +-6 MHz around known TPs and caps wide sweeps so scans finish in minutes
        if expand_blind or not tlist:
            pol_map = {"H": 0, "V": 1}
            freq = self.config.freq_start
            band_span = max(0, int(self.config.freq_end) - int(self.config.freq_start))
            if band_span > 400:
                step = max(8, int(self.config.step_mhz))
                gap_tol = 6
                sweep_profiles = [(sys_dvbs2, mod_8psk, 27500000)]
            else:
                step = max(2, int(self.config.step_mhz))
                gap_tol = 1
                sweep_profiles = [
                    (sys_dvbs2, mod_8psk, 27500000),
                    (sys_dvbs, mod_qpsk, 27500000),
                ]

            while freq <= self.config.freq_end:
                for pol in self.config.polarizations:
                    pol_idx = pol_map.get(pol, 0)
                    # Skip grid point if a real known transponder on the same polarity is nearby
                    covered = False
                    for a_freq, _a_sr, a_pol, _a_sys in real_anchors:
                        if a_pol == pol_idx and abs(a_freq - freq) <= gap_tol:
                            covered = True
                            break
                    if covered:
                        continue
                    for sys_idx, mod_idx, sr_hz in sweep_profiles:
                        _add_parm(
                            _make_parm(
                                freq * 1000,
                                sr_hz,
                                pol_idx,
                                fec_auto,
                                inv_unknown,
                                orb_main,
                                sys_idx,
                                mod_idx,
                                rolloff_auto,
                            ),
                            record_anchor=False,
                        )
                freq += step

        return tlist

    def build_feeds_hunter_tlist(self, nim_tps=None):
        """
        Live Feeds Hunter mode:
        Targets unusual low/high feed symbol rates (3200, 4800, 5000, 7200, 7500, 9874, 14400, 15000, 34000, 40000)
        across feed sub-bands (10950-11200, 11450-11700, 12500-12750) while skipping commercial 27500/30000 DTH muxes.
        """
        from enigma import eDVBFrontendParametersSatellite

        tlist = []
        seen = set()
        inv_unknown = getattr(eDVBFrontendParametersSatellite, "Inversion_Unknown", 2)
        fec_auto = getattr(eDVBFrontendParametersSatellite, "FEC_Auto", 0)
        sys_dvbs2 = getattr(eDVBFrontendParametersSatellite, "System_DVB_S2", 1)
        mod_8psk = getattr(eDVBFrontendParametersSatellite, "Modulation_8PSK", 2)
        rolloff_35 = getattr(eDVBFrontendParametersSatellite, "RollOff_alpha_0_35", 0)
        pilot_unknown = getattr(eDVBFrontendParametersSatellite, "Pilot_Unknown", 2)
        no_is_id = getattr(eDVBFrontendParametersSatellite, "No_Stream_Id_Filter", -1)
        pls_gold = getattr(eDVBFrontendParametersSatellite, "PLS_Gold", 1)
        pls_default_code = getattr(eDVBFrontendParametersSatellite, "PLS_Default_Gold_Code", 0)
        no_t2mi_plp = getattr(eDVBFrontendParametersSatellite, "No_T2MI_PLP_Id", -1)
        t2mi_default_pid = getattr(eDVBFrontendParametersSatellite, "T2MI_Default_Pid", 4096)

        def _make_feed_parm(freq_khz, sr_hz, pol_idx):
            parm = eDVBFrontendParametersSatellite()
            parm.frequency = int(freq_khz)
            parm.symbol_rate = int(sr_hz)
            parm.polarisation = int(pol_idx)
            parm.fec = int(fec_auto)
            parm.inversion = int(inv_unknown)
            parm.orbital_position = int(self.config.orbital_pos)
            parm.system = int(sys_dvbs2)
            parm.modulation = int(mod_8psk)
            if hasattr(parm, "rolloff"):
                parm.rolloff = int(rolloff_35)
            if hasattr(parm, "pilot"):
                parm.pilot = int(pilot_unknown)
            if hasattr(parm, "is_id"):
                parm.is_id = int(no_is_id)
            if hasattr(parm, "pls_mode"):
                parm.pls_mode = int(pls_gold)
            if hasattr(parm, "pls_code"):
                parm.pls_code = int(pls_default_code)
            if hasattr(parm, "t2mi_plp_id"):
                parm.t2mi_plp_id = int(no_t2mi_plp)
            if hasattr(parm, "t2mi_pid"):
                parm.t2mi_pid = int(t2mi_default_pid)
            return parm

        pol_map = {"H": 0, "V": 1}
        commercial_srs = set((27500000, 30000000, 22000000, 29900000))

        # Keep existing non-commercial feed TPs from nimmanager if present
        if nim_tps:
            for tp in nim_tps:
                if len(tp) < 3:
                    continue
                freq_khz = int(tp[0])
                sr_hz = int(tp[1])
                pol_idx = int(tp[2])
                if sr_hz in commercial_srs:
                    continue
                if sr_hz <= 18000000 or sr_hz >= 33000000:
                    key = (freq_khz, sr_hz, pol_idx)
                    if key not in seen:
                        seen.add(key)
                        tlist.append(_make_feed_parm(freq_khz, sr_hz, pol_idx))

        # Sweep known live feed sub-bands with typical DSNG / SNG symbol rates
        feed_bands = ((10950, 11200), (11450, 11700), (12500, 12750))
        feed_srs = (4800000, 7200000, 7500000, 9874000, 14400000, 34000000)
        step = max(6, int(self.config.step_mhz))
        for b_start, b_end in feed_bands:
            lo = max(b_start, self.config.freq_start)
            hi = min(b_end, self.config.freq_end)
            freq = lo
            while freq <= hi:
                for pol in self.config.polarizations:
                    pol_idx = pol_map.get(pol, 0)
                    for sr_hz in feed_srs:
                        key = (freq * 1000, sr_hz, pol_idx)
                        if key not in seen:
                            seen.add(key)
                            tlist.append(_make_feed_parm(freq * 1000, sr_hz, pol_idx))
                freq += step

        return tlist
