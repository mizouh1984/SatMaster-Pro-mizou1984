# -*- coding: utf-8 -*-
"""
BackupRestore.py
Creates and restores compressed .tar.gz snapshots of /etc/enigma2 bouquets, lamedb, and satellites.xml.
"""
from __future__ import print_function, unicode_literals
import os
import tarfile
import time
from .CompatLayer import get_default_backup_dir


class BackupRestoreManager(object):
    def __init__(self, enigma2_dir="/etc/enigma2", tuxbox_dir="/etc/tuxbox", backup_dir=None):
        self.enigma2_dir = enigma2_dir
        self.tuxbox_dir = tuxbox_dir
        self.backup_dir = backup_dir or get_default_backup_dir()

    def list_backups(self):
        if not os.path.exists(self.backup_dir):
            return []
        files = [f for f in os.listdir(self.backup_dir) if f.endswith(".tar.gz")]
        return sorted(files, reverse=True)

    def create_backup(self, label="auto"):
        if not os.path.exists(self.backup_dir):
            os.makedirs(self.backup_dir)
        stamp = time.strftime("%Y%m%d_%H%M%S")
        archive_path = os.path.join(self.backup_dir, "satmaster_{0}_{1}.tar.gz".format(label, stamp))
        with tarfile.open(archive_path, "w:gz") as tar:
            if os.path.exists(self.enigma2_dir):
                for fname in os.listdir(self.enigma2_dir):
                    if fname.startswith(("lamedb", "bouquets", "userbouquet")) or fname == "settings":
                        fpath = os.path.join(self.enigma2_dir, fname)
                        if os.path.isfile(fpath):
                            tar.add(fpath, arcname=os.path.join("enigma2", fname))
            sat_xml = os.path.join(self.tuxbox_dir, "satellites.xml")
            if os.path.exists(sat_xml):
                tar.add(sat_xml, arcname=os.path.join("tuxbox", "satellites.xml"))
        return archive_path

    def restore_backup(self, archive_path):
        if not os.path.exists(archive_path):
            raise IOError("Backup archive not found: " + archive_path)
        with tarfile.open(archive_path, "r:gz") as tar:
            for member in tar.getmembers():
                if ".." in member.name or member.name.startswith("/"):
                    continue
                if member.name.startswith("enigma2/"):
                    target = os.path.join(self.enigma2_dir, os.path.basename(member.name))
                    src = tar.extractfile(member)
                    if src:
                        with open(target, "wb") as out:
                            out.write(src.read())
                elif member.name == "tuxbox/satellites.xml":
                    if not os.path.exists(self.tuxbox_dir):
                        os.makedirs(self.tuxbox_dir)
                    target = os.path.join(self.tuxbox_dir, "satellites.xml")
                    src = tar.extractfile(member)
                    if src:
                        with open(target, "wb") as out:
                            out.write(src.read())
        return True
