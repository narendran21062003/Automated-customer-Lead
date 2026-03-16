import os

env_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), '.env')
if os.path.exists(env_path):
    with open(env_path, 'r', encoding='utf-8') as f:
        for line in f:
            if '=' in line and not line.strip().startswith('#'):
                k, v = line.strip().split('=', 1)
                os.environ[k.strip()] = v.strip().strip('"').strip("'")

# ── API Keys ─────────────────────────────────────────────────
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")

# ── Database ─────────────────────────────────────────────────
DB_NAME = "leads_v2.db"

# ── Scouting ─────────────────────────────────────────────────
MAX_RESULTS_DEFAULT = 20
MAPS_URL            = "https://www.google.com/maps"
MINI_CRAWL_TIMEOUT  = 4.0   # seconds per background tab

# ── Gemini Models ─────────────────────────────────────────────
# Flash-Lite  = 1000 RPD free  → bulk processing (Update: Currently using 2.5-flash for both tiers due to quota)
# Flash       = 250  RPD free  → HOT leads only
GEMINI_MODEL_BULK   = "gemini-2.5-flash"
GEMINI_MODEL_HOT    = "gemini-2.5-flash"


# Rate-limit sleep (seconds between API calls)
GEMINI_SLEEP        = 12.0

# ── Anti-Bot ────────────────────────────────────────────────
JITTER_LO           = 2.5
JITTER_HI           = 5.5
SCROLL_PAUSE        = 3.0
PAGE_LOAD_WAIT      = 5.0

# ── UI ───────────────────────────────────────────────────────
DASHBOARD_TITLE = "Autonomous Lead Intelligence Engine v3.0"

# ── User Agents ───────────────────────────────────────────────
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/119.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/119.0.0.0 Safari/537.36",
]
