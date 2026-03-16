# ============================================================
# dashboard.py  —  Enhanced v3.1
# Features:
#   • Visible Browser toggle (headless on/off)
#   • DRI score column + progress bars
#   • Aspect radar chart
#   • 2D scatter: DRI vs Lead Score (4-quadrant)
#   • Industry vertical filter
#   • HOT/WARM/COOL/COLD colour badges
#   • Deep crawl signal icons
#   • Full CRM: status, notes, mail client
#   • CSV + Excel export
#   • 📧 AI Email Composer — Gmail / Outlook / mailto links
# ============================================================
import streamlit as st
import pandas as pd
import sqlite3, json, io, urllib.parse, os, sys, requests as http_requests, threading
import plotly.express as px
import plotly.graph_objects as go

# Add the project root to sys.path so we can import 'src'
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from src.services.pipeline import run_pipeline, queue_leads_for_sync
from src.infrastructure.crawler.deep_crawler import DeepCrawler
from src.services.analyst import Analyst
from src.infrastructure.database import get_connection, init_db, upsert_lead, update_status as db_update_status, update_notes as db_update_notes

st.set_page_config(page_title="Lead Intelligence Engine v3.0", layout="wide", page_icon="🎯")

if "sheets_webhook_url" not in st.session_state:
    st.session_state["sheets_webhook_url"] = ""

# ── Custom CSS ───────────────────────────────────────────────
st.markdown("""
<style>
.hot-badge   {background:#ef4444;color:white;padding:2px 10px;border-radius:12px;font-weight:700;font-size:12px;}
.warm-badge  {background:#f97316;color:white;padding:2px 10px;border-radius:12px;font-weight:700;font-size:12px;}
.cool-badge  {background:#3b82f6;color:white;padding:2px 10px;border-radius:12px;font-weight:700;font-size:12px;}
.cold-badge  {background:#9ca3af;color:white;padding:2px 10px;border-radius:12px;font-weight:700;font-size:12px;}
.dri-absent  {background:#fef2f2;border-left:4px solid #ef4444;padding:4px 8px;border-radius:4px;}
.dri-basic   {background:#fff7ed;border-left:4px solid #f97316;padding:4px 8px;border-radius:4px;}
.dri-develop {background:#eff6ff;border-left:4px solid #3b82f6;padding:4px 8px;border-radius:4px;}
.dri-mature  {background:#f0fdf4;border-left:4px solid #22c55e;padding:4px 8px;border-radius:4px;}
.metric-card {background:#f8fafc;border:1px solid #e2e8f0;border-radius:8px;padding:12px;text-align:center;}
.email-box   {background:#f0f9ff;border:1px solid #bae6fd;border-radius:8px;padding:12px;margin-top:8px;}
.email-label {font-size:11px;font-weight:700;color:#0369a1;text-transform:uppercase;letter-spacing:.5px;margin-bottom:4px;}
</style>
""", unsafe_allow_html=True)

# ── DB helpers ───────────────────────────────────────────────
init_db()

def load_data():
    conn = get_connection()
    df   = pd.read_sql_query("SELECT * FROM leads ORDER BY lead_score DESC, id ASC", conn)
    conn.close()
    st.session_state["current_df"] = df
    return df

# Optimized state wrappers
def update_status(lead_id, status):
    db_update_status(lead_id, status)
    if "current_df" in st.session_state:
        df = st.session_state["current_df"]
        df.loc[df['id'] == lead_id, 'crm_status'] = status
        st.session_state["current_df"] = df

def update_notes(lead_id, notes):
    db_update_notes(lead_id, notes)
    if "current_df" in st.session_state:
        df = st.session_state["current_df"]
        df.loc[df['id'] == lead_id, 'notes'] = notes
        st.session_state["current_df"] = df

def heat_badge(heat):
    m = {"High Priority": "hot", "Medium Priority": "warm", "Low Priority": "cool", "Unqualified": "cold"}
    cls = m.get(heat, "cold")
    return f'<span class="{cls}-badge">{heat}</span>'

def dri_class(label):
    if "Absent"     in (label or ""): return "dri-absent"
    if "Basic"      in (label or ""): return "dri-basic"
    if "Developing" in (label or ""): return "dri-develop"
    return "dri-mature"

# ── Email Composer Helpers ───────────────────────────────────
from src.services.email_builder import (
    SENDER_NAME, SENDER_BRAND, EMAIL_TONES, EMAIL_TEMPLATES,
    generate_email_with_gemini, build_gmail_link, build_outlook_link, build_mailto_link
)

