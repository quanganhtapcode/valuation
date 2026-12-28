import json
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest import mock

from automation import backup


class BackupSymlinkTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.root = self.tmp / 'root'
        self.store = self.root / 'data/stock-reports'
        (self.store / 'release-a').mkdir(parents=True)
        (self.store / 'release-a/HPG.json').write_text('{}')
        with sqlite3.connect(self.root / 'data/test.sqlite') as conn:
            conn.execute('CREATE TABLE t (x)')
        conn.close()

    def roundtrip(self):
        archive, stage, restore = self.tmp / 'a.tar.gz', self.tmp / 'stage', self.tmp / 'restore'
        stage.mkdir()
        restore.mkdir()
        backup.create_archive(self.root, archive, stage)
        return backup.verify_archive(archive, restore), restore / 'payload'

    def test_internal_link_is_restored(self):
        (self.store / 'current').symlink_to('release-a')
        manifest, payload = self.roundtrip()
        link = payload / 'data/stock-reports/current'
        self.assertEqual(os.readlink(link), 'release-a')
        self.assertEqual((link / 'HPG.json').read_text(), '{}')
        self.assertEqual(len(manifest['files']), 2)

    def test_virtual_environment_is_skipped(self):
        tools = self.store / 'tools'
        (tools / 'bin').mkdir(parents=True)
        (tools / 'pyvenv.cfg').write_text('home = /usr/bin')
        (tools / 'bin/python3').symlink_to('/usr/bin/python3')
        _, payload = self.roundtrip()
        self.assertFalse((payload / 'data/stock-reports/tools').exists())

    def test_outside_links_fail(self):
        for target in ('/etc/hosts', '../../../outside', '../../runtime'):
            with self.subTest(target=target):
                link = self.store / 'bad'
                link.symlink_to(target)
                with self.assertRaisesRegex(RuntimeError, 'Review data symlink'):
                    list(backup.collect_files(self.root))
                link.unlink()

    def test_dangling_link_fails_verification(self):
        (self.store / 'current').symlink_to('missing')
        with self.assertRaisesRegex(RuntimeError, 'no valid target'):
            self.roundtrip()

    def test_archive_without_link_list_still_verifies(self):
        original = json.dumps

        def without_links(value, **kwargs):
            return original({k: v for k, v in value.items() if k != 'symlinks'}, **kwargs)

        with mock.patch.object(backup.json, 'dumps', without_links):
            manifest, _ = self.roundtrip()
        self.assertNotIn('symlinks', manifest)


if __name__ == '__main__':
    unittest.main()
