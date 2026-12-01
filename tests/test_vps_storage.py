import os
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch

from automation import vps_storage


class NextBuildCacheTest(unittest.TestCase):
    def setUp(self):
        self.frontend = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.build = self.frontend / '.next'
        self.cache = self.build / 'cache' / 'webpack'
        self.cache.mkdir(parents=True)
        self.cached_file = self.cache / 'build.pack'
        self.cached_file.write_bytes(b'x' * 4096)
        self.runtime_cache = self.build / 'cache' / 'fetch-cache'
        self.runtime_cache.mkdir()
        (self.runtime_cache / 'snapshot').write_text('keep')
        self.build_id = self.build / 'BUILD_ID'
        self.build_id.write_text('keep')
        for path in (self.cached_file, self.cache):
            old = time.time() - vps_storage.NEXT_CACHE_IDLE_SECONDS - 60
            os.utime(path, (old, old))

    def test_retains_small_cache(self):
        vps_storage.clean_next_cache(self.frontend)
        self.assertTrue(self.cached_file.exists())

    @patch.object(vps_storage, 'NEXT_CACHE_LIMIT_BYTES', 1)
    @patch.object(vps_storage, '_next_running', return_value=False)
    def test_removes_only_idle_build_cache(self, _running):
        linked = self.build / 'cache' / 'turbopack'
        linked.symlink_to(self.runtime_cache, target_is_directory=True)
        vps_storage.clean_next_cache(self.frontend)
        self.assertFalse(self.cache.exists())
        self.assertTrue((self.runtime_cache / 'snapshot').exists())
        self.assertTrue(linked.is_symlink())
        self.assertTrue(self.build_id.exists())

    @patch.object(vps_storage, 'NEXT_CACHE_LIMIT_BYTES', 1)
    @patch.object(vps_storage, '_next_running', return_value=True)
    def test_skips_active_next(self, _running):
        vps_storage.clean_next_cache(self.frontend)
        self.assertTrue(self.cached_file.exists())

    @patch.object(vps_storage, 'NEXT_CACHE_LIMIT_BYTES', 1)
    @patch.object(vps_storage, '_next_running', return_value=False)
    def test_skips_recent_cache(self, _running):
        os.utime(self.cached_file)
        vps_storage.clean_next_cache(self.frontend)
        self.assertTrue(self.cached_file.exists())
