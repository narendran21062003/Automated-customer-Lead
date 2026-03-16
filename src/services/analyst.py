# ============================================================
# analyst.py  —  Enhanced v3.0
# Deterministic scoring + DRI + Aspect Sentiment + Vertical
# ============================================================
import json
from src.core.rules import (
    RULES, KEYWORDS, BOOKING_CATEGORIES, INDUSTRY_VERTICALS,
    VERTICAL_MULTIPLIERS, ASPECT_KEYWORDS, DRI_WEIGHTS, DRI_LABELS,
)


class Analyst:
    def __init__(self):
        self.base_score = 40

    def _parse_json(self, data):
        if not data: return {}
        if isinstance(data, str):
            try: return json.loads(data)
            except: return {}
        return data

    # ── Vertical Detection ────────────────────────────────────
    def detect_vertical(self, lead):
        name     = (lead.get("business_name") or "").lower()
        for vertical, keywords in INDUSTRY_VERTICALS.items():
            if any(kw in name for kw in keywords):
                return vertical
        return "general"

    # ── DRI Computation ───────────────────────────────────────
    def compute_dri(self, lead):
        mini = self._parse_json(lead.get("mini_crawl"))
        deep = self._parse_json(lead.get("deep_crawl_data"))

        score = 0
        breakdown = {}

        # 1. Online Presence (20 pts)
        op = 0
        if lead.get("website_url"):              op += 10
        if (lead.get("website_url") or "").startswith("https"): op += 5
        if deep.get("deep_is_mobile_friendly"):  op += 5
        score += op; breakdown["online_presence"] = op

        # 2. Discoverability (10 pts)
        disc = 0
        if (lead.get("rating") or 0) >= 4.0: disc += 10
        score += disc; breakdown["discoverability"] = disc

        # 3. Marketing Activity (20 pts)
        mkt = 0
        if deep.get("deep_has_analytics"):   mkt += 7
        if deep.get("deep_has_blog"):        mkt += 6
        if deep.get("deep_social_links"):    mkt += 7
        elif mini.get("social_links"):       mkt += 5
        score += mkt; breakdown["marketing_activity"] = mkt

        # 4. Automation (20 pts)
        aut = 0
        if deep.get("deep_has_booking") or mini.get("has_booking"): aut += 8
        if deep.get("deep_has_whatsapp") or mini.get("has_chatbot"): aut += 6
        if deep.get("deep_has_cart") or mini.get("has_cart"):        aut += 6
        score += aut; breakdown["automation"] = aut

        # 5. Contact Infrastructure (15 pts)
        cont = 0
        if lead.get("email") or deep.get("deep_has_contact_form"): cont += 8
        if lead.get("phone"):                                        cont += 7
        score += cont; breakdown["contact_infra"] = cont

        # 6. Content Quality (10 pts)
        cq = 0
        if mini.get("title"):    cq += 4
        if mini.get("meta_desc"): cq += 3
        cms = (mini.get("cms_type") or "unknown").lower()
        if cms not in ["wix", "unknown", "free-builder"]: cq += 3
        score += cq; breakdown["content_quality"] = cq

        dri = min(score, 100)

        label = "Digitally Absent"
        for lo, hi, lbl in DRI_LABELS:
            if lo <= dri <= hi:
                label = lbl; break

        return dri, label, breakdown

    # ── Aspect Sentiment ──────────────────────────────────────
    def compute_aspects(self, lead):
        reviews = " ".join(lead.get("review_snippets", []) or []).lower()
        scores = {}
        for aspect, kws in ASPECT_KEYWORDS.items():
            pos = sum(reviews.count(w) for w in kws["positive"])
            neg = sum(reviews.count(w) for w in kws["negative"])
            raw = pos - neg
            scores[aspect] = max(-3, min(3, raw))

        # If no reviews, derive from pain_points
        if not reviews.strip():
            pp = lead.get("pain_points", "")
            if "wait" in pp.lower() or "efficiency" in pp.lower():
                scores["speed"]   = -2
            if "billing" in pp.lower():
                scores["pricing"] = -2
            if "website" in pp.lower() or "digital" in pp.lower():
                scores["digital"] = -2

        # Most negative aspect
        targeted = min(scores, key=lambda k: scores[k]) if scores else "quality"
        return scores, targeted

    # ── Main Analyze ──────────────────────────────────────────
    def analyze(self, lead):
        vertical   = self.detect_vertical(lead)
        multipliers = VERTICAL_MULTIPLIERS.get(vertical, {})
        score      = self.base_score
        fired      = []
        
        mini = self._parse_json(lead.get("mini_crawl"))
        deep = self._parse_json(lead.get("deep_crawl_data"))

        def fire(rule_key):
            rule   = RULES[rule_key]
            pts    = rule["points"]
            mult   = multipliers.get(rule_key, 1.0)
            return int(pts * mult), rule["label"]

        # ── No Website
        if not lead.get("website_url"):
            pts, lbl = fire("NO_WEBSITE"); score += pts; fired.append(lbl)
        else:
            # Outdated
            cms = (mini.get("cms_type") or "unknown").lower()
            has_title = mini.get("title") or deep.get("page_title")
            
            # An unknown CMS is outdated only if it lacks deep signals (score < 3)
            is_basic_cms = cms in ["wix", "unknown", "free-builder"]
            deep_score = deep.get("deep_crawl_score", 0)
            
            if (is_basic_cms and deep_score < 3) or not has_title:
                pts, lbl = fire("OUTDATED_WEBSITE"); score += pts; fired.append(lbl)
            
            # No Booking (fallback to general check)
            name = (lead.get("business_name") or "").lower()
            if any(c in name for c in BOOKING_CATEGORIES):
                if not mini.get("has_booking") and not mini.get("has_cart") and not deep.get("deep_has_booking") and not deep.get("deep_has_cart"):
                    pts, lbl = fire("NO_BOOKING"); score += pts; fired.append(lbl)

        # ── Rating
        rating = lead.get("rating") or 0
        if 0 < rating < 3.5:
            pts, lbl = fire("POOR_RATING"); score += pts; fired.append(lbl)

        # ── Low Review Count (Removed as requested)

        # ── Review keyword analysis
        reviews = " ".join(lead.get("review_snippets", []) or []).lower()
        if any(kw in reviews for kw in KEYWORDS["BILLING"]):
            pts, lbl = fire("BILLING_ISSUE"); score += pts; fired.append(lbl)
        if any(kw in reviews for kw in KEYWORDS["EFFICIENCY"]):
            pts, lbl = fire("EFFICIENCY_ISSUE"); score += pts; fired.append(lbl)

        # ── Social media (from mini or deep crawl)
        if not mini.get("social_links") and not deep.get("deep_social_links"):
            pts, lbl = fire("NO_SOCIAL"); score += pts; fired.append(lbl)

        # ── No chatbot/whatsapp
        if not mini.get("has_chatbot") and not deep.get("deep_has_whatsapp"):
            pts, lbl = fire("NO_CHATBOT"); score += pts; fired.append(lbl)

        # ── Contact bonus
        if lead.get("email") or lead.get("phone") or deep.get("deep_has_contact_form") or deep.get("found_email"):
            pts, lbl = fire("CONTACT_AVAILABLE"); score += pts; fired.append(lbl)
        else:
            pts, lbl = fire("NO_CONTACT"); score += pts; fired.append(lbl)

        score = min(score, 100)

        heat = "Unqualified"
        if score >= 80:   heat = "High Priority"
        elif score >= 60: heat = "Medium Priority"
        elif score >= 40: heat = "Low Priority"

        # DRI
        dri_score, dri_label, dri_breakdown = self.compute_dri(lead)

        # Aspect sentiment
        aspect_scores, targeted_aspect = self.compute_aspects(lead)

        lead["lead_score"]       = int(score)
        lead["lead_heat"]        = heat
        lead["pain_points"]      = ", ".join(fired)
        lead["primary_pain_point"] = fired[0] if fired else "None"
        lead["industry_vertical"]  = vertical
        lead["dri_score"]          = dri_score
        lead["dri_label"]          = dri_label
        lead["dri_breakdown"]      = json.dumps(dri_breakdown)
        lead["aspect_scores"]      = json.dumps(aspect_scores)
        lead["targeted_aspect"]    = targeted_aspect

        return lead
