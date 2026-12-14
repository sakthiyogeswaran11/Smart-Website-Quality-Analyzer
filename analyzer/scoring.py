from statistics import mean, median


# ---------------------------------------------------
# HELPERS
# ---------------------------------------------------

def bounded(value, low=0, high=100):
    return max(low, min(high, value))


def safe_ratio(a, b):
    return a / b if b else 0


def percentile_map(values, higher_is_better=True):
    if not values:
        return {}

    sorted_vals = sorted(values)
    n = len(sorted_vals)

    scores = {}
    for i, v in enumerate(sorted_vals):
        p = (i / max(n - 1, 1)) * 100
        scores[v] = p if higher_is_better else 100 - p

    return scores


# ---------------------------------------------------
# METRIC NORMALIZER (HARD CONTRACT)
# ---------------------------------------------------

def normalize_metric(m):
    """
    Every key used ANYWHERE must exist here
    """

    return {
        # PERFORMANCE
        "load_time": float(m.get("load_time", 0)),
        "page_size": float(m.get("page_size", 0)),
        "requests": int(m.get("requests", 0)),

        # CONTENT
        "text_ratio": float(m.get("text_ratio", 0)),
        "word_count": int(m.get("word_count", 0)),

        # SEO
        "has_title": bool(m.get("has_title")),
        "has_meta_desc": bool(m.get("has_meta_desc")),
        "h1_count": int(m.get("h1_count", 0)),

        # ACCESSIBILITY
        "images": int(m.get("images", 0)),
        "alt_missing": int(m.get("alt_missing", 0)),
        "links": int(m.get("links", 0)),

        # SECURITY
        "https": bool(m.get("https")),
        "mixed_content": bool(m.get("mixed_content")),
        "external_http_assets": int(m.get("external_http_assets", 0)),
        "insecure_forms": int(m.get("insecure_forms", 0)),
        "inline_js": int(m.get("inline_js_blocks", m.get("inline_js", 0))),

        # HEADERS
        "hsts": bool(m.get("hsts")),
        "x_frame": bool(m.get("x_frame")),
        "x_content_type": bool(m.get("x_content_type")),
        "csp": bool(m.get("csp")),
    }


# ---------------------------------------------------
# MAIN SCORING ENGINE (100% DATA DRIVEN)
# ---------------------------------------------------

def score_modules(raw_metrics):

    if not raw_metrics:
        return {k: 0 for k in [
            "performance", "seo", "security",
            "accessibility", "content", "overall"
        ]}

    metrics = [normalize_metric(m) for m in raw_metrics]

    # ---------------------------------------------------
    # PERFORMANCE
    # ---------------------------------------------------

    load_p = percentile_map([m["load_time"] for m in metrics], False)
    size_p = percentile_map([m["page_size"] for m in metrics], False)
    req_p = percentile_map([m["requests"] for m in metrics], False)

    performance = mean(
        mean([
            load_p[m["load_time"]],
            size_p[m["page_size"]],
            req_p[m["requests"]],
        ])
        for m in metrics
    )

    # ---------------------------------------------------
    # SEO
    # ---------------------------------------------------

    seo = mean(
        mean([
            100 * int(m["has_title"]),
            100 * int(m["has_meta_desc"]),
            bounded(100 - abs(m["h1_count"] - 1) * 25),
            bounded(100 * (1 - safe_ratio(m["alt_missing"], m["images"]))),
        ])
        for m in metrics
    )

    # ---------------------------------------------------
    # CONTENT
    # ---------------------------------------------------

    median_words = median(m["word_count"] for m in metrics) or 1
    text_ratio_p = percentile_map([m["text_ratio"] for m in metrics], True)

    content = mean(
        mean([
            text_ratio_p[m["text_ratio"]],
            bounded(100 * min(1, m["word_count"] / median_words)),
        ])
        for m in metrics
    )

    # ---------------------------------------------------
    # ACCESSIBILITY
    # ---------------------------------------------------

    accessibility = mean(
        bounded(100 * (1 - safe_ratio(m["alt_missing"], m["images"])))
        for m in metrics
    )

    # ---------------------------------------------------
    # SECURITY (FULLY DYNAMIC & CONTEXT AWARE)
    # ---------------------------------------------------

    # HTTPS (page frequency)
    https_count = sum(1 for m in metrics if m["https"])
    https_score = safe_ratio(https_count, len(metrics)) * 100

    # MIXED CONTENT (page-aware)
    mixed_count = sum(1 for m in metrics if m["mixed_content"])
    mixed_ratio = safe_ratio(mixed_count, len(metrics))
    mixed_score = (1 - mixed_ratio) * 100

    # External insecure assets
    ext_http_vals = [m["external_http_assets"] for m in metrics]
    ext_http_p = percentile_map(ext_http_vals, False)

    # Inline JS density
    inline_js_density = [
        safe_ratio(m["inline_js"], m["requests"])
        for m in metrics
    ]
    js_density_p = percentile_map(inline_js_density, False)

    # Security headers
    header_coverage = [
        mean([m["hsts"], m["x_frame"], m["x_content_type"], m["csp"]])
        for m in metrics
    ]
    header_p = percentile_map(header_coverage, True)

    # Insecure forms
    form_vals = [m["insecure_forms"] for m in metrics]
    form_p = percentile_map(form_vals, False)

    # ---- BASE SECURITY (PAGE DRIVEN) ----
    base_security = mean(
        mean([
            https_score,
            mixed_score,
            ext_http_p[m["external_http_assets"]],
            js_density_p[safe_ratio(m["inline_js"], m["requests"])],
            header_p[mean([m["hsts"], m["x_frame"], m["x_content_type"], m["csp"]])],
            form_p[m["insecure_forms"]],
        ])
        for m in metrics
    )

    # ---- CONTEXT AWARE ADAPTATION ----
    context_modules = [
        performance,
        seo,
        content,
        accessibility,
    ]

    context_p = percentile_map(context_modules, True)
    context_score = mean(context_p[v] for v in context_modules)

    variance = abs(base_security - context_score)

    adaptive_factor = safe_ratio(
        min(base_security, context_score),
        max(base_security, context_score) or 1
    )

    security = mean([
        base_security,
        context_score * adaptive_factor,
        base_security * (1 - safe_ratio(variance, 100)),
    ])

    # ---------------------------------------------------
    # OVERALL
    # ---------------------------------------------------

    overall = mean([
        performance,
        seo,
        security,
        accessibility,
        content
    ])

    # ---------------------------------------------------
    # FINAL OUTPUT
    # ---------------------------------------------------

    return {
        "performance": round(performance, 2),
        "seo": round(seo, 2),
        "security": round(security, 2),
        "accessibility": round(accessibility, 2),
        "content": round(content, 2),
        "overall": round(overall, 2),
    }
