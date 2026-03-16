import json
import urllib.parse
from config.app_config import GEMINI_API_KEY, GEMINI_MODEL_BULK

SENDER_NAME  = "Your Agency"
SENDER_BRAND = "Digital Growth Team"

EMAIL_TONES = {
    "🤝 Professional":    "professional and formal",
    "💡 Consultative":    "consultative and insight-led",
    "🚀 Direct & Bold":   "direct, bold, and urgency-driven",
    "🤗 Friendly & Warm": "friendly, warm, and conversational",
}

EMAIL_TEMPLATES = {
    "🔎 Cold Outreach":    "cold outreach introducing our services",
    "📈 Growth Pitch":     "growth-focused pitch highlighting their digital gaps",
    "🛠 Problem → Solution": "problem-solution framing around their pain point",
    "🎁 Free Audit Offer": "offer of a free digital audit with no commitment",
    "🔄 Follow-Up":        "polite follow-up after a prior no-response",
}

def generate_email_with_gemini(lead: dict, tone: str, template_type: str, custom_note: str, sender_name=SENDER_NAME, sender_brand=SENDER_BRAND) -> dict:
    """Call Gemini to draft a personalized cold email."""
    try:
        import google.generativeai as genai
        genai.configure(api_key=GEMINI_API_KEY)

        business   = lead.get("business_name", "your business")
        vertical   = lead.get("industry_vertical", "business")
        pain       = lead.get("primary_pain_point", "digital presence")
        dri        = lead.get("dri_score", "?")
        dri_label  = lead.get("dri_label", "")
        aspects    = lead.get("targeted_aspect", "quality")
        email_to   = lead.get("found_email") or lead.get("email", "")

        prompt = f"""
You are an expert B2B sales copywriter. Write a cold outreach email for a digital agency.

CONTEXT:
- Business: {business} ({vertical} industry)
- Primary Digital Gap: {pain}
- Digital Readiness Index: {dri}/100 ({dri_label})
- Worst Customer Review Aspect: {aspects}
- Our Services: Web Development, AI Automation, Digital Marketing, ERP/Billing Systems
- Sender: {sender_name} / {sender_brand}
- Template Style: {template_type}
- Tone: {tone}
{f"- Extra context from sender: {custom_note}" if custom_note else ""}

RULES:
- Subject line: punchy, specific, under 10 words, no spam trigger words
- Body: max 150 words, no fluff, one clear CTA
- Reference their specific pain point naturally
- Do NOT use generic phrases like "I hope this email finds you well"
- End with a soft CTA (5-min call, reply, or free audit)

Respond ONLY in valid JSON, no markdown:
{{
  "subject": "<email subject>",
  "body": "<full email body with line breaks as \\n>",
  "cta": "<the specific call-to-action used>"
}}
"""
        model    = genai.GenerativeModel(GEMINI_MODEL_BULK)
        response = model.generate_content(prompt)
        text     = response.text or ""
        start    = text.index("{"); end = text.rindex("}") + 1
        data     = json.loads(text[start:end])
        return {"subject": data.get("subject",""), "body": data.get("body",""), "cta": data.get("cta","")}
    except Exception as e:
        pain = lead.get("primary_pain_point","digital gap")
        return {
            "error": str(e),
            "subject": f"Quick question about {lead.get('business_name','your business')}",
            "body": (
                f"Hi there,\n\n"
                f"I came across {lead.get('business_name','')} and noticed something that could be costing you customers.\n\n"
                f"We specialise in fixing digital gaps like {pain} for {lead.get('industry_vertical','local')} businesses — "
                f"typically within 2–3 weeks.\n\n"
                f"Would you be open to a free 5-minute diagnostic call this week?\n\n"
                f"Best,\n{sender_name}\n{sender_brand}"
            ),
            "cta": "Free 5-minute diagnostic call",
        }

def build_gmail_link(to: str, subject: str, body: str) -> str:
    params = urllib.parse.urlencode({"to": to, "su": subject, "body": body})
    return f"https://mail.google.com/mail/?view=cm&fs=1&{params}"

def build_outlook_link(to: str, subject: str, body: str) -> str:
    params = urllib.parse.urlencode({"to": to, "subject": subject, "body": body})
    return f"https://outlook.live.com/mail/0/deeplink/compose?{params}"

def build_mailto_link(to: str, subject: str, body: str) -> str:
    params = urllib.parse.urlencode({"subject": subject, "body": body})
    return f"mailto:{to}?{params}"
