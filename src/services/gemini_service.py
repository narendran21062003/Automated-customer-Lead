# ============================================================
# gemini_analyst.py  —  Enhanced v3.0
# 3-agent CrewAI-style pipeline using Gemini free tier.
# Flash-Lite  (1000 RPD) for all leads.
# Flash       (250  RPD) for HOT leads re-enrichment.
# Fallback templates used when API fails.
# ============================================================
import asyncio, json, time, random
import google.generativeai as genai
from config.app_config import GEMINI_API_KEY, GEMINI_MODEL_BULK, GEMINI_MODEL_HOT, GEMINI_SLEEP
from config.app_config import GEMINI_API_KEY, GEMINI_MODEL_BULK, GEMINI_MODEL_HOT, GEMINI_SLEEP

genai.configure(api_key=GEMINI_API_KEY)

# ── Helpers ──────────────────────────────────────────────────
def _safe_json(text: str) -> dict:
    """Extract first JSON object from model response text."""
    try:
        start = text.index("{"); end = text.rindex("}") + 1
        return json.loads(text[start:end])
    except Exception:
        return {}

async def _call_gemini(model_name: str, prompt: str) -> str:
    try:
        model    = genai.GenerativeModel(model_name)
        response = await model.generate_content_async(prompt)
        return response.text or ""
    except Exception as e:
        print(f"  [Gemini error] {e}")
        return ""

# ── Agent 1 — Gap Analyst ────────────────────────────────────
async def agent_gap_analyst(lead: dict) -> str:
    """Reads raw business data and identifies the primary gap."""
    reviews  = " | ".join((lead.get("review_snippets") or [])[:3]) or "No reviews available."
    mini     = lead.get("mini_crawl", {}) or {}
    vertical = lead.get("industry_vertical", "general")
    dri      = lead.get("dri_score", "?")
    prompt   = f"""
You are a senior digital growth consultant analyzing a local business.

Your job:
Identify the SINGLE most damaging digital problem hurting this business right now.

Business Information:
Name: {lead['business_name']}
Industry: {vertical}
Digital Readiness Index (DRI): {dri}/100

Website Info:
Title: {mini.get('title','None')}
CMS: {mini.get('cms_type','unknown')}
Booking System: {mini.get('has_booking',False)}
Chatbot: {mini.get('has_chatbot',False)}

Customer Review Snippets:
{reviews}

Pain Points Detected:
{lead.get('pain_points','')}

Write EXACTLY 2 short sentences:

Sentence 1:
Clearly describe the biggest digital weakness.

Sentence 2:
Explain how this problem is likely causing lost customers or lost revenue.

Rules:
• Be specific
• Avoid generic consulting language
• Mention real-world impact (slow site, no menu, booking friction, etc.)
• Max 35 words total
"""
    result = await _call_gemini(GEMINI_MODEL_BULK, prompt)
    return result.strip() if result else f"Critical gap: {lead.get('primary_pain_point','Not identified')}."

# ── Agent 2 — DRI Narrator ───────────────────────────────────
async def agent_dri_narrator(lead: dict, gap_analysis: str) -> str:
    """Narrates the DRI score in plain language."""
    dri   = lead.get("dri_score", 0)
    label = lead.get("dri_label", "")
    try:
        bd = json.loads(lead.get("dri_breakdown") or "{}")
    except Exception:
        bd = {}

    weak_dims = [k for k, v in bd.items() if v < 5]
    prompt    = f"""
You are explaining a Digital Readiness Score to a busy business owner.

Score:
DRI = {dri}/100
Category = {label}

Weak Areas:
{', '.join(weak_dims) if weak_dims else 'multiple areas'}

Context:
{gap_analysis}

Write ONE simple sentence (max 18 words) explaining what this score means for the business.

Rules:
• Plain English
• No technical terms
• Emphasize missed opportunities
• Must sound like advice to the owner
"""
    result = await _call_gemini(GEMINI_MODEL_BULK, prompt)
    return result.strip() if result else f"DRI {dri}/100 — {label}: significant digital gaps present."



# ── Orchestrator ─────────────────────────────────────────────
async def enrich_lead(lead: dict) -> dict:
    """Runs the 3-agent pipeline for one lead."""
    await asyncio.sleep(0)   # yield to event loop

    # Agent 1
    gap_analysis  = await agent_gap_analyst(lead)
    await asyncio.sleep(GEMINI_SLEEP)

    # Agent 2
    dri_narrative = await agent_dri_narrator(lead, gap_analysis)
    await asyncio.sleep(GEMINI_SLEEP)

    # Removed Agent 3 Hook Writer (legacy)
    lead["gap_analysis"]  = gap_analysis
    lead["dri_narrative"] = dri_narrative
    return lead

async def batch_process_hooks(leads: list) -> list:
    """Process leads with controlled concurrency to respect rate limits."""
    # Limit parallel processing to 2 concurrent leads to avoid blowing up the free-tier rate limit
    sem = asyncio.Semaphore(2)

    async def _process_single(i, lead):
        async with sem:
            print(f"  [Gemini] Enriching lead {i+1}/{len(leads)}: {lead.get('business_name','?')}")
            try:
                return await enrich_lead(lead)
            except Exception as e:
                print(f"  [Gemini fallback] {e}")
                lead["gap_analysis"] = lead.get("gap_analysis", "Reviewing business data...")
                lead["dri_narrative"] = lead.get("dri_narrative", "Analyzing digital gaps...")
                return lead

    tasks = [_process_single(i, lead) for i, lead in enumerate(leads)]
    enriched = await asyncio.gather(*tasks)
    return enriched

if __name__ == "__main__":
    test = {"business_name":"Test Cafe","primary_pain_point":"No Website",
            "lead_heat":"HOT","industry_vertical":"restaurant",
            "dri_score":22,"dri_label":"Digitally Absent",
            "review_snippets":["Service was slow and no online menu"]}
    result = asyncio.run(batch_process_hooks([test]))
    print(json.dumps(result[0], indent=2, default=str))