def render_email_composer(row, key_prefix: str):
    """Full email composer UI embedded in every lead card."""
    email = row.get("found_email") or row.get("email")

    with st.expander("📧 Email Composer", expanded=False):
        if not email:
            st.warning("⚠️ No email address found for this lead. Run a Deep Crawl to discover contact emails.")
            # Still let them compose and copy
            email_override = st.text_input("Enter email manually", placeholder="owner@business.com",
                                           key=f"email_override_{key_prefix}")
            if email_override:
                email = email_override
            else:
                return

        st.markdown(f"**To:** `{email}`")

        ec1, ec2 = st.columns(2)
        tone_choice     = ec1.selectbox("Tone", list(EMAIL_TONES.keys()),     key=f"tone_{key_prefix}")
        template_choice = ec2.selectbox("Template", list(EMAIL_TEMPLATES.keys()), key=f"tmpl_{key_prefix}")
        custom_note = st.text_input("➕ Extra context for the AI (optional)",
                                    placeholder="e.g. We spoke at an event last week",
                                    key=f"cnote_{key_prefix}")

        # Session state keys for this lead's draft
        subj_input_key = f"subj_input_{key_prefix}"
        body_input_key = f"body_input_{key_prefix}"

        gen_col, _ = st.columns([1, 3])
        if gen_col.button("✨ Generate AI Email", key=f"gen_{key_prefix}", width="stretch"):
            with st.spinner("Crafting personalised email..."):
                result = generate_email_with_gemini(
                    row.to_dict() if hasattr(row, "to_dict") else row,
                    tone     = EMAIL_TONES[tone_choice],
                    template_type = EMAIL_TEMPLATES[template_choice],
                    custom_note   = custom_note,
                )
                if "error" in result:
                    st.warning(f"⚠️ Gemini used the standard template. API Error: {result['error']}")
                else:
                    st.success("Custom Gemini email generated!")

                st.session_state[subj_input_key] = result["subject"]
                st.session_state[body_input_key] = result["body"]

        # Editable subject + body
        subject = st.text_input(
            "Subject",
            value = st.session_state.get(subj_input_key) or f"Quick question about {row.get('business_name','')}",
            key   = subj_input_key,
        )
        body = st.text_area(
            "Email Body",
            value  = st.session_state.get(body_input_key) or (
                        f"Hi there,\n\nI came across {row.get('business_name','')} and wanted to reach out.\n\n"
                        f"I noticed a few areas where we could help improve your digital presence.\n\nWould love to connect.\n\nBest,\n{SENDER_NAME}"
                    ),
            height = 220,
            key    = body_input_key,
        )

        # ── Send buttons ──────────────────────────────────────
        st.markdown("**Send via:**")
        sb1, sb2, sb3, sb4, sb5 = st.columns(5)

        gmail_url   = build_gmail_link(email, subject, body)
        outlook_url = build_outlook_link(email, subject, body)
        mailto_url  = build_mailto_link(email, subject, body)

        sb1.markdown(f'<a href="{gmail_url}" target="_blank" style="display:block;text-align:center;background:#EA4335;color:white;padding:8px;border-radius:6px;text-decoration:none;font-weight:600;font-size:13px;">📬 Gmail</a>', unsafe_allow_html=True)
        sb2.markdown(f'<a href="{outlook_url}" target="_blank" style="display:block;text-align:center;background:#0078D4;color:white;padding:8px;border-radius:6px;text-decoration:none;font-weight:600;font-size:13px;">📘 Outlook</a>', unsafe_allow_html=True)
        sb3.markdown(f'<a href="{mailto_url}" style="display:block;text-align:center;background:#374151;color:white;padding:8px;border-radius:6px;text-decoration:none;font-weight:600;font-size:13px;">✉️ Mail App</a>', unsafe_allow_html=True)

        if sb4.button("🚀 Auto Send", key=f"auto_send_{key_prefix}", width="stretch"):
            from src.infrastructure.google.gmail import send_email_background, is_authenticated
            if not is_authenticated():
                st.error("⚠️ Not authenticated! Please run `python gmail_auth.py` first.")
            else:
                with st.spinner("Sending email..."):
                    success, msg_id = send_email_background(email, subject, body)
                    if success:
                        st.success(f"✅ Sent! Message ID: {msg_id}")
                    else:
                        st.error(f"❌ Failed to send: {msg_id}")

        # Copy to clipboard via text area trick
        if sb5.button("📋 Copy Body", key=f"copy_{key_prefix}", width="stretch"):
            st.session_state[f"copied_{key_prefix}"] = body
        if st.session_state.get(f"copied_{key_prefix}"):
            st.code(st.session_state[f"copied_{key_prefix}"], language=None)
            st.caption("👆 Select all and copy from above.")

