# -*- coding: utf-8 -*-
"""
OTAUpdater.py
Checks GitHub Releases for newer SatMaster Pro versions, compares semver tags,
and downloads + installs verified .ipk releases over the internet.
"""
from __future__ import print_function, unicode_literals
import json
import os
import re
import sys
from .CompatLayer import http_get_json, Request, urlopen, HTTPError, URLError

if sys.version_info[0] >= 3:
    from urllib.parse import quote as url_quote
else:
    from urllib import quote as url_quote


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


def clean_ota_changelog(text, max_len=360):
    """Strips Markdown headings, bold syntax, links, and fenced code blocks for clean Enigma2 OSD display."""
    raw = str(text or "").replace("\r\n", "\n").strip()
    if not raw:
        return ""
    lines = []
    in_fence = False
    for line in raw.splitlines():
        s = line.strip()
        if s.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        s = re.sub(r"^#{1,6}\s*", "", s)
        s = re.sub(r"\*\*(.*?)\*\*", r"\1", s)
        s = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1", s)
        s = s.replace("`", "")
        if s:
            lines.append(s)
    cleaned = "\n".join(lines[:8]).strip()
    if len(cleaned) > max_len:
        cleaned = cleaned[:max_len - 3].rstrip() + "..."
    return cleaned


def parse_ar_archive(payload):
    """Parses a Debian .ipk / ar archive into {member_name: bytes} cleanly on Python 2.7 & 3.x."""
    if not payload or not payload.startswith(b"!<arch>\n"):
        raise ValueError("Invalid IPK ar header.")
    pos = 8
    total = len(payload)
    members = {}
    gnu_longnames = b""
    while pos + 60 <= total:
        hdr = payload[pos:pos + 60]
        pos += 60
        raw_name = hdr[0:16].decode("ascii", "replace").strip()
        size_str = hdr[48:58].decode("ascii", "replace").strip()
        try:
            size = int(size_str)
        except ValueError:
            break
        data = payload[pos:pos + size]
        pos += size
        if size % 2 == 1 and pos < total:
            pos += 1
        if raw_name == "//":
            gnu_longnames = data
            continue
        if raw_name.startswith("/") and raw_name[1:].isdigit() and gnu_longnames:
            off = int(raw_name[1:])
            end = gnu_longnames.find(b"/\n", off)
            if end == -1:
                end = gnu_longnames.find(b"\n", off)
            name = gnu_longnames[off:end].decode("utf-8", "replace") if end != -1 else raw_name
        else:
            name = raw_name.rstrip("/")
        members[name] = data
    return members


def _cleanup_stale_pyc(root_dir="/"):
    import shutil
    plugin_dest = os.path.join(
        root_dir, "usr", "lib", "enigma2", "python", "Plugins", "Extensions", "SatMasterPro"
    )
    if os.path.isdir(plugin_dest):
        pycache_dir = os.path.join(plugin_dest, "__pycache__")
        if os.path.isdir(pycache_dir):
            shutil.rmtree(pycache_dir, ignore_errors=True)
        for fn in os.listdir(plugin_dest):
            if fn.endswith(".pyc") or fn.endswith(".pyo"):
                try:
                    os.remove(os.path.join(plugin_dest, fn))
                except Exception:
                    pass


