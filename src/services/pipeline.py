import asyncio
from src.infrastructure.crawler.scout import MapScout
from src.services.analyst import Analyst
from src.infrastructure.crawler.deep_crawler import DeepCrawler
from src.infrastructure.database import upsert_lead, batch_upsert_leads, init_db
from src.infrastructure.google.sheets import sync_to_sheets
from concurrent.futures import ThreadPoolExecutor

_sync_pool = ThreadPoolExecutor(max_workers=5)

def run_pipeline(
    niche, location,
    max_results=20,
    sub_areas=None,
    near_me=False,
    deep_crawl=False,
    apps_script_url=None,
    sync_token=None,
    headless=True,         # False = browser visible on screen
    progress_callback=None
):
    def log(msg):
        print(msg)
        if progress_callback: progress_callback(msg)

    # ── 1. Init ───────────────────────────────────────────────
    log("Initialising database...")
    init_db()
    analyst = Analyst()

    # ── 2. Run Domain Steps ──────────────────────────────────
    queries = _build_query_list(niche, location, sub_areas, log)
    all_raw = _scout_all_queries(queries, max_results, headless, log)
    
    if not all_raw:
        log("No leads found even after top-up. Exiting."); return []

    leads = _deduplicate_and_filter(all_raw, log)
    
    # ── 5. Score & Initial Save ──────────────────────────────
    log("Scoring leads (deterministic)...")
    for lead in leads:
        analyst.analyze(lead)
    
    log(f"Saving {len(leads)} leads to local database...")
    batch_upsert_leads(leads)

    # ── 6. Optional Deep Crawl ────────────────────────────────
    if deep_crawl:
        _execute_deep_crawls(leads, headless, analyst, log)

    # ── 8. Final Sync (Google Sheets) ──────────────────────────
    # DATA CONSISTENCY FIX: Sync ONLY after all enrichment (deep crawl) is complete
    if apps_script_url:
        queue_leads_for_sync(leads, apps_script_url, sync_token, log)
    
    log(f"Pipeline complete. {len(leads)} leads processed.")
    return leads

def _execute_deep_crawls(leads, headless, analyst, log):
    log("Starting deep web crawl phase (Selenium)...")
    with DeepCrawler(headless=headless) as crawler:
        social_domains = ["instagram.com", "facebook.com", "twitter.com", "linkedin.com", "youtube.com", "t.me"]
        urls = []
        for lead in leads:
            u = lead.get("website_url")
            if u and not any(domain in u.lower() for domain in social_domains):
                urls.append(u)
        
        if urls:
            urls = list(set(urls))
            log(f"Deep crawling {len(urls)} unique business websites (skipping social-only links)...")
            results = crawler.batch_crawl(urls)
            url_map = dict(zip(urls, results))
            for lead in leads:
                u = lead.get("website_url")
                if u and u in url_map:
                    dc = url_map[u]
                    lead["deep_crawl_data"]  = dc
                    lead["deep_crawl_score"] = dc.get("deep_crawl_score", 0)
                    lead["social_links"]     = dc.get("deep_social_links", [])
                    
                    # New metadata fields
                    lead["page_title"]       = dc.get("page_title", "")
                    lead["meta_description"] = dc.get("meta_description", "")
                    if dc.get("found_email"):
                        lead["email"]        = dc["found_email"]
                        lead["found_email"]  = dc["found_email"]
                    
                    # Re-analyze DRI now that deep crawl data is available
                    analyst.analyze(lead)
            
            # Batch upsert after all processing is done
            log("Saving crawled results to database (batch)...")
            batch_upsert_leads(leads)
            log("Deep crawl complete.")

def queue_leads_for_sync(leads, apps_script_url, sync_token, log=None):
    if not apps_script_url or not apps_script_url.startswith("https://script.google.com/macros/"):
        if log: log("⚠️ Skipping sync: Invalid or insecure Webhook URL.")
        return

    if log: log("Queueing results for Google Sheets sync in background...")
    # Fire and forget into the global executor queue to avoid UI blocking.
    for lead in leads:
        _sync_pool.submit(sync_to_sheets, lead, apps_script_url, sync_token)

def _build_query_list(niche, location, sub_areas, log):
    queries = [f"{niche} in {location}"]
    if sub_areas:
        for area in sub_areas.split(","):
            area = area.strip()
            if area:
                queries.append(f"{niche} in {area}, {location}")
    log(f"Queries to run: {queries}")
    return queries

def _scout_all_queries(queries, max_results, headless, log):
    all_raw = []
    per_q   = max(1, max_results // len(queries))

    for i, query in enumerate(queries):
        log(f"Scouting ({i+1}/{len(queries)}): {query}")
        with MapScout(headless=headless) as scouter:
            raw = scouter.scout(query, max_results=per_q)
            all_raw.extend(raw)
            log(f"  Found {len(raw)} results.")

    if not all_raw:
        log("No leads found in initial search. Trying broader areas...")
        extra_queries = [f"best {query_item}" for query_item in queries[:2]] # Broader
        for query in extra_queries:
            log(f"Top-up Scouting: {query}")
            with MapScout(headless=headless) as scouter:
                raw = scouter.scout(query, max_results=max_results)
                all_raw.extend(raw)
            if len(all_raw) >= max_results: break
    return all_raw

def _deduplicate_and_filter(all_raw, log):
    log("Deduplicating results...")
    seen = {}
    for lead in all_raw:
        key = (lead["business_name"], lead.get("address") or "")
        if key not in seen:
            seen[key] = lead
    leads = list(seen.values())
    log(f"Unique leads: {len(leads)}")
    return leads