# ── Sidebar ──────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## 🔍 Lead Discovery")
    niche        = st.text_input("Niche / Business Type", "Restaurants")
    location     = st.text_input("District", "Tirunelveli")
    num_leads    = st.slider("Number of Leads", 5, 300, 20)
    inner_areas  = st.text_area("Inner Areas (comma separated)", placeholder="Palayamkottai, Ambasamudram")

    st.markdown("---")
    st.markdown("### ⚙️ Options")
    show_browser   = st.checkbox("👁 Show Browser (Visible Window)", value=False,
                                  help="Uncheck = silent headless mode. Check = watch Chrome navigate Maps in real time.")
    deep_crawl     = st.checkbox("🕷 Run Deep Web Crawl (Selenium)", value=False)
    st.markdown("---")
    st.markdown("### 📧 Email Settings")
    SENDER_NAME  = st.text_input("Your Name / Agency", value="Your Agency",  key="sender_name")
    SENDER_BRAND = st.text_input("Brand / Team Name",  value="Digital Growth Team", key="sender_brand")

    st.markdown("---")
    run_btn = st.button("🚀 Start Scouting", width="stretch", type="primary")

    if run_btn:
        sheets_url = st.session_state.get("sheets_webhook_url", "").strip()
        if sheets_url and not sheets_url.startswith("https://"):
            st.error("⚠️ **Invalid Webhook URL detected!** Please provide a secure URL starting with `https://`. It looks like you might have pasted a Google Sheets ID instead of the Apps Script Web App URL.\n\nPlease follow the 'Setup Instructions' above carefully to deploy the script as a Web App, and then paste the URL that starts with `https://script.google.com/macros/...`")
            st.stop()
            
        status_box = st.empty()
        def update_status_cb(msg): status_box.info(f"⏳ {msg}")
        with st.spinner("Running pipeline..."):
            run_pipeline(
                niche, location,
                max_results   = num_leads,
                sub_areas     = inner_areas,
                deep_crawl    = deep_crawl,
                apps_script_url = sheets_url or None,
                sync_token    = st.session_state.get("sheets_sync_token", "").strip() or None,
                headless      = not show_browser,   # visible = not headless
                progress_callback = update_status_cb,
            )
        st.success("✅ Scouting complete!")
        st.rerun()

    st.markdown("---")
    if st.button("🗑️ Clear All Leads", width="stretch"):
        conn = get_connection(); c = conn.cursor()
        c.execute("DELETE FROM leads")
        conn.commit(); conn.close()
        st.warning("All leads deleted.")
        st.rerun()

# ── Load data ────────────────────────────────────────────────
df = load_data()

# ── Data Filtering (applied globally) ───────────────────────
# We define filters here so the sidebar sync button can see the filtered result (P4.2 fix)
heat_opts = ["High Priority", "Medium Priority", "Low Priority", "Unqualified"]
all_status_opts = ["New", "Contacted", "Follow-Up", "Closed", "Lost"]
vert_opts = ["All"] + sorted(df.industry_vertical.dropna().unique().tolist()) if "industry_vertical" in df.columns else ["All"]

with st.sidebar:
    st.markdown("---")
    st.markdown("### 🛠️ View Filters")
    heat_filter = st.multiselect("Lead Heat", heat_opts, default=["High Priority", "Medium Priority"], key="heat_f")
    status_filter = st.multiselect("CRM Status", all_status_opts, default=all_status_opts, key="status_f")
    vert_filter = st.selectbox("Industry Vertical", vert_opts, key="vert_f")
    score_range = st.slider("Min Lead Score", 0, 100, 0, key="score_f")

# Apply filters
fdf = df[df.lead_heat.isin(heat_filter) & df.crm_status.isin(status_filter) & (df.lead_score >= score_range)]
if vert_filter != "All" and "industry_vertical" in fdf.columns:
    fdf = fdf[fdf.industry_vertical == vert_filter]