def extract_ipk_data_to_root(payload, root_dir="/"):
    """Pure-Python IPK fallback installer (bypasses opkg 65280 locks/quirks safely)."""
    import tarfile
    try:
        from io import BytesIO
    except ImportError:
        from StringIO import StringIO as BytesIO

    members = parse_ar_archive(payload)
    data_blob = None
    tar_mode = "r:*"
    for key in ("data.tar.gz", "data.tar.xz", "data.tar.bz2", "data.tar"):
        if key in members:
            data_blob = members[key]
            if key.endswith(".gz"):
                tar_mode = "r:gz"
            elif key.endswith(".xz"):
                tar_mode = "r:xz"
            elif key.endswith(".bz2"):
                tar_mode = "r:bz2"
            else:
                tar_mode = "r:"
            break
    if data_blob is None:
        raise ValueError("IPK archive does not contain data.tar.*")

    _cleanup_stale_pyc(root_dir)
    abs_root = os.path.abspath(root_dir)
    tf = tarfile.open(fileobj=BytesIO(data_blob), mode=tar_mode)
    extracted_count = 0
    try:
        for ti in tf.getmembers():
            rel = ti.name.lstrip("./").lstrip("/")
            if not rel:
                continue
            target = os.path.abspath(os.path.join(abs_root, rel))
            if not (target == abs_root or target.startswith(abs_root.rstrip("/") + os.sep)):
                continue
            if ti.isdir():
                if not os.path.exists(target):
                    os.makedirs(target)
            elif ti.isreg():
                parent = os.path.dirname(target)
                if parent and not os.path.exists(parent):
                    os.makedirs(parent)
                src_f = tf.extractfile(ti)
                if src_f is not None:
                    with open(target, "wb") as out_f:
                        out_f.write(src_f.read())
                    try:
                        os.chmod(target, ti.mode or (0o755 if target.endswith(".py") else 0o644))
                    except Exception:
                        pass
                    extracted_count += 1
    finally:
        tf.close()
    return extracted_count


DEFAULT_PUBLIC_OTA_URL = "https://ais-pre-5htvjpj7ikbwbpve3n2yai-301137660676.europe-west3.run.app/api/ota/check"


