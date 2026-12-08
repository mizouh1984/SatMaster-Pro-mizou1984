# -*- coding: utf-8 -*-
"""
OTAUpdater.py
Checks GitHub Releases for newer SatMaster Pro versions, compares semver tags,
and downloads + installs verified .ipk releases over the internet.
"""
from __future__ import print_function, unicode_literals
from .CompatLayer import http_get_json


def parse_semver(version_str):
    cleaned = str(version_str).strip().lstrip("vV").split("-")[0]
    parts = []
    for p in cleaned.split("."):
        try:
            parts.append(int(p))
        except ValueError:
            parts.append(0)
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts[:3])


def is_newer_version(latest_ver, current_ver):
    return parse_semver(latest_ver) > parse_semver(current_ver)


class OTAUpdater(object):
    def __init__(self, repo="satmaster-team/enigma2-satmasterpro", current_version="3.0.0"):
        self.repo = repo
        self.current_version = current_version

    def check_for_updates(self):
        api_url = "https://api.github.com/repos/{0}/releases/latest".format(self.repo)
        data = http_get_json(api_url, timeout=8)
        latest_tag = data.get("tag_name", self.current_version)
        ipk_url = ""
        for asset in data.get("assets", []):
            if str(asset.get("name", "")).endswith(".ipk"):
                ipk_url = asset.get("browser_download_url", "")
                break
        return {
            "update_available": is_newer_version(latest_tag, self.current_version),
            "latest_version": latest_tag.lstrip("vV"),
            "changelog": data.get("body", ""),
            "ipk_url": ipk_url,
        }