# Crucial: Save the filtered view to session state for the sync button (P4.2 fix)
st.session_state["current_df"] = fdf

# ── Title ────────────────────────────────────────────────────
st.markdown("# 🎯 Autonomous Lead Intelligence Engine")
st.markdown("*Enhanced v3.1 — DRI · Aspect Sentiment · Multi-Agent Gemini · Industry Vertical · AI Email Composer*")

if df.empty:
    st.info("No leads yet. Configure a search in the sidebar and click **Start Scouting**.")
    st.stop()

# ── Sidebar export ───────────────────────────────────────────
with st.sidebar:
    st.markdown("---")
    st.markdown("### 📥 Export")
    csv_data = df.to_csv(index=False).encode()
    st.download_button("Download CSV", csv_data, "leads.csv", "text/csv", width="stretch")
    try:
        buf = io.BytesIO()
        with pd.ExcelWriter(buf, engine="openpyxl") as w:
            df.to_excel(w, index=False, sheet_name="Leads")
        st.download_button("Download Excel", buf.getvalue(), "leads.xlsx",
                           "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                           width="stretch")
    except Exception:
        pass

    # ── Bulk Email CSV Export ─────────────────────────────────
    st.markdown("---")
    st.markdown("### 📧 Bulk Email Export")
    st.caption("Export leads with email for outreach in mail tools.")
    email_leads = df[df["email"].notna() | df.get("found_email", pd.Series(dtype=str)).notna()].copy() if "found_email" in df.columns else df[df["email"].notna()].copy()
    if not email_leads.empty:
        email_export_cols = ["business_name","email","found_email","phone","lead_score","lead_heat",
                             "primary_pain_point","industry_vertical","crm_status"]
        available_cols = [c for c in email_export_cols if c in email_leads.columns]
        email_csv = email_leads[available_cols].to_csv(index=False).encode()
        st.download_button(
            f"📬 Download Email List ({len(email_leads)} leads)",
            email_csv, "email_leads.csv", "text/csv",
            width="stretch"
        )
    else:
        st.caption("No leads with emails found yet.")

    # ── Google Sheets Update ─────────────────────────────────
    st.markdown("---")
    st.markdown("### 📊 Google Sheets Sync")
    st.caption("Auto-sync scouted leads to Google Sheets.")
    st.text_input("Webhook URL (Apps Script)", key="sheets_webhook_url", help="Must start with https://script.google.com/macros/")
    st.text_input("Sync Token (Required)", key="sheets_sync_token", type="password", help="You MUST set a SYNC_TOKEN in your Google Apps Script properties and enter it here for security.")
    
    with st.expander("🛠️ Setup Instructions"):
        st.markdown("⚠️ **DO NOT paste the Google Sheets ID from your browser URL bar.** You must deploy an Apps Script Web App.\n\n"
                    "1. Open your Google Sheet.\n"
                    "2. Go to **Extensions > Apps Script**.\n"
                    "3. Upload the script below and click 'Save'.\n"
                    "4. Click **Deploy > New deployment**.\n"
                    "5. Choose **Web App**, Execute as **Me**, Access **Anyone**.\n"
                    "6. Copy the **Web App URL** (starts with `https://script.google.com/macros/...`) and paste it above.")
        
        @st.cache_data
        def get_sheets_script():
            try:
                script_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "resources", "google_sheets_script.js")
                with open(script_path, "r", encoding="utf-8") as f:
                    return f.read()
            except Exception:
                return "Error loading script file."
        
        js_code = get_sheets_script()
        st.download_button("📥 Download Apps Script Code", js_code, "google_sheets_script.js", "text/javascript", width="stretch")

    if "is_syncing" not in st.session_state:
        st.session_state["is_syncing"] = False

    sync_btn = st.button("🔄 Push Current View to Sheets", help="Sends all currently filtered results to your spreadsheet.", width="stretch", disabled=st.session_state["is_syncing"])
    if sync_btn:
        sheets_url = st.session_state.get("sheets_webhook_url", "").strip()
        # SSRF Protection: Ensure it's a script.google.com URL
        if not sheets_url or not sheets_url.startswith("https://script.google.com/macros/"):
            st.error("⚠️ Please provide a valid Apps Script Web App URL first (must start with https://script.google.com/macros/).")
        else:
            # Use data from session state for robustness
            df_to_sync = st.session_state.get("current_df")
            if df_to_sync is not None and not df_to_sync.empty:
                try:
                    st.session_state["is_syncing"] = True
                    # Capture static values for the background thread
                    token = st.session_state.get("sheets_sync_token", "").strip() or None
                    
                    # Create a copy for the background thread to ensure thread safety
                    df_copy = df_to_sync.copy()
                    
                    # Run IO-bound sync and CPU-bound serialization in background thread (P4.1)
                    def bg_sync_safe(df_obj, url, t):
                        try:
                            # Perform serialization in background to keep UI responsive
                            data = df_obj.to_dict('records')
                            # DEBUG: Verify count
                            print(f"Manual sync: pushing {len(data)} leads to {url}")
                            queue_leads_for_sync(leads=data, apps_script_url=url, sync_token=t)
                            print(f"Manual sync: completed for {len(data)} leads.")
                        except Exception as e:
                            # Print to terminal for debugging
                            print(f"Manual sync error (bg): {e}")
                    
                    threading.Thread(target=bg_sync_safe, args=(df_copy, sheets_url, token), daemon=True).start()
                    st.toast(f"✅ Manual sync started for {len(df_to_sync)} results!")
                    # Reset lock in main thread or let it clear on next rerun
                    st.session_state["is_syncing"] = False
                except Exception as e:
                    st.error(f"⚠️ Error preparing data: {e}")
            else:
                st.warning("⚠️ No data available to sync. Run a search first.")

