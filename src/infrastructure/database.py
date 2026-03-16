# ============================================================
# db_config.py  —  Enhanced v3.0  (SQLite)
# ============================================================
import sqlite3, json, os
from config.app_config import DB_NAME, GEMINI_API_KEY

def get_connection():
    # Store DB in data folder relative to project root
    db_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "data", DB_NAME)
    return sqlite3.connect(db_path)

def init_db():
    conn   = get_connection()
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS leads (
            id                  INTEGER PRIMARY KEY AUTOINCREMENT,
            business_name       TEXT NOT NULL,
            address             TEXT,
            category            TEXT,
            rating              REAL,
            review_count        INTEGER,
            website_url         TEXT,
            email               TEXT,
            phone               TEXT,
            review_snippets     TEXT,
            pain_points         TEXT,
            primary_pain_point  TEXT,
            lead_score          INTEGER NOT NULL DEFAULT 0,
            lead_heat           TEXT    NOT NULL DEFAULT 'Unqualified',
            mini_crawl_data     TEXT,
            deep_crawl_data     TEXT,
            deep_crawl_score    INTEGER,
            crm_status          TEXT DEFAULT 'New',
            notes               TEXT,
            created_at          DATETIME DEFAULT CURRENT_TIMESTAMP,
            synced_to_sheets    BOOLEAN  DEFAULT 0,
            industry_vertical   TEXT,
            dri_score           INTEGER,
            dri_label           TEXT,
            dri_breakdown       TEXT,
            aspect_scores       TEXT,
            targeted_aspect     TEXT,
            social_links        TEXT,
            page_title          TEXT,
            meta_description    TEXT,
            found_email         TEXT,
            UNIQUE(business_name, address)
        )
    ''')
    # Migrate: add new columns if DB already exists
    new_cols = [
        ("industry_vertical", "TEXT"),
        ("dri_score",         "INTEGER"),
        ("dri_label",         "TEXT"),
        ("dri_breakdown",     "TEXT"),
        ("aspect_scores",     "TEXT"),
        ("targeted_aspect",   "TEXT"),
        ("social_links",      "TEXT"),
        ("page_title",        "TEXT"),
        ("meta_description",  "TEXT"),
        ("found_email",       "TEXT"),
    ]
    existing = [r[1] for r in cursor.execute("PRAGMA table_info(leads)").fetchall()]
    for col, ctype in new_cols:
        if col not in existing:
            cursor.execute(f"ALTER TABLE leads ADD COLUMN {col} {ctype}")
    conn.commit(); conn.close()
    print(f"Database '{DB_NAME}' ready.")

def upsert_lead(lead):
    conn   = get_connection()
    cursor = conn.cursor()
    rs     = json.dumps(lead.get("review_snippets", []))
    mc     = json.dumps(lead.get("mini_crawl", {}))
    dc     = json.dumps(lead.get("deep_crawl_data", {}))
    cursor.execute('''
        INSERT INTO leads (
            business_name, address, category, rating, review_count,
            website_url, email, phone, review_snippets, pain_points,
            primary_pain_point, lead_score, lead_heat, mini_crawl_data,
            deep_crawl_data, deep_crawl_score, crm_status,
            industry_vertical, dri_score, dri_label, dri_breakdown,
            aspect_scores, targeted_aspect, social_links,
            page_title, meta_description, found_email
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        ON CONFLICT(business_name, address) DO UPDATE SET
            rating=excluded.rating, review_count=excluded.review_count,
            website_url=excluded.website_url, email=excluded.email,
            phone=excluded.phone, review_snippets=excluded.review_snippets,
            pain_points=excluded.pain_points,
            primary_pain_point=excluded.primary_pain_point,
            lead_score=excluded.lead_score, lead_heat=excluded.lead_heat,
            mini_crawl_data=excluded.mini_crawl_data,
            deep_crawl_data=excluded.deep_crawl_data,
            deep_crawl_score=excluded.deep_crawl_score,
            industry_vertical=excluded.industry_vertical,
            dri_score=excluded.dri_score, dri_label=excluded.dri_label,
            dri_breakdown=excluded.dri_breakdown,
            aspect_scores=excluded.aspect_scores,
            targeted_aspect=excluded.targeted_aspect,
            social_links=excluded.social_links,
            page_title=excluded.page_title,
            meta_description=excluded.meta_description,
            found_email=excluded.found_email
    ''', (
        lead["business_name"], lead.get("address"), lead.get("category"),
        lead.get("rating"), lead.get("review_count"), lead.get("website_url"),
        lead.get("email"), lead.get("phone"), rs,
        lead.get("pain_points"), lead.get("primary_pain_point"),
        lead.get("lead_score", 0), lead.get("lead_heat", "COLD"),
        mc, dc, lead.get("deep_crawl_score"), lead.get("crm_status","New"),
        lead.get("industry_vertical"), lead.get("dri_score"), lead.get("dri_label"),
        lead.get("dri_breakdown"), lead.get("aspect_scores"), lead.get("targeted_aspect"),
        json.dumps(lead.get("social_links", [])),
        lead.get("page_title"), lead.get("meta_description"), lead.get("found_email")
    ))
    conn.commit(); conn.close()

def batch_upsert_leads(leads):
    """Efficiently upsert multiple leads in a single transaction."""
    if not leads: return
    conn = get_connection(); cursor = conn.cursor()
    try:
        data = []
        for lead in leads:
            rs = json.dumps(lead.get("review_snippets", []))
            mc = json.dumps(lead.get("mini_crawl", {}))
            dc = json.dumps(lead.get("deep_crawl_data", {}))
            data.append((
                lead["business_name"], lead.get("address"), lead.get("category"),
                lead.get("rating"), lead.get("review_count"), lead.get("website_url"),
                lead.get("email"), lead.get("phone"), rs,
                lead.get("pain_points"), lead.get("primary_pain_point"),
                lead.get("lead_score", 0), lead.get("lead_heat", "COLD"),
                mc, dc, lead.get("deep_crawl_score"), lead.get("crm_status","New"),
                lead.get("industry_vertical"), lead.get("dri_score"), lead.get("dri_label"),
                lead.get("dri_breakdown"), lead.get("aspect_scores"), lead.get("targeted_aspect"),
                json.dumps(lead.get("social_links", [])),
                lead.get("page_title"), lead.get("meta_description"), lead.get("found_email")
            ))
        
        cursor.executemany('''
            INSERT INTO leads (
                business_name, address, category, rating, review_count,
                website_url, email, phone, review_snippets, pain_points,
                primary_pain_point, lead_score, lead_heat, mini_crawl_data,
                deep_crawl_data, deep_crawl_score, crm_status,
                industry_vertical, dri_score, dri_label, dri_breakdown,
                aspect_scores, targeted_aspect, social_links,
                page_title, meta_description, found_email
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            ON CONFLICT(business_name, address) DO UPDATE SET
                rating=excluded.rating, review_count=excluded.review_count,
                website_url=excluded.website_url, email=excluded.email,
                phone=excluded.phone, review_snippets=excluded.review_snippets,
                pain_points=excluded.pain_points,
                primary_pain_point=excluded.primary_pain_point,
                lead_score=excluded.lead_score, lead_heat=excluded.lead_heat,
                mini_crawl_data=excluded.mini_crawl_data,
                deep_crawl_data=excluded.deep_crawl_data,
                deep_crawl_score=excluded.deep_crawl_score,
                industry_vertical=excluded.industry_vertical,
                dri_score=excluded.dri_score, dri_label=excluded.dri_label,
                dri_breakdown=excluded.dri_breakdown,
                aspect_scores=excluded.aspect_scores,
                targeted_aspect=excluded.targeted_aspect,
                social_links=excluded.social_links,
                page_title=excluded.page_title,
                meta_description=excluded.meta_description,
                found_email=excluded.found_email
        ''', data)
        conn.commit()
    finally:
        conn.close()
def update_status(lead_id, status):
    conn = get_connection(); c = conn.cursor()
    c.execute("UPDATE leads SET crm_status=? WHERE id=?", (status, lead_id))
    conn.commit(); conn.close()

def update_notes(lead_id, notes):
    conn = get_connection(); c = conn.cursor()
    c.execute("UPDATE leads SET notes=? WHERE id=?", (notes, lead_id))
    conn.commit(); conn.close()

if __name__ == "__main__":
    init_db()
