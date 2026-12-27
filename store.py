"""SQLite storage for local KaamCall accounts and dispatch."""
import asyncio
from contextlib import closing
import datetime as dt
import sqlite3
import uuid



from config import S

TABLES = {
    "demo_bookings": "id title area scheduled pay status callback rating created_at customer provider declined candidate bids threads service completed_at".split(),
    "workers": ["id", "name", "phone", "trade", "lang", "area", "active", "created_at"],
    "jobs": [
        "id", "title", "trade", "area", "pay", "when_text", "notes", "customer",
        "lang", "status", "worker_id", "worker_name", "test_numbers", "created_at", "updated_at",
    ],
    "attempts": [
        "id", "job_id", "worker_id", "worker_name", "worker_phone", "seq", "call_sid",
        "status", "outcome", "sms", "lang", "created_at", "updated_at",
    ],
    "messages": ["id", "job_id", "attempt_id", "role", "text", "created_at"],
}

INT_COLS = {"active", "pay", "seq"}

SQLITE_DDL = """
create table if not exists demo_bookings (
  id text primary key, title text, area text, scheduled text, pay integer,
  status text, callback text, rating integer, created_at text);
create table if not exists booking_submissions (
  customer text not null, request_key text not null, payload text not null,
  booking_id text not null, submitted_at integer not null,
  primary key(customer,request_key));
create index if not exists submission_age on booking_submissions(submitted_at);

create table if not exists workers (
  id text primary key, name text, phone text, trade text, lang text, area text,
  active integer default 1, created_at text);
create table if not exists jobs (
  id text primary key, title text, trade text, area text, pay integer, when_text text,
  notes text, customer text, lang text, status text, worker_id text, worker_name text,
  test_numbers text, created_at text, updated_at text);
create table if not exists attempts (
  id text primary key, job_id text, worker_id text, worker_name text, worker_phone text,
  seq integer, call_sid text, status text, outcome text, sms text, lang text,
  created_at text, updated_at text);
create table if not exists messages (
  id text primary key, job_id text, attempt_id text, role text, text text, created_at text);
create index if not exists idx_attempts_job on attempts(job_id);
create index if not exists idx_messages_job on messages(job_id);
"""


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="microseconds")


def new_id() -> str:
    return uuid.uuid4().hex[:12]


class StoreError(RuntimeError):
    pass


def _check(table: str, cols) -> None:
    if table not in TABLES:
        raise StoreError(f"unknown table {table}")
    for c in cols:
        if c not in TABLES[table]:
            raise StoreError(f"unknown column {table}.{c}")


class SqliteStore:
    kind = "sqlite"

    def __init__(self, path: str):
        self.path = path
        with closing(self._conn()) as c, c:
            c.executescript(SQLITE_DDL)
            columns = {r[1] for r in c.execute("pragma table_info(demo_bookings)")}
            for field, default in (("customer",""), ("provider",""), ("declined",""), ("candidate",""), ("bids","[]"), ("threads","{}"), ("service",""), ("completed_at","")):
                if field not in columns:
                    c.execute(f"alter table demo_bookings add column {field} text default '{default}'")
            c.execute("""update demo_bookings set status='Completed',callback='customer',
                         completed_at=coalesce(nullif(completed_at,''),?) where status='Finished'""",(now(),))

    def _conn(self):
        conn = sqlite3.connect(self.path, timeout=10)
        conn.row_factory = sqlite3.Row
        conn.execute("pragma journal_mode=wal")
        return conn

    def _where(self, table, where, where_in, gte):
        clauses, args = [], []
        for k, v in (where or {}).items():
            _check(table, [k])
            clauses.append(f"{k}=?")
            args.append(v)
        if where_in:
            col, values = where_in
            _check(table, [col])
            if not values:
                return None, None
            clauses.append(f"{col} in ({','.join('?' * len(values))})")
            args.extend(values)
        for k, v in (gte or {}).items():
            _check(table, [k])
            clauses.append(f"{k}>=?")
            args.append(v)
        return (" where " + " and ".join(clauses)) if clauses else "", args

    def _insert(self, table, row):
        _check(table, row.keys())
        cols = list(row.keys())
        sql = f"insert into {table} ({','.join(cols)}) values ({','.join('?' * len(cols))})"
        with closing(self._conn()) as c, c:
            c.execute(sql, [row[k] for k in cols])
        return dict(row)

    def _submit_once(self, row, key, payload):
        # Commit the retry record and the job together, including across restarts.
        with closing(self._conn()) as c, c:
            c.execute("begin immediate")
            c.execute("delete from booking_submissions where submitted_at < unixepoch()-86400")
            previous=c.execute("""select * from booking_submissions
                where customer=? and request_key=?""",(row["customer"],key)).fetchone()
            if previous and previous["payload"]!=payload:
                return None,False
            if previous:
                record=c.execute("select * from demo_bookings where id=? and customer=?",
                                 (previous["booking_id"],row["customer"])).fetchone()
                if not record:
                    return None,False
                return dict(record),False
            _check("demo_bookings",row.keys())
            c.execute(f"insert into demo_bookings ({','.join(row)}) values ({','.join('?' for _ in row)})",
                      tuple(row.values()))
            c.execute("insert into booking_submissions values (?,?,?,?,unixepoch())",
                      (row["customer"],key,payload,row["id"]))
            return row,True

    async def submit_once(self,row,key,payload):
        return await asyncio.to_thread(self._submit_once,row,key,payload)

    def _select(self, table, where, where_in, gte, order, limit):
        clause, args = self._where(table, where, where_in, gte)
        if clause is None:
            return []
        sql = f"select * from {table}{clause}"
        if order:
            _check(table, [order[0]])
            sql += f" order by {order[0]} {'desc' if order[1] else 'asc'}"
        if limit:
            sql += f" limit {int(limit)}"
        with closing(self._conn()) as c, c:
            return [dict(r) for r in c.execute(sql, args).fetchall()]

    def _update(self, table, where, patch):
        _check(table, patch.keys())
        clause, args = self._where(table, where, None, None)
        sets = ",".join(f"{k}=?" for k in patch)
        with closing(self._conn()) as c, c:
            c.execute(f"update {table} set {sets}{clause}", [*patch.values(), *args])
            rows = c.execute(f"select * from {table}{clause}", args).fetchall()
        return [dict(r) for r in rows]

    def _delete(self, table, where):
        clause, args = self._where(table, where, None, None)
        with closing(self._conn()) as c, c:
            c.execute(f"delete from {table}{clause}", args)

    async def insert(self, table, row):
        return await asyncio.to_thread(self._insert, table, row)

    async def select(self, table, where=None, where_in=None, gte=None, order=None, limit=None):
        return await asyncio.to_thread(self._select, table, where, where_in, gte, order, limit)

    async def update(self, table, where, patch):
        return await asyncio.to_thread(self._update, table, where, patch)

    async def delete(self, table, where=None):
        await asyncio.to_thread(self._delete, table, where)

    async def close(self):
        pass


def make_store():
    return SqliteStore(S.db_path)


def is_demo_number(phone: str) -> bool:
    return phone.startswith("+1555010")
