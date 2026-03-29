import sqlite3
import json
from datetime import datetime, date
from contextlib import contextmanager
import config


def get_db_path():
    return config.DATABASE_PATH


@contextmanager
def get_db():
    conn = sqlite3.connect(get_db_path())
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    with get_db() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS posts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                posted_at DATETIME,
                slot TEXT NOT NULL CHECK(slot IN ('morning', 'evening')),
                content TEXT NOT NULL,
                template_used TEXT,
                hook_type TEXT,
                topic_pillar TEXT,
                topic TEXT,
                spice_level INTEGER DEFAULT 3 CHECK(spice_level BETWEEN 1 AND 5),
                hashtags TEXT DEFAULT '[]',
                status TEXT DEFAULT 'draft' CHECK(status IN ('draft', 'posted', 'reviewed')),
                char_count INTEGER,
                scheduled_date DATE
            );

            CREATE TABLE IF NOT EXISTS feedback (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                post_id INTEGER NOT NULL,
                likes INTEGER DEFAULT 0,
                comments INTEGER DEFAULT 0,
                shares INTEGER DEFAULT 0,
                impressions INTEGER DEFAULT 0,
                rating INTEGER DEFAULT 3 CHECK(rating BETWEEN 1 AND 5),
                what_worked TEXT DEFAULT '',
                what_didnt TEXT DEFAULT '',
                submitted_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (post_id) REFERENCES posts(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS trending_topics (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source TEXT NOT NULL,
                title TEXT NOT NULL,
                summary TEXT DEFAULT '',
                url TEXT DEFAULT '',
                pillar TEXT DEFAULT '',
                scraped_at DATETIME DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS performance_insights (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                insight_type TEXT NOT NULL,
                insight_key TEXT NOT NULL,
                avg_engagement REAL DEFAULT 0,
                sample_size INTEGER DEFAULT 0,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(insight_type, insight_key)
            );

            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS documents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                title TEXT NOT NULL,
                topic TEXT NOT NULL,
                target_audience TEXT DEFAULT '',
                num_pages INTEGER DEFAULT 15,
                status TEXT DEFAULT 'generating' CHECK(status IN ('generating', 'completed', 'failed')),
                file_path TEXT DEFAULT '',
                file_size INTEGER DEFAULT 0,
                content_json TEXT DEFAULT '{}',
                error_message TEXT DEFAULT ''
            );
        """)


# ── Post CRUD ──

def create_post(slot, content, template_used="", hook_type="", topic_pillar="",
                topic="", spice_level=3, hashtags=None, scheduled_date=None):
    if hashtags is None:
        hashtags = []
    with get_db() as conn:
        cur = conn.execute(
            """INSERT INTO posts (slot, content, template_used, hook_type, topic_pillar,
               topic, spice_level, hashtags, char_count, scheduled_date)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (slot, content, template_used, hook_type, topic_pillar,
             topic, spice_level, json.dumps(hashtags), len(content), scheduled_date)
        )
        return cur.lastrowid


def get_post(post_id):
    with get_db() as conn:
        row = conn.execute("SELECT * FROM posts WHERE id = ?", (post_id,)).fetchone()
        return dict(row) if row else None


def get_todays_posts():
    today = date.today().isoformat()
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM posts WHERE DATE(created_at) = ? OR scheduled_date = ? ORDER BY slot",
            (today, today)
        ).fetchall()
        return [dict(r) for r in rows]


def get_posts_by_status(status, limit=50):
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM posts WHERE status = ? ORDER BY created_at DESC LIMIT ?",
            (status, limit)
        ).fetchall()
        return [dict(r) for r in rows]


def get_all_posts(limit=100, offset=0, search=None, pillar=None, status=None):
    query = "SELECT * FROM posts WHERE 1=1"
    params = []
    if search:
        query += " AND (content LIKE ? OR topic LIKE ?)"
        params.extend([f"%{search}%", f"%{search}%"])
    if pillar:
        query += " AND topic_pillar = ?"
        params.append(pillar)
    if status:
        query += " AND status = ?"
        params.append(status)
    query += " ORDER BY created_at DESC LIMIT ? OFFSET ?"
    params.extend([limit, offset])
    with get_db() as conn:
        rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]


def update_post_status(post_id, status):
    with get_db() as conn:
        posted_at = datetime.now().isoformat() if status == "posted" else None
        if posted_at:
            conn.execute("UPDATE posts SET status = ?, posted_at = ? WHERE id = ?",
                         (status, posted_at, post_id))
        else:
            conn.execute("UPDATE posts SET status = ? WHERE id = ?", (status, post_id))


def update_post_content(post_id, content):
    with get_db() as conn:
        conn.execute("UPDATE posts SET content = ?, char_count = ? WHERE id = ?",
                     (content, len(content), post_id))


