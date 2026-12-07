"""SQLite 存储层：内容表、快照表、每日指标表、运行日志表。"""
import json
import os
import sqlite3
from datetime import timedelta

from core.clock import now_bj, now_bj_str

DB_REL_PATH = "data/radar.db"

POST_COLUMNS = [
    "id", "platform", "external_id", "url", "title", "author", "published_at",
    "content_snippet", "views", "likes", "comments", "collects", "shares",
    "danmaku", "raw_score", "heat", "keywords", "products", "topics",
    "sov_group", "metric_note", "is_demo", "collected_at",
]


def db_path(root):
    return os.path.join(root, DB_REL_PATH)


def connect(root):
    os.makedirs(os.path.dirname(db_path(root)), exist_ok=True)
    con = sqlite3.connect(db_path(root), timeout=30)
    con.row_factory = sqlite3.Row
    return con


def init_db(root):
    con = connect(root)
    cur = con.cursor()
    cur.executescript("""
    CREATE TABLE IF NOT EXISTS posts (
        id              TEXT PRIMARY KEY,
        platform        TEXT NOT NULL,
        external_id     TEXT NOT NULL,
        url             TEXT,
        title           TEXT,
        author          TEXT,
        published_at    TEXT,
        content_snippet TEXT,
        views           INTEGER,
        likes           INTEGER,
        comments        INTEGER,
        collects        INTEGER,
        shares          INTEGER,
        danmaku         INTEGER,
        raw_score       REAL,
        heat            REAL,
        keywords        TEXT,
        products        TEXT,
        topics          TEXT,
        sov_group       TEXT,
        metric_note     TEXT,
        is_demo         INTEGER DEFAULT 0,
        collected_at    TEXT
    );
    CREATE INDEX IF NOT EXISTS idx_posts_day ON posts(published_at);
    CREATE INDEX IF NOT EXISTS idx_posts_platform ON posts(platform);

    CREATE TABLE IF NOT EXISTS snapshots (
        id           INTEGER PRIMARY KEY AUTOINCREMENT,
        collected_at TEXT,
        post_id      TEXT,
        views        INTEGER,
        likes        INTEGER,
        comments     INTEGER,
        collects     INTEGER,
        shares       INTEGER,
        danmaku      INTEGER
    );
    CREATE INDEX IF NOT EXISTS idx_snap_post ON snapshots(post_id, collected_at);

    CREATE TABLE IF NOT EXISTS daily_metrics (
        day     TEXT,
        scope   TEXT,
        metric  TEXT,
        value   REAL,
        PRIMARY KEY (day, scope, metric)
    );

    CREATE TABLE IF NOT EXISTS runs (
        id       INTEGER PRIMARY KEY AUTOINCREMENT,
        ran_at   TEXT,
        mode     TEXT,
        status   TEXT,
        detail   TEXT
    );
    """)
    con.commit()
    con.close()


def _serialize(post):
    row = {}
    for col in POST_COLUMNS:
        val = post.get(col)
        if col in ("keywords", "products", "topics"):
            if val is None:
                val = []
            val = json.dumps(val, ensure_ascii=False) if isinstance(val, (list, tuple)) else str(val)
        elif col == "is_demo":
            val = 1 if val else 0
        row[col] = val
    return row


def upsert_posts(root, posts):
    """写入/更新内容，并同时记录一次快照（用于观察互动量增长）。"""
    if not posts:
        return 0
    now = now_bj_str()
    con = connect(root)
    cur = con.cursor()
    cols = ",".join(POST_COLUMNS)
    marks = ",".join("?" for _ in POST_COLUMNS)
    updates = ",".join("%s=excluded.%s" % (c, c) for c in POST_COLUMNS if c != "id")
    sql = "INSERT INTO posts (%s) VALUES (%s) ON CONFLICT(id) DO UPDATE SET %s" % (cols, marks, updates)
    count = 0
    for p in posts:
        row = _serialize(p)
        row["collected_at"] = row.get("collected_at") or now
        cur.execute(sql, [row[c] for c in POST_COLUMNS])
        cur.execute(
            "INSERT INTO snapshots (collected_at,post_id,views,likes,comments,collects,shares,danmaku) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (now, row["id"], row["views"], row["likes"], row["comments"],
             row["collects"], row["shares"], row["danmaku"]),
        )
        count += 1
    con.commit()
    con.close()
    return count


def delete_demo(root):
    con = connect(root)
    cur = con.cursor()
    cur.execute("DELETE FROM posts WHERE is_demo=1")
    n = cur.rowcount
    cur.execute("DELETE FROM daily_metrics")
    con.commit()
    con.close()
    return n


def fetch_posts(root, days=60, include_demo=False, only_demo=False):
    since = (now_bj() - timedelta(days=days)).strftime("%Y-%m-%d")
    con = connect(root)
    cur = con.cursor()
    sql = "SELECT * FROM posts WHERE published_at >= ?"
    args = [since]
    if only_demo:
        sql += " AND is_demo=1"
    elif not include_demo:
        sql += " AND is_demo=0"
    sql += " ORDER BY published_at DESC"
    rows = [dict(r) for r in cur.execute(sql, args).fetchall()]
    con.close()
    for r in rows:
        for k in ("keywords", "products", "topics"):
            try:
                r[k] = json.loads(r[k] or "[]")
            except (json.JSONDecodeError, TypeError):
                r[k] = []
    return rows


def update_scores(root, scored_posts):
    """把计算出的 raw_score / heat 回写，保证数据库与看板口径一致。"""
    if not scored_posts:
        return
    con = connect(root)
    con.executemany("UPDATE posts SET raw_score=?, heat=? WHERE id=?",
                    [(p.get("raw_score", 0), p.get("heat", 0), p.get("id")) for p in scored_posts])
    con.commit()
    con.close()


def save_daily_metrics(root, rows):
    if not rows:
        return
    con = connect(root)
    cur = con.cursor()
    cur.executemany(
        "INSERT INTO daily_metrics (day,scope,metric,value) VALUES (?,?,?,?) "
        "ON CONFLICT(day,scope,metric) DO UPDATE SET value=excluded.value",
        [(r["day"], r["scope"], r["metric"], r["value"]) for r in rows],
    )
    con.commit()
    con.close()


def log_run(root, mode, status, detail):
    con = connect(root)
    con.execute("INSERT INTO runs (ran_at,mode,status,detail) VALUES (?,?,?,?)",
                (now_bj_str(), mode, status, detail))
    con.commit()
    con.close()


def status(root):
    if not os.path.exists(db_path(root)):
        return {"initialized": False}
    con = connect(root)
    cur = con.cursor()
    out = {"initialized": True}
    out["posts_total"] = cur.execute("SELECT COUNT(*) FROM posts").fetchone()[0]
    out["posts_demo"] = cur.execute("SELECT COUNT(*) FROM posts WHERE is_demo=1").fetchone()[0]
    out["by_platform"] = {
        r[0]: r[1] for r in cur.execute(
            "SELECT platform, COUNT(*) FROM posts WHERE is_demo=0 GROUP BY platform"
        ).fetchall()
    }
    out["snapshots"] = cur.execute("SELECT COUNT(*) FROM snapshots").fetchone()[0]
    r = cur.execute("SELECT ran_at,mode,status,detail FROM runs ORDER BY id DESC LIMIT 1").fetchone()
    out["last_run"] = dict(r) if r else None
    con.close()
    return out
