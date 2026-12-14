from urllib.parse import urljoin, urlparse
from bs4.element import Comment


def extract_metrics(page):
    soup = page["soup"]
    html = page.get("html", "") or ""

    # ---------------- URL CONTEXT ----------------
    page_url = page.get("final_url") or page.get("url", "")
    parsed = urlparse(page_url)
    scheme = parsed.scheme.lower()
    is_https = scheme == "https"
    base_domain = parsed.netloc

    # ---------------- HEADERS (NORMALIZED) ----------------
    raw_headers = page.get("headers", {})
    headers = {k.lower(): v for k, v in raw_headers.items()}

    def header_present(name):
        return name.lower() in headers

    # ---------------- ELEMENT COLLECTION ----------------
    images = soup.find_all("img")
    scripts = soup.find_all("script")
    stylesheets = soup.find_all("link", rel=lambda x: x and "stylesheet" in x.lower())
    links = soup.find_all("a", href=True)
    forms = soup.find_all("form")

    # ---------------- VISIBLE TEXT ONLY ----------------
    def is_visible_text(element):
        if element.parent.name in ["style", "script", "head", "title", "meta"]:
            return False
        if isinstance(element, Comment):
            return False
        return True

    texts = soup.find_all(string=True)
    visible_text = " ".join(t.strip() for t in texts if is_visible_text(t))
    word_count = len(visible_text.split())
    html_length = max(len(html), 1)
    text_ratio = round(len(visible_text) / html_length, 4)

    # ---------------- ACCESSIBILITY ----------------
    alt_missing = sum(1 for img in images if not img.get("alt"))
    images_total = len(images)

    # ---------------- REQUEST ESTIMATION ----------------
    total_requests = images_total + len(scripts) + len(stylesheets)

    # ---------------- ASSET SECURITY ANALYSIS ----------------
    mixed_content = False
    external_http_assets = 0
    external_assets = 0

    def analyze_asset(url):
        nonlocal mixed_content, external_http_assets, external_assets
        parsed_asset = urlparse(url)

        if parsed_asset.scheme == "http" and is_https:
            mixed_content = True
            external_http_assets += 1

        if parsed_asset.netloc and parsed_asset.netloc != base_domain:
            external_assets += 1

    for tag in images + scripts + stylesheets:
        src = tag.get("src") or tag.get("href")
        if not src:
            continue
        resolved = urljoin(page_url, src)
        analyze_asset(resolved)

    # ---------------- FORM SECURITY ----------------
    insecure_forms = 0
    forms_with_action = 0

    for f in forms:
        action = f.get("action", "").strip()
        if not action:
            continue

        forms_with_action += 1
        resolved = urljoin(page_url, action)

        if urlparse(resolved).scheme == "http" and is_https:
            insecure_forms += 1

    # ---------------- INLINE JAVASCRIPT (WEIGHTED) ----------------
    inline_js_blocks = [s for s in scripts if not s.get("src")]
    inline_js_bytes = sum(len(s.get_text() or "") for s in inline_js_blocks)

    # ---------------- SEO ----------------
    title_tag = soup.title.string.strip() if soup.title and soup.title.string else ""
    meta_desc = soup.find("meta", attrs={"name": "description"})
    meta_desc_len = len(meta_desc.get("content", "").strip()) if meta_desc else 0

    h1_tags = soup.find_all("h1")

    # ---------------- RETURN RAW, REAL METRICS ----------------
    return {
        # -------- PERFORMANCE --------
        "load_time": float(page.get("load_time", 0)),
        "page_size": float(page.get("page_size", 0)),
        "requests": total_requests,

        # -------- SEO --------
        "has_title": bool(title_tag),
        "title_length": len(title_tag),
        "has_meta_desc": bool(meta_desc),
        "meta_desc_length": meta_desc_len,
        "h1_count": len(h1_tags),

        # -------- ACCESSIBILITY --------
        "images": images_total,
        "alt_missing": alt_missing,
        "links": len(links),

        # -------- CONTENT --------
        "text_ratio": text_ratio,
        "word_count": word_count,

        # -------- SECURITY (REAL) --------
        "https": is_https,
        "mixed_content": mixed_content,
        "external_http_assets": external_http_assets,
        "external_assets": external_assets,
        "insecure_forms": insecure_forms,
        "forms_total": forms_with_action,
        "inline_js_blocks": len(inline_js_blocks),
        "inline_js_bytes": inline_js_bytes,

        # -------- SECURITY HEADERS --------
        "hsts": header_present("strict-transport-security"),
        "x_frame": header_present("x-frame-options"),
        "x_content_type": header_present("x-content-type-options"),
        "csp": header_present("content-security-policy"),
        "referrer_policy": header_present("referrer-policy"),
        "permissions_policy": header_present("permissions-policy"),
    }
