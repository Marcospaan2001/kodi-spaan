from datetime import datetime, timedelta
from caches import BaseCache, debridcache_db
from sqlite3 import Error as DatabaseError

GET_MANY = 'SELECT * FROM debrid_data WHERE hash IN (%s) AND expires > ?'
SET_MANY = 'INSERT OR REPLACE INTO debrid_data VALUES (?, ?, ?, ?)'
REMOVE_MANY = 'DELETE FROM debrid_data WHERE hash = ?'
SINGLE_DELETE = 'DELETE FROM debrid_data WHERE debrid = ?'
FULL_DELETE = 'DELETE FROM debrid_data'

class DebridCache(BaseCache):
    db_file = debridcache_db

    def get_many(self, hash_list):
        if not hash_list:
            return []
        now = self._get_timestamp(datetime.now())
        rows = []
        try:
            with self:
                for start in range(0, len(hash_list), 900):
                    batch = hash_list[start:start + 900]
                    placeholders = ','.join('?' for _ in batch)
                    rows.extend(self.dbcur.execute(GET_MANY % placeholders, (*batch, now)))
        except DatabaseError:
            return []
        return rows

    def set_many(self, hash_list, debrid):
        if not hash_list:
            return
        expires = self._get_timestamp(datetime.now() + timedelta(hours=24))
        values = [(key, debrid, status, expires) for key, status in hash_list]
        with self:
            with self.dbcon:
                self.dbcon.execute('BEGIN')
                self.dbcur.executemany(SET_MANY, values)

    def remove_many(self, cache_data):
        remove_list = [(str(i[0]),) for i in cache_data]
        with self: self.dbcur.executemany(REMOVE_MANY, remove_list)

    def delete_cache_single(self, debrid):
        with self: self.dbcur.execute(SINGLE_DELETE, (debrid,))
        return True

    def clear_cache(self):
        with self:
            self.dbcur.execute(FULL_DELETE)
            self.dbcur.execute("""VACUUM""")
        return True