# ── KPI row ──────────────────────────────────────────────────
k1, k2, k3, k4, k5, k6 = st.columns(6)
k1.metric("Total Leads",    len(df))
k2.metric("🔴 High Priority",   len(df[df.lead_heat == "High Priority"]))
k3.metric("🟠 Medium Priority", len(df[df.lead_heat == "Medium Priority"]))
k4.metric("Avg Lead Score", f"{df.lead_score.mean():.1f}")
avg_dri = df.dri_score.mean() if "dri_score" in df.columns and df.dri_score.notna().any() else 0
k5.metric("Avg DRI",        f"{avg_dri:.0f}/100")
k6.metric("With Email",     df.email.notna().sum())

st.markdown("---")

# ── Tabs ─────────────────────────────────────────────────────
t1, t2, t3 = st.tabs(["📋 Lead Workspace", "📊 Analytics Dashboard", "🔬 Deep Crawl Intel"])

# ═══════════════════════════════════════════
# TAB 1 — LEAD WORKSPACE
# ═══════════════════════════════════════════
with t1:
    st.caption(f"Showing **{len(fdf)}** of {len(df)} leads based on filters.")

    for _, row in fdf.iterrows():
        with st.expander(f"{row['business_name']}  •  Score: {row['lead_score']}  •  {row.get('primary_pain_point','?')}"):
            # Heat + DRI header
            col_h, col_d = st.columns([1, 3])
            with col_h:
                st.markdown(heat_badge(row.get("lead_heat","COLD")), unsafe_allow_html=True)
                dri   = row.get("dri_score")
                dlabel= row.get("dri_label","")
                if dri is not None:
                    st.progress(int(dri)/100, text=f"DRI {int(dri)}/100")
                    st.markdown(f'<div class="{dri_class(dlabel)}">{dlabel}</div>', unsafe_allow_html=True)
            with col_d:
                st.markdown(f"**Vertical:** {row.get('industry_vertical','?')}")
                st.markdown(f"**Address:** {row.get('address','N/A')}")
                st.markdown(f"**Rating:** {'⭐'*round(row.get('rating',0))} {row.get('rating','?')}")
                if row.get('website_url'):
                    st.markdown(f"**Website:** [{row['website_url']}]({row['website_url']})")
                
                # Social Links display
                slinks = []
                try: 
                    if row.get("social_links"):
                        slinks = json.loads(row["social_links"])
                except: pass
                if slinks:
                    st.markdown("**Social Links:** " + " ".join([f"[🔗]({l})" for l in slinks]))

            # Contact + Actions row
            ca, cb = st.columns([2, 4])
            with ca:
                email = row.get('found_email') or row.get('email')
                if email:
                    st.markdown(f"📧 **`{email}`**")
                else:
                    st.markdown(f"📧 `N/A`")
                st.markdown(f"📞 `{row.get('phone') or 'N/A'}`")
            with cb:
                new_s = st.selectbox("Status", ["New","Contacted","Follow-Up","Closed","Lost"],
                                     index=["New","Contacted","Follow-Up","Closed","Lost"].index(row.get("crm_status","New")),
                                     key=f"s_{row['id']}")
                if new_s != row.get("crm_status"):
                    update_status(row["id"], new_s); st.rerun()

                # Manual Deep Crawl Button
                if row.get("website_url") and (not row.get("deep_crawl_data") or row.get("deep_crawl_data") == "{}"):
                    if st.button("🕷 Run Deep Crawl", key=f"dc_{row['id']}", width="stretch"):
                        with st.spinner(f"Crawling {row['business_name']}..."):
                            with DeepCrawler(headless=not show_browser) as crawler:
                                res = crawler.crawl(row["website_url"])
                            # Update lead object for re-analysis
                            lead_dict = row.to_dict()
                            lead_dict["deep_crawl_data"] = res
                            lead_dict["deep_crawl_score"] = res.get("deep_crawl_score", 0)
                            lead_dict["social_links"] = res.get("deep_social_links", [])
                            Analyst().analyze(lead_dict)
                            upsert_lead(lead_dict)
                            st.success("Deep crawl complete!")
                            st.rerun()

            # ── Email Composer (full width, below contact row) ──
            render_email_composer(row, key_prefix=str(row['id']))

            # Aspect scores radar
            if row.get("aspect_scores"):
                try:
                    asp = json.loads(row["aspect_scores"])
                    asp_df = pd.DataFrame({"Aspect": list(asp.keys()), "Score": list(asp.values())})
                    fig_asp = go.Figure(go.Scatterpolar(
                        r   = asp_df["Score"].tolist(),
                        theta = asp_df["Aspect"].tolist(),
                        fill = "toself",
                        line_color = "#3b82f6",
                    ))
                    fig_asp.update_layout(
                        polar  = dict(radialaxis=dict(visible=True, range=[-3,3])),
                        height = 220, margin=dict(l=20,r=20,t=20,b=10),
                        showlegend=False,
                    )
                    st.plotly_chart(fig_asp, width="stretch", key=f"asp_{row['id']}")
                except Exception: pass

            # Pain points breakdown
            if row.get("pain_points"):
                st.caption(f"**Potential Gaps:** {row['pain_points']}")

            # Recent Reviews Display
            rs = []
            try:
                if row.get("review_snippets"):
                    rs = json.loads(row["review_snippets"])
            except: pass
            if rs:
                with st.expander("💬 Recent Reviews", expanded=False):
                    for r in rs:
                        st.markdown(f"> *\"{r}\"*")

            # Notes
            existing_note = row.get("notes") or ""
            new_note = st.text_area("Notes", value=existing_note, key=f"n_{row['id']}", height=60)
            if new_note != existing_note:
                update_notes(row["id"], new_note)