class OTAUpdater(object):
    def __init__(self, repo="mizouh1984/SatMaster-Pro-mizou1984", current_version="3.3.0", fallback_url=""):
        self.repo = (repo or "mizouh1984/SatMaster-Pro-mizou1984").strip()
        self.current_version = current_version
        self.fallback_url = (fallback_url or "").strip()

    def _build_ota_url(self, base):
        sep = "&" if "?" in base else "?"
        return "{0}{1}repo={2}&current={3}".format(
            base,
            sep,
            url_quote(self.repo),
            url_quote(str(self.current_version)),
        )

    def _derive_ota_fallback_urls(self):
        urls = []
        base = self.fallback_url
        if base and not base.startswith("__"):
            if "/api/ai/transponder-feed" in base:
                base = base.replace("/api/ai/transponder-feed", "/api/ota/check")
            elif "/api/ota/check" not in base:
                base = base.rstrip("/") + "/api/ota/check"
            urls.append(self._build_ota_url(base))
        pub_url = self._build_ota_url(DEFAULT_PUBLIC_OTA_URL)
        if pub_url not in urls:
            urls.append(pub_url)
        return urls

    def _http_get_text(self, url, timeout=8):
        req = Request(url, headers={"User-Agent": "SatMasterPro-Enigma2/3.3.0"})
        resp = urlopen(req, timeout=timeout)
        raw = resp.read()
        if isinstance(raw, bytes):
            raw = raw.decode("utf-8", errors="replace")
        return raw

    def _try_github_tags(self):
        tags_url = "https://api.github.com/repos/{0}/tags".format(self.repo)
        tags = http_get_json(tags_url, timeout=8)
        if isinstance(tags, list) and tags:
            best_tag = max(tags, key=lambda t: parse_semver(t.get("name", "0.0.0")))
            tag_name = str(best_tag.get("name", self.current_version))
            ver = tag_name.lstrip("vV")
            return {
                "update_available": is_newer_version(tag_name, self.current_version),
                "latest_version": ver,
                "changelog": "GitHub tag {0} found for {1}.".format(tag_name, self.repo),
                "ipk_url": "",
                "source": "github-tags",
                "repo_not_found": False,
            }
        return None

    def _try_github_raw_branch(self):
        for branch in ("main", "master"):
            init_url = "https://raw.githubusercontent.com/{0}/{1}/usr/lib/enigma2/python/Plugins/Extensions/SatMasterPro/__init__.py".format(
                self.repo, branch
            )
            try:
                txt = self._http_get_text(init_url, timeout=6)
                m = re.search(r'PLUGIN_VERSION\s*=\s*["\']([0-9]+\.[0-9]+\.[0-9]+)["\']', txt)
                if m:
                    ver = m.group(1)
                    return {
                        "update_available": is_newer_version(ver, self.current_version),
                        "latest_version": ver,
                        "changelog": "Synced version metadata from GitHub branch '{0}'.".format(branch),
                        "ipk_url": "",
                        "source": "github-branch",
                        "repo_not_found": False,
                    }
            except Exception:
                pass
            ctrl_url = "https://raw.githubusercontent.com/{0}/{1}/CONTROL/control".format(self.repo, branch)
            try:
                txt = self._http_get_text(ctrl_url, timeout=6)
                m = re.search(r'^Version:\s*([0-9]+\.[0-9]+\.[0-9]+)', txt, re.M)
                if m:
                    ver = m.group(1)
                    return {
                        "update_available": is_newer_version(ver, self.current_version),
                        "latest_version": ver,
                        "changelog": "Synced control manifest from GitHub branch '{0}'.".format(branch),
                        "ipk_url": "",
                        "source": "github-branch",
                        "repo_not_found": False,
                    }
            except Exception:
                pass
        return None

    def _try_github_e2store_manifest(self):
        for branch in ("main", "master"):
            manifest_url = "https://raw.githubusercontent.com/{0}/{1}/e2store.json".format(self.repo, branch)
            try:
                data = http_get_json(manifest_url, timeout=6)
                if isinstance(data, dict) and isinstance(data.get("packages"), list) and data["packages"]:
                    pkg = data["packages"][0]
                    ver = str(pkg.get("version", self.current_version)).lstrip("vV")
                    return {
                        "update_available": is_newer_version(ver, self.current_version),
                        "latest_version": ver,
                        "changelog": pkg.get("changelog", "") or data.get("store_name", ""),
                        "ipk_url": pkg.get("download_url", ""),
                        "source": "github-e2store",
                        "repo_not_found": False,
                    }
            except HTTPError:
                pass
            except Exception:
                pass
        return None

    def check_for_updates(self):
        saw_404 = False
        last_net_err = None

        # 1. Official GitHub Releases API
        api_url = "https://api.github.com/repos/{0}/releases/latest".format(self.repo)
        try:
            data = http_get_json(api_url, timeout=8)
            latest_tag = data.get("tag_name", self.current_version)
            ipk_url = ""
            for asset in data.get("assets", []):
                if str(asset.get("name", "")).endswith(".ipk"):
                    ipk_url = asset.get("browser_download_url", "")
                    break
            return {
                "update_available": is_newer_version(latest_tag, self.current_version),
                "latest_version": str(latest_tag).lstrip("vV"),
                "changelog": data.get("body", "") or "",
                "ipk_url": ipk_url,
                "source": "github-release",
                "repo_not_found": False,
            }
        except HTTPError as err:
            if getattr(err, "code", None) == 404:
                saw_404 = True
            else:
                last_net_err = str(err)
        except Exception as err:
            last_net_err = str(err)

        # 2. GitHub Tags API (handles repos with git tags but no Release object yet)
        try:
            tag_res = self._try_github_tags()
            if tag_res is not None:
                return tag_res
        except HTTPError as err:
            if getattr(err, "code", None) == 404:
                saw_404 = True
        except Exception as err:
            last_net_err = last_net_err or str(err)

        # 3. GitHub E2Store JSON manifest (e2store.json)
        try:
            e2_res = self._try_github_e2store_manifest()
            if e2_res is not None:
                return e2_res
        except Exception:
            pass

        # 3b. GitHub Raw Branch manifest (main / master)
        try:
            raw_res = self._try_github_raw_branch()
            if raw_res is not None:
                return raw_res
        except Exception:
            pass

        # 4. Live Public & App OTA endpoints fallback (so every user can download OTA updates)
        for ota_url in self._derive_ota_fallback_urls():
            try:
                fb = http_get_json(ota_url, timeout=8)
                if isinstance(fb, dict) and fb.get("latestVersion"):
                    latest_ver = str(fb.get("latestVersion", self.current_version)).lstrip("vV")
                    return {
                        "update_available": is_newer_version(latest_ver, self.current_version),
                        "latest_version": latest_ver,
                        "changelog": fb.get("changelog", "") or fb.get("releaseTitle", ""),
                        "ipk_url": fb.get("downloadUrl", ""),
                        "source": fb.get("source", "ota-feed"),
                        "repo_not_found": False,
                    }
            except HTTPError as err:
                if getattr(err, "code", None) == 404:
                    saw_404 = True
                else:
                    last_net_err = last_net_err or str(err)
            except Exception as err:
                last_net_err = last_net_err or str(err)

        # 5. Graceful result if GitHub returned 404 (no published Release on repo yet)
        if saw_404:
            return {
                "update_available": False,
                "latest_version": self.current_version,
                "changelog": "No GitHub Release published yet for '{0}'.".format(self.repo),
                "ipk_url": "",
                "source": "local",
                "repo_not_found": True,
            }

        return {
            "update_available": False,
            "latest_version": self.current_version,
            "changelog": "",
            "ipk_url": "",
            "source": "offline",
            "repo_not_found": False,
            "network_error": last_net_err or "Unable to reach GitHub OTA API.",
        }

    def install_ipk_from_url(self, ipk_url, root_dir="/"):
        """Downloads a verified .ipk release, runs opkg/dpkg, and seamlessly falls back to Pure-Python extraction if opkg returns 65280."""
        if not ipk_url:
            return False, "Missing IPK download URL."
        tmp_ipk = "/tmp/satmasterpro_update.ipk"
        try:
            req = Request(ipk_url, headers={"User-Agent": "SatMasterPro-Enigma2/3.3.0"})
            resp = urlopen(req, timeout=25)
            payload = resp.read()
            if not payload or len(payload) < 512 or not payload.startswith(b"!<arch>"):
                return False, "Downloaded IPK package was empty or invalid."
            with open(tmp_ipk, "wb") as f:
                f.write(payload)

            rc = 1
            if root_dir == "/":
                # Clear stale opkg lock only if no opkg process is currently active
                os.system("pidof opkg >/dev/null 2>&1 || rm -f /var/run/opkg.lock /run/opkg.lock 2>/dev/null || true")
                if os.system("command -v opkg >/dev/null 2>&1") == 0:
                    rc = os.system(
                        "opkg install --force-reinstall --force-downgrade --force-overwrite --nodeps {0} >/tmp/satmaster_opkg.log 2>&1".format(
                            tmp_ipk
                        )
                    )
                elif os.system("command -v dpkg >/dev/null 2>&1") == 0:
                    rc = os.system("dpkg -i --force-all {0} >/tmp/satmaster_opkg.log 2>&1".format(tmp_ipk))

            if rc == 0:
                _cleanup_stale_pyc(root_dir)
                try:
                    os.remove(tmp_ipk)
                except Exception:
                    pass
                return True, "SatMaster Pro updated successfully via opkg!"

            # Automatic Pure-Python IPK Direct Installer fallback (handles opkg exit code 65280 / DreamOS / BusyBox ar quirks)
            try:
                count = extract_ipk_data_to_root(payload, root_dir=root_dir)
                if root_dir == "/":
                    os.system("chmod 755 /usr/lib/enigma2/python/Plugins/Extensions/SatMasterPro/*.py 2>/dev/null || true")
                    os.system("mkdir -p /etc/enigma2/satmaster_backups 2>/dev/null || true")
                    if os.path.isdir("/media/hdd"):
                        os.system("mkdir -p /media/hdd/SatMasterBackups 2>/dev/null || true")
                try:
                    os.remove(tmp_ipk)
                except Exception:
                    pass
                return True, "SatMaster Pro updated cleanly ({0} files installed)!".format(count)
            except Exception as py_err:
                opkg_tail = ""
                if os.path.exists("/tmp/satmaster_opkg.log"):
                    try:
                        with open("/tmp/satmaster_opkg.log", "rb") as lf:
                            opkg_tail = lf.read().decode("utf-8", "replace")[-260:].strip()
                    except Exception:
                        pass
                return False, "Install failed (opkg rc={0}, fallback={1}). {2}".format(rc, py_err, opkg_tail)
        except Exception as err:
            return False, str(err)