def delete_post(post_id):
    with get_db() as conn:
        conn.execute("DELETE FROM posts WHERE id = ?", (post_id,))


def get_post_count():
    with get_db() as conn:
        row = conn.execute("SELECT COUNT(*) as cnt FROM posts").fetchone()
        return row["cnt"]


def get_weekly_post_count():
    with get_db() as conn:
        row = conn.execute(
            "SELECT COUNT(*) as cnt FROM posts WHERE status IN ('posted', 'reviewed') AND posted_at >= DATE('now', '-7 days')"
        ).fetchone()
        return row["cnt"]


def get_posting_streak():
    with get_db() as conn:
        rows = conn.execute(
            "SELECT DISTINCT DATE(posted_at) as d FROM posts WHERE status IN ('posted', 'reviewed') ORDER BY d DESC"
        ).fetchall()
        if not rows:
            return 0
        streak = 0
        today = date.today()
        for row in rows:
            expected = (today - __import__('datetime').timedelta(days=streak)).isoformat()
            if row["d"] == expected:
                streak += 1
            else:
                break
        return streak


# ── Feedback CRUD ──

def create_feedback(post_id, likes=0, comments=0, shares=0, impressions=0,
                    rating=3, what_worked="", what_didnt=""):
    with get_db() as conn:
        conn.execute(
            """INSERT INTO feedback (post_id, likes, comments, shares, impressions,
               rating, what_worked, what_didnt)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (post_id, likes, comments, shares, impressions, rating, what_worked, what_didnt)
        )
        conn.execute("UPDATE posts SET status = 'reviewed' WHERE id = ?", (post_id,))


def get_feedback_for_post(post_id):
    with get_db() as conn:
        row = conn.execute("SELECT * FROM feedback WHERE post_id = ?", (post_id,)).fetchone()
        return dict(row) if row else None


def get_all_feedback(limit=50):
    with get_db() as conn:
        rows = conn.execute(
            """SELECT f.*, p.content, p.template_used, p.hook_type, p.topic_pillar, p.topic, p.slot
               FROM feedback f JOIN posts p ON f.post_id = p.id
               ORDER BY f.submitted_at DESC LIMIT ?""",
            (limit,)
        ).fetchall()
        return [dict(r) for r in rows]


def get_avg_engagement():
    with get_db() as conn:
        row = conn.execute(
            "SELECT AVG(likes + comments * 3 + shares * 5) as avg_eng FROM feedback"
        ).fetchone()
        return round(row["avg_eng"] or 0, 1)


# ── Trending Topics ──

def save_trending_topics(topics):
    with get_db() as conn:
        conn.execute("DELETE FROM trending_topics WHERE scraped_at < DATETIME('now', '-24 hours')")
        for t in topics:
            conn.execute(
                "INSERT INTO trending_topics (source, title, summary, url, pillar) VALUES (?, ?, ?, ?, ?)",
                (t["source"], t["title"], t.get("summary", ""), t.get("url", ""), t.get("pillar", ""))
            )


def get_trending_topics(limit=20):
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM trending_topics ORDER BY scraped_at DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(r) for r in rows]


# ── Performance Insights ──

def update_insight(insight_type, insight_key, avg_engagement, sample_size):
    with get_db() as conn:
        conn.execute(
            """INSERT INTO performance_insights (insight_type, insight_key, avg_engagement, sample_size, updated_at)
               VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
               ON CONFLICT(insight_type, insight_key)
               DO UPDATE SET avg_engagement = ?, sample_size = ?, updated_at = CURRENT_TIMESTAMP""",
            (insight_type, insight_key, avg_engagement, sample_size, avg_engagement, sample_size)
        )


def get_insights(insight_type=None):
    with get_db() as conn:
        if insight_type:
            rows = conn.execute(
                "SELECT * FROM performance_insights WHERE insight_type = ? ORDER BY avg_engagement DESC",
                (insight_type,)
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM performance_insights ORDER BY insight_type, avg_engagement DESC"
            ).fetchall()
        return [dict(r) for r in rows]


# ── Settings ──

def get_setting(key, default=""):
    with get_db() as conn:
        row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        return row["value"] if row else default


def set_setting(key, value):
    with get_db() as conn:
        conn.execute(
            "INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = ?",
            (key, value, value)
        )


# ── Analytics Queries ──

def get_engagement_over_time(days=30):
    with get_db() as conn:
        rows = conn.execute(
            """SELECT DATE(p.posted_at) as post_date,
                      AVG(f.likes) as avg_likes,
                      AVG(f.comments) as avg_comments,
                      AVG(f.shares) as avg_shares,
                      COUNT(*) as post_count
               FROM posts p JOIN feedback f ON p.id = f.post_id
               WHERE p.posted_at >= DATE('now', ? || ' days')
               GROUP BY DATE(p.posted_at) ORDER BY post_date""",
            (f"-{days}",)
        ).fetchall()
        return [dict(r) for r in rows]


def get_template_performance():
    with get_db() as conn:
        rows = conn.execute(
            """SELECT p.template_used,
                      AVG(f.likes + f.comments * 3 + f.shares * 5) as avg_engagement,
                      COUNT(*) as count
               FROM posts p JOIN feedback f ON p.id = f.post_id
               GROUP BY p.template_used
               HAVING count >= 1
               ORDER BY avg_engagement DESC"""
        ).fetchall()
        return [dict(r) for r in rows]


def get_pillar_performance():
    with get_db() as conn:
        rows = conn.execute(
            """SELECT p.topic_pillar,
                      AVG(f.likes + f.comments * 3 + f.shares * 5) as avg_engagement,
                      COUNT(*) as count
               FROM posts p JOIN feedback f ON p.id = f.post_id
               GROUP BY p.topic_pillar
               ORDER BY avg_engagement DESC"""
        ).fetchall()
        return [dict(r) for r in rows]


def get_hook_performance():
    with get_db() as conn:
        rows = conn.execute(
            """SELECT p.hook_type,
                      AVG(f.likes + f.comments * 3 + f.shares * 5) as avg_engagement,
                      COUNT(*) as count
               FROM posts p JOIN feedback f ON p.id = f.post_id
               GROUP BY p.hook_type
               ORDER BY avg_engagement DESC"""
        ).fetchall()
        return [dict(r) for r in rows]


def get_time_performance():
    with get_db() as conn:
        rows = conn.execute(
            """SELECT p.slot,
                      CASE CAST(strftime('%w', p.posted_at) AS INTEGER)
                          WHEN 0 THEN 'Sunday' WHEN 1 THEN 'Monday' WHEN 2 THEN 'Tuesday'
                          WHEN 3 THEN 'Wednesday' WHEN 4 THEN 'Thursday'
                          WHEN 5 THEN 'Friday' WHEN 6 THEN 'Saturday'
                      END as day_name,
                      AVG(f.likes + f.comments * 3 + f.shares * 5) as avg_engagement,
                      COUNT(*) as count
               FROM posts p JOIN feedback f ON p.id = f.post_id
               WHERE p.posted_at IS NOT NULL
               GROUP BY p.slot, day_name
               ORDER BY avg_engagement DESC"""
        ).fetchall()
        return [dict(r) for r in rows]


def get_best_post():
    with get_db() as conn:
        row = conn.execute(
            """SELECT p.*, (f.likes + f.comments * 3 + f.shares * 5) as engagement
               FROM posts p JOIN feedback f ON p.id = f.post_id
               ORDER BY engagement DESC LIMIT 1"""
        ).fetchone()
        return dict(row) if row else None


def get_calendar_posts(start_date, end_date):
    with get_db() as conn:
        rows = conn.execute(
            """SELECT * FROM posts
               WHERE (DATE(created_at) BETWEEN ? AND ?)
                  OR (scheduled_date BETWEEN ? AND ?)
               ORDER BY COALESCE(scheduled_date, DATE(created_at)), slot""",
            (start_date, end_date, start_date, end_date)
        ).fetchall()
        return [dict(r) for r in rows]


# ── Documents CRUD ──

def create_document(title, topic, target_audience="", num_pages=15):
    with get_db() as conn:
        cur = conn.execute(
            """INSERT INTO documents (title, topic, target_audience, num_pages)
               VALUES (?, ?, ?, ?)""",
            (title, topic, target_audience, num_pages)
        )
        return cur.lastrowid


def get_document(doc_id):
    with get_db() as conn:
        row = conn.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone()
        return dict(row) if row else None


def get_all_documents(limit=50, offset=0):
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM documents ORDER BY created_at DESC LIMIT ? OFFSET ?",
            (limit, offset)
        ).fetchall()
        return [dict(r) for r in rows]


def update_document_status(doc_id, status, file_path="", file_size=0, error_message=""):
    with get_db() as conn:
        conn.execute(
            """UPDATE documents SET status = ?, file_path = ?, file_size = ?, error_message = ?
               WHERE id = ?""",
            (status, file_path, file_size, error_message, doc_id)
        )


def update_document_content(doc_id, content_json):
    with get_db() as conn:
        conn.execute("UPDATE documents SET content_json = ? WHERE id = ?", (content_json, doc_id))


def update_document_title(doc_id, title):
    with get_db() as conn:
        conn.execute("UPDATE documents SET title = ? WHERE id = ?", (title, doc_id))


def delete_document(doc_id):
    import os
    doc = get_document(doc_id)
    if doc and doc.get("file_path"):
        filepath = os.path.join(config.DOCUMENTS_DIR, doc["file_path"])
        if os.path.exists(filepath):
            os.unlink(filepath)
    with get_db() as conn:
        conn.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