# ═══════════════════════════════════════════
# TAB 2 — ANALYTICS
# ═══════════════════════════════════════════
with t2:
    a1, a2 = st.columns(2)

    # Heat donut
    with a1:
        hc = df.lead_heat.value_counts()
        color_map = {"High Priority":"#ef4444","Medium Priority":"#f97316","Low Priority":"#3b82f6","Unqualified":"#9ca3af"}
        fig_h = px.pie(values=hc.values, names=hc.index, hole=0.4,
                       title="Lead Heat Distribution",
                       color=hc.index, color_discrete_map=color_map)
        st.plotly_chart(fig_h, width="stretch")

    # Pain treemap
    with a2:
        pp_counts = df.primary_pain_point.value_counts().reset_index()
        pp_counts.columns = ["pain","count"]
        fig_p = px.treemap(pp_counts, path=["pain"], values="count",
                           title="Primary Pain Points", color="count",
                           color_continuous_scale="Blues")
        st.plotly_chart(fig_p, width="stretch")

    # 2D Scatter — DRI vs Lead Score (research paper visualization)
    if "dri_score" in df.columns and df.dri_score.notna().any():
        st.markdown("### 🎯 DRI vs Lead Score — 4-Quadrant Segmentation")
        st.caption("**Bottom-right quadrant (High Score, Low DRI) = Primary Targets** — highest digital gaps + highest urgency.")
        fig_s = px.scatter(
            df.dropna(subset=["dri_score","lead_score"]),
            x="dri_score", y="lead_score",
            color="lead_heat",
            hover_name="business_name",
            hover_data=["primary_pain_point","industry_vertical"],
            size_max=12,
            color_discrete_map={"High Priority":"#ef4444","Medium Priority":"#f97316","Low Priority":"#3b82f6","Unqualified":"#9ca3af"},
            labels={"dri_score":"Digital Readiness Index (DRI)","lead_score":"Lead Score"},
            title="DRI vs Lead Score — Business Segmentation",
        )
        # Quadrant lines
        fig_s.add_vline(x=50, line_dash="dash", line_color="gray", opacity=0.5)
        fig_s.add_hline(y=60, line_dash="dash", line_color="gray", opacity=0.5)
        fig_s.add_annotation(x=20,y=90,text="PRIMARY TARGETS",showarrow=False,
                              font=dict(color="#ef4444",size=11,family="Arial Black"))
        fig_s.add_annotation(x=75,y=90,text="Growing Prospects",showarrow=False,
                              font=dict(color="#3b82f6",size=11))
        fig_s.add_annotation(x=20,y=30,text="Low Priority",showarrow=False,
                              font=dict(color="#9ca3af",size=11))
        fig_s.add_annotation(x=75,y=30,text="Already Digital",showarrow=False,
                              font=dict(color="#22c55e",size=11))
        fig_s.update_layout(height=480)
        st.plotly_chart(fig_s, width="stretch")

    b1, b2 = st.columns(2)

    # Removed Category Avg Score Bar

    # Vertical distribution
    with b2:
        if "industry_vertical" in df.columns and df.industry_vertical.notna().any():
            vc = df.industry_vertical.value_counts()
            fig_v = px.bar(x=vc.index, y=vc.values, title="Leads by Industry Vertical",
                           labels={"x":"Vertical","y":"Count"}, color=vc.values,
                           color_continuous_scale="Blues")
            st.plotly_chart(fig_v, width="stretch")

    # Aggregate aspect radar (all leads average)
    asp_cols = ["speed","quality","pricing","digital","staff","facility"]
    if "aspect_scores" in df.columns and df.aspect_scores.notna().any():
        st.markdown("### 📡 Aggregate Aspect Sentiment (All Leads)")
        agg = {a: 0 for a in asp_cols}; count = 0
        for val in df.aspect_scores.dropna():
            try:
                d = json.loads(val)
                for a in asp_cols:
                    agg[a] += d.get(a, 0)
                count += 1
            except Exception: pass
        if count > 0:
            avg_asp = {a: round(agg[a]/count, 2) for a in asp_cols}
            fig_agg = go.Figure(go.Scatterpolar(
                r     = list(avg_asp.values()),
                theta = list(avg_asp.keys()),
                fill  = "toself", line_color="#f97316",
                name  = "Avg Aspect Score"
            ))
            fig_agg.update_layout(polar=dict(radialaxis=dict(visible=True,range=[-3,3])),
                                  height=350, showlegend=False,
                                  title="Average Aspect Sentiment Across All Leads")
            st.plotly_chart(fig_agg, width="stretch")
            st.caption("Values range from -3 (very negative) to +3 (very positive). "
                       "Most negative aspect = your primary service pitch angle.")

