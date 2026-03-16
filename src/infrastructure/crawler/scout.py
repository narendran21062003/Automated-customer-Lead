# ============================================================
# scout.py  —  Enhanced v3.0
# Google Maps Selenium scraper + concurrent mini-crawl.
# Includes: Show Browser option, jitter, slow-type,
# multi-selector fallback, review reading.
# ============================================================
import time, random, re
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
from config.app_config import MAPS_URL, USER_AGENTS, MINI_CRAWL_TIMEOUT, JITTER_LO, JITTER_HI, SCROLL_PAUSE


class MapScout:
    def __init__(self, headless=True):
        self.options = Options()

        # ── HEADLESS / VISIBLE ────────────────────────────────
        # headless=False  →  Chrome window is VISIBLE on screen
        # headless=True   →  Runs silently in background
        if headless:
            self.options.add_argument("--headless=new")
            self.options.add_argument("--window-size=1920,1080")
        # NOTE: when visible (headless=False) you will see Chrome
        # opening and navigating Maps in real time.

        self.options.add_argument("--no-sandbox")
        self.options.add_argument("--disable-dev-shm-usage")
        self.options.add_argument("--disable-blink-features=AutomationControlled")
        self.options.add_experimental_option("excludeSwitches", ["enable-automation"])
        self.options.add_experimental_option("useAutomationExtension", False)
        self.options.add_argument(f"user-agent={random.choice(USER_AGENTS)}")

        service     = Service(ChromeDriverManager().install())
        self.driver = webdriver.Chrome(service=service, options=self.options)
        self.driver.execute_script("Object.defineProperty(navigator,'webdriver',{get:()=>undefined})")
        self.wait   = WebDriverWait(self.driver, 12)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        try:
            self.driver.quit()
        except:
            pass

    # ── Human-like helpers ───────────────────────────────────
    def slow_type(self, element, text):
        for char in text:
            element.send_keys(char)
            time.sleep(random.uniform(0.06, 0.13))

    def jitter(self, lo=None, hi=None):
        lo = lo or JITTER_LO
        hi = hi or JITTER_HI
        time.sleep(random.uniform(lo, hi))

    # ── Multi-selector fallback ──────────────────────────────
    def find(self, selectors, by=By.CSS_SELECTOR, many=False):
        for sel in selectors:
            try:
                els = self.driver.find_elements(by, sel)
                if els:
                    return els if many else els[0]
            except Exception:
                continue
        return [] if many else None

    # ── Main Scout ───────────────────────────────────────────
    def scout(self, query, max_results=20):
        leads = []
        try:
            self.driver.get(MAPS_URL)
            self.jitter()

            # Search box (multiple fallback selectors)
            box = self.find(["#searchboxinput","input[name='q']","input[type='text']"])
            if not box:
                print(f"[Scout] Could not find search box for: {query}"); return []
            box.clear()
            self.slow_type(box, query)
            box.send_keys(Keys.ENTER)
            self.jitter(2.0, 4.0)

            # Wait for feed
            feed = None
            for sel in ["div[role='feed']","div[aria-label*='Results']","div.m6QErb"]:
                try:
                    feed = WebDriverWait(self.driver, 10).until(
                        EC.presence_of_element_located((By.CSS_SELECTOR, sel)))
                    if feed: break
                except Exception:
                    continue
            if not feed:
                print(f"[Scout] No results feed found for: {query}"); return []

            seen = set()
            scroll_attempts = 0
            # Increased scroll limit from 30 to 200 to reach higher lead counts (50-300)
            while len(leads) < max_results and scroll_attempts < 200:
                cards = self.driver.find_elements(By.CLASS_NAME, "hfpxzc")
                for card in cards:
                    uid = card.get_attribute("aria-label") or card.get_attribute("href") or str(id(card))
                    if uid in seen: continue
                    seen.add(uid)
                    data = self._process_card(card)
                    if data:
                        leads.append(data)
                        print(f"  [Scout] {len(leads)}: {data['business_name']}")
                    if len(leads) >= max_results: break

                if len(leads) >= max_results: break
                # Scroll feed
                self.driver.execute_script("arguments[0].scrollTop += 700;", feed)
                time.sleep(random.uniform(SCROLL_PAUSE, SCROLL_PAUSE + 2.0))
                scroll_attempts += 1
                if "reached the end" in self.driver.page_source.lower():
                    break

        except Exception as e:
            print(f"[Scout] Error: {e}")
        finally:
            try: self.driver.quit()
            except Exception: pass
        return leads

    # ── Per-card ─────────────────────────────────────────────
    def _process_card(self, card):
        try:
            card.click()
            self.jitter(1.5, 2.5)

            name = None
            for sel in ["h1.DUwDvf","h1.fontHeadlineLarge","h1"]:
                el = self.find([sel])
                if el:
                    name = el.text.strip(); break
            if not name: return None

            details = {
                "business_name":  name,
                "address":        self._text(["button[data-item-id='address']","[data-tooltip='Copy address']"]),
                "rating":         self._float(["span.ceNzR","span.MW4etd"]),
                "website_url":    self._attr(["a[data-item-id='authority']","a[aria-label*='website' i]"], "href"),
                "phone":          self._text(["button[data-item-id^='phone:tel:']","button[aria-label*='phone' i]"]),
                "email":          None,
                "review_snippets":[],
                "mini_crawl":     {},
            }

            # Read reviews
            details["review_snippets"] = self._get_reviews()

            # Concurrent mini-crawl in background tab
            if details["website_url"]:
                mc = self._mini_crawl(details["website_url"])
                details["mini_crawl"] = mc
                if mc.get("email"):
                    details["email"] = mc["email"]

            return details
        except Exception as e:
            print(f"  [Scout] Card error: {e}")
            return None

    # ── Reviews ──────────────────────────────────────────────
    def _get_reviews(self):
        snippets = []
        try:
            # Expand "More" buttons
            for btn in self.driver.find_elements(By.CLASS_NAME, "w8nwRe")[:5]:
                try: btn.click(); time.sleep(0.3)
                except Exception: pass
            for sel in ["span.wiI79e","div.MyEned span","span.rsqaWe"]:
                els = self.driver.find_elements(By.CSS_SELECTOR, sel)
                for el in els[:5]:
                    txt = el.text.strip()
                    if txt and len(txt) > 10:
                        snippets.append(txt)
                if snippets: break
        except Exception:
            pass
        return snippets[:5]

    # ── Mini-crawl (background tab) ──────────────────────────
    def _mini_crawl(self, url):
        signals = {
            "title":"","meta_desc":"","has_booking":False,"has_cart":False,
            "has_chatbot":False,"social_links":[],"cms_type":"unknown","email":None,
        }
        orig = self.driver.current_window_handle
        try:
            self.driver.execute_script(f"window.open('{url}','_blank');")
            self.driver.switch_to.window(self.driver.window_handles[-1])
            time.sleep(MINI_CRAWL_TIMEOUT)

            signals["title"] = self.driver.title
            src = self.driver.page_source.lower()

            # Booking
            if any(k in src for k in ["calendly","booking","appointment","booksy","fresha"]):
                signals["has_booking"] = True
            # Cart
            if any(k in src for k in ["cart","checkout","shopify","woocommerce"]):
                signals["has_cart"] = True
            # Chatbot
            if any(k in src for k in ["tawk.to","intercom","chatbot","livechat","wa.me","whatsapp"]):
                signals["has_chatbot"] = True
            # CMS
            if "wp-content" in src:            signals["cms_type"] = "WordPress"
            elif "shopify" in src:             signals["cms_type"] = "Shopify"
            elif "wix.com" in src:             signals["cms_type"] = "Wix"
            elif "squarespace" in src:         signals["cms_type"] = "Squarespace"
            elif "webflow" in src:             signals["cms_type"] = "Webflow"
            # Social links
            for domain in ["facebook.com","instagram.com","twitter.com","linkedin.com","youtube.com"]:
                if domain in src: signals["social_links"].append(domain)
            # Email regex
            emails = re.findall(r'[\w.\-+]+@[\w.\-]+\.[a-zA-Z]{2,6}', src)
            clean  = [e for e in emails if not any(x in e for x in
                       ["example","sentry","wix","schema","w3.org","google","placeholder"])]
            if clean: signals["email"] = clean[0]
            # Meta description
            try:
                meta = self.driver.find_element(By.CSS_SELECTOR,"meta[name='description']")
                signals["meta_desc"] = meta.get_attribute("content") or ""
            except Exception: pass

        except Exception as e:
            print(f"  [Mini-crawl] {e}")
        finally:
            try:
                # ONLY close if we are not on the original window
                if self.driver.current_window_handle != orig:
                    self.driver.close()
                self.driver.switch_to.window(orig)
            except Exception: pass
        return signals

    # ── Utility helpers ───────────────────────────────────────
    def _text(self, selectors):
        el = self.find(selectors)
        return el.text.strip() if el else None

    def _attr(self, selectors, attr):
        el = self.find(selectors)
        return el.get_attribute(attr) if el else None

    def _float(self, selectors):
        el = self.find(selectors)
        if not el: return 0.0
        try:
            t = re.sub(r'[^\d.]','', el.text.split()[0])
            return float(t) if t else 0.0
        except Exception: return 0.0

    def _int(self, selectors):
        el = self.find(selectors)
        if not el: return 0
        try: return int(re.sub(r'\D','', el.text))
        except Exception: return 0


if __name__ == "__main__":
    # headless=False → you will SEE the browser window
    scouter = MapScout(headless=False)
    results = scouter.scout("Restaurants in Tirunelveli", max_results=3)
    for r in results:
        print(r["business_name"], r["rating"], r["website_url"])
