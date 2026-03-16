import time, random, re, requests, logging
from bs4 import BeautifulSoup
from concurrent.futures import ThreadPoolExecutor
from src.core.rules import INDUSTRY_SIGNALS

class DeepCrawler:
    def __init__(self, headless=True):
        self.headless = headless
        self.session = requests.Session()
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36"
        }
        self.industry_regexes = {}
        for ind, keywords in INDUSTRY_SIGNALS.items():
            pattern = r'\b(?:' + '|'.join(map(re.escape, keywords)) + r')\b'
            self.industry_regexes[ind] = re.compile(pattern, re.IGNORECASE)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()

    def close(self):
        """Cleanup resources."""
        self.session.close()

    def crawl(self, url):
        """Fast crawl using requests/BS4. Falls back to Selenium only if headless=False."""
        if not self.headless:
            return self._crawl_selenium(url)
        return self._crawl_requests(url)

    def _get_base_results(self, url):
        return {
            "deep_has_analytics": False, "deep_has_contact_form": False,
            "deep_has_whatsapp": False, "deep_has_booking": False,
            "deep_has_cart": False, "deep_has_blog": False,
            "deep_is_mobile_friendly": False, "deep_has_ssl": url.startswith("https"),
            "deep_social_links": [], "deep_industry_signals": {}, "deep_crawl_score": 0, "deep_crawl_notes": "",
            "page_title": "", "meta_description": "", "found_email": None
        }

    def _extract_signals(self, html_text, results):
        """Helper to extract signals from HTML text using BeautifulSoup."""
        soup = BeautifulSoup(html_text, "html.parser")
        text = html_text.lower()
        
        # Metadata
        results["page_title"] = soup.title.string.strip() if soup.title and soup.title.string else ""
        meta_desc = soup.find("meta", {"name": "description"})
        if meta_desc:
            results["meta_description"] = meta_desc.get("content", "").strip()

        # Technical Signals
        if any(k in text for k in ["gtag", "ua-", "fbq", "pixel"]): results["deep_has_analytics"] = True
        if soup.find("form"): results["deep_has_contact_form"] = True
        if any(k in text for k in ["wa.me", "whatsapp"]): results["deep_has_whatsapp"] = True
        if any(k in text for k in ["calendly", "booking", "appointment", "booksy"]): results["deep_has_booking"] = True
        if any(k in text for k in ["cart", "checkout", "shopify", "woocommerce", "basket"]): results["deep_has_cart"] = True
        if any(k in text for k in ["/blog", "article", "news", "journal"]): results["deep_has_blog"] = True
        if soup.find("meta", {"name": "viewport"}): results["deep_is_mobile_friendly"] = True

        # Improved Email extraction
        emails = re.findall(r'[\w.\-+]+@[\w.\-]+\.[a-zA-Z]{2,6}', text)
        clean = [e for e in emails if not any(x in e for x in ["example","sentry","wix","google","w3.org","email.com","yourdomain"])]
        if clean: results["found_email"] = clean[0]

        # Social Links
        soc_doms = ["facebook.com", "instagram.com", "twitter.com", "linkedin.com", "youtube.com"]
        for a in soup.find_all("a", href=True):
            h = a["href"]
            if any(d in h for d in soc_doms):
                results["deep_social_links"].append(h)
        results["deep_social_links"] = list(set(results["deep_social_links"]))

        # Delegate industry signal processing
        self._extract_industry_signals(text, results)

        return self._calculate_score(results)

    def _extract_industry_signals(self, text, results):
        """Processes industry-specific keyword signals using precompiled regexes."""
        for ind, regex in self.industry_regexes.items():
            matches = regex.findall(text)
            if matches:
                results["deep_industry_signals"][ind] = list(set(m.lower() for m in matches))

    def _crawl_requests(self, url):
        results = self._get_base_results(url)
        try:
            resp = self.session.get(url, headers=self.headers, timeout=10, verify=True)
            results["deep_has_ssl"] = resp.url.startswith("https")
            if resp.status_code != 200:
                results["deep_crawl_notes"] = f"Site returned error {resp.status_code}"
                return self._calculate_score(results)
            return self._extract_signals(resp.text, results)
            
        except requests.exceptions.SSLError:
            logging.error(f"SECURITY ALERT: Blocked insecure connection to {url} due to invalid SSL certificate.")
            results["deep_has_ssl"] = False
            results["deep_crawl_notes"] = "Invalid SSL Certificate (Blocked for Security)"
            return self._calculate_score(results)
        except requests.exceptions.Timeout:
            results["deep_crawl_notes"] = "Crawl timed out (10s)"
            return self._calculate_score(results)
        except requests.exceptions.RequestException as e:
            results["deep_crawl_notes"] = f"Request error: {str(e)[:50]}"
            return self._calculate_score(results)
        except Exception as e:
            results["deep_crawl_notes"] = f"Parse error: {str(e)[:50]}"
            return self._calculate_score(results)

    def _calculate_score(self, results):
        fields = ["deep_has_analytics", "deep_has_contact_form", "deep_has_whatsapp", "deep_has_booking", "deep_has_cart", "deep_has_blog", "deep_is_mobile_friendly", "deep_has_ssl"]
        results["deep_crawl_score"] = sum(1 for f in fields if results[f])
        return results

    def _crawl_selenium(self, url):
        """Visible crawl using Selenium (for manual inspection)."""
        from selenium import webdriver
        from selenium.webdriver.chrome.service import Service
        from selenium.webdriver.chrome.options import Options
        from selenium.webdriver.common.by import By
        from webdriver_manager.chrome import ChromeDriverManager
        
        from selenium.webdriver.support.ui import WebDriverWait
        from selenium.webdriver.support import expected_conditions as EC
        
        options = Options()
        if self.headless: options.add_argument("--headless=new")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        
        driver = None
        results = self._get_base_results(url)
        try:
            driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
            driver.set_page_load_timeout(15)
            driver.get(url)
            try:
                WebDriverWait(driver, 5).until(EC.presence_of_element_located((By.TAG_NAME, "body")))
                time.sleep(1) # Small buffer for JS frameworks
            except:
                pass
                
            # Just do a basic re-run using the requests logic but on the rendered source
            page_text = driver.page_source
            final_url = driver.current_url
            return self._crawl_requests_from_text(page_text, final_url)
        except Exception as e:
            results["deep_crawl_notes"] = f"Selenium error: {str(e)[:50]}"
            return self._calculate_score(results)
        finally:
            if driver: driver.quit()

    def _crawl_requests_from_text(self, html_text, url):
        """Helper to use the same BS4 logic on Selenium-rendered HTML."""
        results = self._get_base_results(url)
        results["deep_crawl_notes"] = "Scraped via Selenium"
        return self._extract_signals(html_text, results)

    def batch_crawl(self, urls):
        """Parallel crawl for blazing speed (10 concurrent threads)."""
        if not self.headless:
            # Sequential for visible mode
            results = []
            for url in urls: results.append(self.crawl(url))
            return results
        
        with ThreadPoolExecutor(max_workers=10) as executor:
            return list(executor.map(self.crawl, urls))

if __name__ == "__main__":
    crawler = DeepCrawler()
    print(crawler.crawl("https://www.google.com"))