# ═══════════════════════════════════════════
# TAB 3 — DEEP CRAWL INTEL
# ═══════════════════════════════════════════
with t3:
    dcdf = df[df.deep_crawl_data.notna() & (df.deep_crawl_data != "{}")]
    
    # Batch trigger for pending deep crawls
    pending = df[df.website_url.notna() & (df.deep_crawl_data.isna() | (df.deep_crawl_data == "{}"))]
    if not pending.empty:
        c1, c2 = st.columns([3, 1])
        c1.info(f"There are **{len(pending)}** leads with websites that haven't been deep-crawled yet.")
        if "is_crawling" not in st.session_state:
            st.session_state["is_crawling"] = False

        if c2.button("🚀 Batch Deep Crawl All", width="stretch", disabled=st.session_state["is_crawling"]):
            st.session_state["is_crawling"] = True
            def run_batch_crawl_task(pending_leads, is_headless):
                try:
                    import concurrent.futures
                    
                    def crawl_single_lead(prow_tuple):
                        _, prow = prow_tuple
                        try:
                            with DeepCrawler(headless=is_headless) as crawler:
                                res = crawler.crawl(prow["website_url"])
                                if res:
                                    pdict = prow.to_dict()
                                    pdict["deep_crawl_data"] = res
                                    pdict["deep_crawl_score"] = res.get("deep_crawl_score", 0)
                                    pdict["social_links"] = res.get("deep_social_links", [])
                                    Analyst().analyze(pdict)
                                    return pdict
                        except Exception as e:
                            print(f"Background crawl error for {prow.get('business_name')}: {e}")
                        return None

                    # Use a small pool to avoid overwhelming resources (P3.1 logic)
                    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
                        results = list(executor.map(crawl_single_lead, pending_leads.iterrows()))
                    
                    # Filter out failed crawls and batch save (P4.3 logic)
                    to_save = [r for r in results if r is not None]
                    if to_save:
                        from src.infrastructure.database import batch_upsert_leads
                        batch_upsert_leads(to_save)
                    print("Batch deep crawl completed.")
                finally:
                    pass # Don't update session state in thread
            
            threading.Thread(target=run_batch_crawl_task, args=(pending, not show_browser), daemon=True).start()
            st.toast("🚀 Batch deep crawl started in background (2 concurrent workers)!")
            st.info("The crawl is running in the background. Refresh in a few minutes to see results.")
            # Clear lock in main thread
            st.session_state["is_crawling"] = False
            st.rerun()

    if dcdf.empty:
        st.info("No deep crawl data yet. Enable 'Run Deep Web Crawl' in the sidebar and scout again.")
    else:
        st.markdown(f"Deep crawl data available for **{len(dcdf)}** leads.")

        check = lambda v: "✅" if v else "❌"
        for _, row in dcdf.iterrows():
            try:
                dc = json.loads(row.get("deep_crawl_data") or "{}")
            except Exception:
                dc = {}
            if not dc: continue
            with st.expander(f"🌐 {row['business_name']}  —  Deep Score: {row.get('deep_crawl_score',0)}/8"):
                d1,d2,d3,d4 = st.columns(4)
                d1.markdown(f"{check(dc.get('deep_has_analytics'))} **Analytics**")
                d1.markdown(f"{check(dc.get('deep_has_contact_form'))} **Contact Form**")
                d2.markdown(f"{check(dc.get('deep_has_whatsapp'))} **WhatsApp**")
                d2.markdown(f"{check(dc.get('deep_has_booking'))} **Booking**")
                d3.markdown(f"{check(dc.get('deep_has_cart'))} **Cart / Shop**")
                d3.markdown(f"{check(dc.get('deep_has_blog'))} **Blog**")
                d4.markdown(f"{check(dc.get('deep_is_mobile_friendly'))} **Mobile Friendly**")
                d4.markdown(f"{check(dc.get('deep_has_ssl'))} **HTTPS / SSL**")
                
                if row.get("page_title"):
                    st.markdown(f"📌 **Title:** `{row['page_title']}`")
                if row.get("meta_description"):
                    st.markdown(f"📝 **Meta:** *{row['meta_description']}*")
                
                if dc.get("deep_crawl_notes"):
                    st.caption(f"📝 {dc['deep_crawl_notes']}")
                if dc.get("deep_social_links"):
                    st.caption(f"🔗 Social: {', '.join(dc['deep_social_links'])}")
                if dc.get("deep_industry_signals"):
                    st.markdown("**Industry-Specific Signals Detected:**")
                    for ind, kws in dc["deep_industry_signals"].items():
                        st.caption(f"🏷️ **{ind.title()}**: `{', '.join(kws)}`")

        # Deep crawl aggregate bar chart
        bool_fields = {
            "Analytics":"deep_has_analytics","Contact Form":"deep_has_contact_form",
            "WhatsApp":"deep_has_whatsapp","Booking":"deep_has_booking",
            "Cart":"deep_has_cart","Blog":"deep_has_blog",
            "Mobile":"deep_is_mobile_friendly","HTTPS":"deep_has_ssl",
        }
        counts = {}
        for lbl, field in bool_fields.items():
            cnt = 0
            for val in dcdf.deep_crawl_data.dropna():
                try:
                    d = json.loads(val)
                    if d.get(field): cnt += 1
                except Exception: pass
            counts[lbl] = cnt

        fig_dc = px.bar(x=list(counts.keys()), y=list(counts.values()),
                        title="Deep Crawl — Signal Presence Across All Crawled Sites",
                        labels={"x":"Signal","y":"Number of Sites"},
                        color=list(counts.values()), color_continuous_scale="Greens")
        st.plotly_chart(fig_dc, width="stretch")