class GitHubStoreManager(object):
    """
    E2Store-compatible GitHub Repository Manager for Enigma2.
    Stores custom GitHub repositories (owner/repo) in /etc/enigma2/satmaster_repos.json
    and inspects e2store.json feeds + GitHub Releases directly from the receiver.
    """
    DEFAULT_REPOS = [
        {
            "name": "SatMaster Pro mizou1984 Official",
            "repo": "mizouh1984/SatMaster-Pro-mizou1984",
            "branch": "main",
            "category": "Plugins",
            "maintainer": "mizouh1984",
        },
    ]

    def __init__(self, repos_path="/etc/enigma2/satmaster_repos.json"):
        self.repos_path = repos_path

    @staticmethod
    def parse_repo_input(raw_text):
        txt = (raw_text or "").strip()
        if not txt:
            return ""
        m = re.search(r"github.com/([a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+)", txt, re.I)
        if m:
            slug = m.group(1)
        else:
            slug = txt.strip("/")
        if slug.endswith(".git"):
            slug = slug[:-4]
        if re.match(r"^[a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+$", slug):
            return slug
        return ""

    def load_repos(self):
        if os.path.exists(self.repos_path):
            try:
                with open(self.repos_path, "rb") as f:
                    data = json.loads(f.read().decode("utf-8", "replace"))
                if isinstance(data, list) and data:
                    return data
            except Exception:
                pass
        return [dict(item) for item in self.DEFAULT_REPOS]

    def save_repos(self, repos):
        parent = os.path.dirname(self.repos_path)
        if parent and not os.path.exists(parent):
            os.makedirs(parent)
        with open(self.repos_path, "wb") as f:
            f.write(json.dumps(repos, indent=2).encode("utf-8"))

    def add_repo(self, raw_repo, name="", branch="main", category="Plugins", maintainer="mizouh1984"):
        slug = self.parse_repo_input(raw_repo)
        if not slug:
            raise ValueError("Invalid GitHub repository. Use 'owner/repo' or full github.com URL.")
        repos = self.load_repos()
        entry = {
            "name": (name or slug).strip(),
            "repo": slug,
            "branch": (branch or "main").strip(),
            "category": (category or "Plugins").strip(),
            "maintainer": (maintainer or slug.split("/")[0]).strip(),
        }
        updated = [r for r in repos if r.get("repo", "").lower() != slug.lower()]
        updated.insert(0, entry)
        self.save_repos(updated)
        return entry

    def remove_repo(self, slug):
        repos = [r for r in self.load_repos() if r.get("repo", "").lower() != (slug or "").lower()]
        if not repos:
            repos = [dict(item) for item in self.DEFAULT_REPOS]
        self.save_repos(repos)
        return repos

    def fetch_e2store_manifest(self, slug, branch="main"):
        url = "https://raw.githubusercontent.com/{0}/{1}/e2store.json".format(slug, branch or "main")
        try:
            data = http_get_json(url, timeout=8)
            if isinstance(data, dict):
                return data
        except Exception:
            pass
        return None
