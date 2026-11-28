import importlib.util
import sqlite3
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


class CacheConnection:
    def __enter__(self):
        self.dbcon = sqlite3.connect(self.db_file, isolation_level=None)
        self.dbcur = self.dbcon.cursor()
        return self

    def __exit__(self, *args):
        self.dbcon.close()

    def _get_timestamp(self, date):
        return int(date.timestamp())


class AvailabilityCache(unittest.TestCase):
    def test_mixed_expiry_large_batch_and_refresh(self):
        with tempfile.TemporaryDirectory() as folder:
            db = str(Path(folder) / 'availability.db')
            base = types.SimpleNamespace(BaseCache=CacheConnection, debridcache_db=db)
            spec = importlib.util.spec_from_file_location('debrid_cache', ROOT / 'video-mod/debrid_cache.py')
            module = importlib.util.module_from_spec(spec)
            with patch.dict('sys.modules', caches=base):
                spec.loader.exec_module(module)
            cache = module.DebridCache()
            with cache:
                cache.dbcon.execute('CREATE TABLE debrid_data (hash, debrid, cached, expires, UNIQUE(hash, debrid))')
                cache.dbcon.execute("INSERT INTO debrid_data VALUES ('000', 'rd', 'True', 0)")
            keys = [str(i) for i in range(1100)]
            cache.set_many([(key, 'False') for key in keys], 'rd')
            cache.set_many([('1', 'True')], 'ad')
            rows = cache.get_many(['000', *keys])
            self.assertEqual(len(rows), 1101)
            self.assertFalse(any(row[0] == '000' for row in rows))
            cache.set_many([('000', 'True'), ('1', 'True')], 'rd')
            self.assertEqual({r[:3] for r in cache.get_many(['000', '1'])},
                             {('1', 'ad', 'True'), ('000', 'rd', 'True'), ('1', 'rd', 'True')})
