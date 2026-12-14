from django.shortcuts import render
from django.views.decorators.http import require_http_methods
from django.conf import settings

import validators
from statistics import mean, median
from collections import defaultdict

from .crawler import crawl_site
from .metrics import extract_metrics
from .scoring import score_modules
from .recommendations import generate_recommendations
from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.contrib import messages
from .models import UserProfile
from django.contrib.auth.decorators import login_required

# ==================================================
# GLOBAL ANALYSIS POLICY (NO HARDCODE)
# ==================================================

SCORING_POLICY = {
    "status_bands": [
        {"label": "Excellent", "min_percentile": 90},
        {"label": "Good", "min_percentile": 75},
        {"label": "Average", "min_percentile": 50},
        {"label": "Poor", "min_percentile": 0},
    ],

    "aggregation": {
        "precision": {
            "load_time": 3,
            "page_size": 2,
            "requests": 1,
            "text_ratio": 3,
            "word_count": 1,
        }
    }
}


# ==================================================
# METRIC NORMALIZATION (SINGLE SOURCE OF TRUTH)
# ==================================================

def normalize_metric(raw: dict) -> dict:
    """
    Converts raw extracted metrics into a safe,
    analytics-ready format. No assumptions.
    """

    safe = defaultdict(int)

    for key, value in raw.items():
        try:
            safe[key] = value
        except Exception:
            continue

    return {
        "url": raw.get("url", ""),
        # ---------------- PERFORMANCE ----------------
        "load_time": float(safe.get("load_time", 0.0)),
        "page_size": round(float(safe.get("page_size", 0.0)) / 1024, 4),  # KB
        "requests": int(safe.get("requests", 0)),

        # ---------------- CONTENT ----------------
        "text_ratio": float(safe.get("text_ratio", 0.0)),
        "word_count": int(safe.get("word_count", 0)),

        # ---------------- SEO ----------------
        "has_title": bool(safe.get("has_title", False)),
        "has_meta_desc": bool(safe.get("has_meta_desc", False)),
        "h1_count": int(safe.get("h1_count", 0)),

        # ---------------- ACCESSIBILITY ----------------
        "images": int(safe.get("images", 0)),
        "alt_missing": int(safe.get("alt_missing", 0)),
        "links": int(safe.get("links", 0)),

        # ---------------- SECURITY ----------------
        "https": bool(safe.get("https", False)),
        "mixed_content": bool(safe.get("mixed_content", False)),
        "external_http_assets": int(safe.get("external_http_assets", 0)),
        "insecure_forms": int(safe.get("insecure_forms", 0)),
        "inline_js": int(safe.get("inline_js", 0)),

        # ---------------- HEADERS ----------------
        "hsts": bool(safe.get("hsts", False)),
        "x_frame": bool(safe.get("x_frame", False)),
        "x_content_type": bool(safe.get("x_content_type", False)),
        "csp": bool(safe.get("csp", False)),
    }


# ==================================================
# STATUS CLASSIFICATION (DATA-DRIVEN)
# ==================================================

def classify_status(overall_score: float) -> str:
    """
    Converts score into qualitative status using
    percentile-based bands.
    """

    for band in SCORING_POLICY["status_bands"]:
        if overall_score >= band["min_percentile"]:
            return band["label"]

    return "Unknown"


# ==================================================
# AGGREGATION ENGINE (SAFE & DYNAMIC)
# ==================================================

def aggregate_metrics(metrics: list) -> dict:
    """
    Computes aggregated insights without assumptions.
    """

    if not metrics:
        return {}

    agg = {}

    numeric_fields = [
        "load_time",
        "page_size",
        "requests",
        "text_ratio",
        "word_count",
        "alt_missing"
    ]

    boolean_fields = [
        "https",
        "mixed_content"
    ]

    for field in numeric_fields:
        values = [m[field] for m in metrics if field in m]
        if not values:
            continue

        precision = SCORING_POLICY["aggregation"]["precision"].get(field, 2)

        agg[f"avg_{field}"] = round(mean(values), precision)
        agg[f"median_{field}"] = round(median(values), precision)

    for field in boolean_fields:
        values = [1 if m[field] else 0 for m in metrics]
        agg[f"{field}_coverage"] = round(mean(values) * 100, 2)

    return agg


# ==================================================
# MAIN VIEW
# ==================================================
def home(request):
    """
    Home page – Project overview
    """
    return render(request, 'home.html')

    
@require_http_methods(["GET", "POST"])
@login_required(login_url="login")
def analyze(request):

    # ---------------- GET ----------------
    if request.method == "GET":
        return render(request, "input.html")

    # ---------------- URL VALIDATION ----------------
    url = request.POST.get("url", "").strip()

    if not validators.url(url):
        return render(request, "input.html", {
            "error": "Invalid URL format"
        })

    # ---------------- CRAWLING ----------------
    try:
        pages = crawl_site(url)
    except Exception:
        pages = []

    if not pages:
        return render(request, "input.html", {
            "error": "Website could not be crawled"
        })

    # ---------------- METRIC EXTRACTION ----------------
    normalized_metrics = []

    for page in pages:
        try:
            raw = extract_metrics(page)

            raw["url"] = page.get("final_url") or page.get("url")

            normalized_metrics.append(normalize_metric(raw))

        except Exception:
            continue

    if not normalized_metrics:
        return render(request, "input.html", {
            "error": "Metrics extraction failed"
        })

    # ---------------- SCORING ----------------
    scores = score_modules(normalized_metrics)

    # ---------------- STATUS ----------------
    status = classify_status(scores.get("overall", 0))

    # ---------------- AGGREGATES ----------------
    aggregates = aggregate_metrics(normalized_metrics)

    # ---------------- RECOMMENDATIONS ----------------
    recommendations = generate_recommendations(
        scores=scores,
        metrics=normalized_metrics
    )
    page_metrics = [
        {
            "url": page["final_url"],
            **metric
        }
        for page, metric in zip(pages, normalized_metrics)
    ]


    # ---------------- DASHBOARD ----------------
    return render(request, "dashboard.html", {
        "url": url,
        "pages": pages,
        "metrics": normalized_metrics,
        "page_metrics": page_metrics,
        "aggregates": aggregates,
        "scores": scores,
        "status": status,
        "recommendations": recommendations,
    })

# accounts/views.py


def register_view(request):
    if request.method == "POST":
        username = request.POST["username"]
        email = request.POST["email"]
        password = request.POST["password"]

        if User.objects.filter(username=username).exists():
            messages.error(request, "Username already exists")
            return redirect("register")

        if UserProfile.objects.filter(email=email).exists():
            messages.error(request, "Email already registered")
            return redirect("register")

        user = User.objects.create_user(
            username=username,
            password=password
        )

        UserProfile.objects.create(user=user, email=email)

        messages.success(request, "Account created successfully")
        return redirect("login")

    return render(request, "register.html")


def login_view(request):
    if request.method == "POST":
        username = request.POST["username"]
        password = request.POST["password"]

        user = authenticate(request, username=username, password=password)
        if user:
            login(request, user)
            return redirect("analyze")
        else:
            messages.error(request, "Invalid credentials")

    return render(request, "login.html")


@login_required
def logout_view(request):
    logout(request)
    return redirect("login")


