# ============================================================
# pain_point_rules.py  —  Enhanced v3.0
# ============================================================

RULES = {
    "NO_WEBSITE":        {"points": 25, "label": "No Website"},
    "OUTDATED_WEBSITE":  {"points": 20, "label": "Outdated / Broken Website"},
    "NO_BOOKING":        {"points": 20, "label": "No Online Booking"},
    "POOR_RATING":       {"points": 18, "label": "Poor Ratings"},
    "LOW_REVIEWS":       {"points": 18, "label": "Low Visibility"},
    "NO_SOCIAL":         {"points": 15, "label": "No Social Media"},
    "NO_CONTACT":        {"points": 15, "label": "No Contact Info"},
    "INACTIVE_CONTENT":  {"points": 12, "label": "Inactive / No Content"},
    "NO_CHATBOT":        {"points": 12, "label": "No Chatbot / Automation"},
    "BILLING_ISSUE":     {"points": 15, "label": "Billing / Pricing Complaints"},
    "EFFICIENCY_ISSUE":  {"points": 12, "label": "Wait Time / Efficiency Issues"},
    "CONTACT_AVAILABLE": {"points": 10, "label": "Contact Info Available"},
}

INDUSTRIES = {
    "restaurant": {
        "keywords": ["restaurant","cafe","food","bakery","biryani","dhaba","mess","tiffin","catering","bar"],
        "multipliers": {"NO_BOOKING": 1.4, "NO_SOCIAL": 1.3},
        "signals": ["menu", "order online", "reservation", "ubereats", "doordash", "swiggy", "zomato", "table booking", "delivery"]
    },
    "healthcare": {
        "keywords": ["doctor","clinic","hospital","dentist","pharmacy","medical","health","ortho","eye","skin"],
        "multipliers": {"NO_BOOKING": 1.5, "NO_CHATBOT": 1.3},
        "signals": ["patient portal", "telehealth", "book appointment", "insurance", "patient form", "telemedicine", "prescription"]
    },
    "retail": {
        "keywords": ["store","shop","boutique","mart","supermarket","grocery","electronics","fashion","kirana","textile"],
        "multipliers": {"NO_BOOKING": 1.3, "NO_WEBSITE": 1.2},
        "signals": ["shipping", "return policy", "wishlist", "track order", "gift card", "promo code"]
    },
    "salon": {
        "keywords": ["salon","spa","beauty","hair","parlour","nail","barber","makeup","threading"],
        "multipliers": {"NO_BOOKING": 1.4, "NO_SOCIAL": 1.4},
        "signals": ["book appointment", "services", "stylist", "gallery", "price list", "haircut", "treatment"]
    },
    "education": {
        "keywords": ["school","college","coaching","tutor","academy","institute","classes","training"],
        "multipliers": {"NO_CHATBOT": 1.3, "NO_CONTACT": 1.3},
        "signals": ["admissions", "student portal", "lms", "moodle", "alumni", "syllabus", "campus", "tuition", "courses"]
    },
    "hospitality": {
        "keywords": ["hotel","resort","homestay","lodge","guest house","pg","hostel"],
        "multipliers": {"NO_BOOKING": 1.5, "NO_WEBSITE": 1.3},
        "signals": ["book a room", "check availability", "amenities", "tour", "itinerary", "check-in", "concierge"]
    },
    "automotive": {
        "keywords": ["garage","service","car","bike","mechanic","workshop","tyres","auto","motor"],
        "multipliers": {"NO_CONTACT": 1.2, "NO_WEBSITE": 1.2},
        "signals": ["inventory", "test drive", "financing", "service center", "parts", "dealership", "trade-in"]
    },
    "professional": {
        "keywords": ["lawyer","ca","accountant","consultant","architect","engineer","chartered","advocate","finance"],
        "multipliers": {"NO_WEBSITE": 1.3, "NO_CONTACT": 1.3},
        "signals": ["case evaluation", "consultation", "practice areas", "portfolio", "testimonials", "advisory"]
    },
    "real_estate": {
        "keywords": ["real estate","realtor","property","broker","realty","builder","developer"],
        "multipliers": {"NO_WEBSITE": 1.4, "NO_SOCIAL": 1.3},
        "signals": ["mls", "idx", "listings", "properties", "open house", "agent", "virtual tour", "mortgage calculator"]
    },
    "fitness": {
        "keywords": ["gym","fitness","yoga","crossfit","pilates","zumba","workout","health club"],
        "multipliers": {"NO_BOOKING": 1.4, "NO_SOCIAL": 1.2},
        "signals": ["class schedule", "membership", "free trial", "personal training", "group classes", "equipment", "timetable"]
    }
}

INDUSTRY_VERTICALS = {k: v["keywords"] for k, v in INDUSTRIES.items()}
VERTICAL_MULTIPLIERS = {k: v["multipliers"] for k, v in INDUSTRIES.items()}
INDUSTRY_SIGNALS = {k: v["signals"] for k, v in INDUSTRIES.items()}

BOOKING_CATEGORIES = [
    "restaurant","clinic","salon","hotel","dentist","spa","doctor","hospital","resort","homestay","coaching","property","agent","broker","gym","fitness","yoga","consultant","lawyer"
]

KEYWORDS = {
    "POOR_SERVICE": ["slow","rude","unprofessional","dirty","bad service","terrible","worst","horrible"],
    "BILLING":      ["overpriced","billing error","invoice","receipt","too expensive","charged extra","overcharge"],
    "EFFICIENCY":   ["long wait","too slow","queue","delay","waited","took forever","hours wait"],
}

ASPECT_KEYWORDS = {
    "speed":    {"positive":["quick","fast","prompt","on time","efficient","speedy","instant"],
                 "negative":["slow","delay","wait","queue","long time","took forever","hours","late","waited"]},
    "quality":  {"positive":["excellent","professional","helpful","amazing","great","good","best","wonderful"],
                 "negative":["rude","bad","awful","terrible","horrible","worst","pathetic","unprofessional"]},
    "pricing":  {"positive":["fair","affordable","value","reasonable","cheap","budget","worth"],
                 "negative":["expensive","overpriced","billing error","charged","extra charge","costly","high price"]},
    "digital":  {"positive":["easy to book","website","online order","whatsapp","app","digital","online payment","upi"],
                 "negative":["no website","couldn't find","no online","no booking","no app","not online","cash only"]},
    "staff":    {"positive":["friendly","kind","polite","warm","courteous","helpful","nice","welcoming"],
                 "negative":["rude","ignored","attitude","arrogant","unfriendly","dismissive","unhelpful"]},
    "facility": {"positive":["clean","spacious","modern","nice","comfortable","hygienic","well maintained"],
                 "negative":["dirty","cramped","outdated","noisy","smelly","old","rundown","unhygienic"]},
}

DRI_WEIGHTS = {
    "online_presence":    20,
    "discoverability":    15,
    "marketing_activity": 20,
    "automation":         20,
    "contact_infra":      15,
    "content_quality":    10,
}

DRI_LABELS = [
    (76, 100, "Digitally Mature"),
    (56,  75, "Digitally Developing"),
    (31,  55, "Digitally Basic"),
    (0,   30, "Digitally Absent"),
]


