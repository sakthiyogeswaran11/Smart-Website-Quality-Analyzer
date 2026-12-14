import json
import logging
import os
import statistics

import requests


# ----------------------------------------------------
# Metric Normalization (same contract as scoring)
# ----------------------------------------------------

def normalize_metric(m):
    return {
        "load_time": float(m.get("load_time", 10)),
        "page_size": float(m.get("page_size", 5000)),
        "requests": int(m.get("requests", 50)),
        "text_ratio": float(m.get("text_ratio", 0.1)),

        "has_title": bool(m.get("has_title", False)),
        "has_meta_desc": bool(m.get("has_meta_desc", False)),
        "h1_count": int(m.get("h1_count", 0)),

        "images": int(m.get("images", 0)),
        "alt_missing": int(m.get("alt_missing", 0)),

        "word_count": int(m.get("word_count", 0)),

        "https": bool(m.get("https", False)),
        "mixed_content": bool(m.get("mixed_content", False)),
    }


# ----------------------------------------------------
# Recommendation Engine
# ----------------------------------------------------

from statistics import mean, median


logger = logging.getLogger(__name__)


def _groq_recommendations(*, scores: dict, metrics: list, existing: list) -> list:
    """Return concise, evidence-based additions when Groq is configured."""
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not api_key:
        return []

    # Only share aggregate numeric measurements; never send page HTML or URLs.
    count = len(metrics)
    summary = {
        "pages_analyzed": count,
        "scores_out_of_100": scores,
        "measurements": {
            "average_load_time_seconds": round(mean(m["load_time"] for m in metrics), 3),
            "average_page_size_kb": round(mean(m["page_size"] for m in metrics), 2),
            "average_requests": round(mean(m["requests"] for m in metrics), 1),
            "average_word_count": round(mean(m["word_count"] for m in metrics), 1),
            "images": sum(m["images"] for m in metrics),
            "images_without_alt": sum(m["alt_missing"] for m in metrics),
            "pages_without_title": sum(not m["has_title"] for m in metrics),
            "pages_without_meta_description": sum(not m["has_meta_desc"] for m in metrics),
            "pages_using_https": sum(bool(m["https"]) for m in metrics),
            "pages_with_mixed_content": sum(bool(m["mixed_content"]) for m in metrics),
        },
        "existing_recommendations": existing,
    }

    payload = {
        "model": os.getenv("GROQ_MODEL", "openai/gpt-oss-20b"),
        "temperature": 0.2,
        "max_completion_tokens": 400,
        "response_format": {
            "type": "json_schema",
            "json_schema": {
                "name": "website_recommendations",
                "strict": True,
                "schema": {
                    "type": "object",
                    "properties": {
                        "recommendations": {
                            "type": "array",
                            "items": {"type": "string"},
                        }
                    },
                    "required": ["recommendations"],
                    "additionalProperties": False,
                },
            },
        },
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are a website quality analyst. Use only the supplied measurements. "
                    "Do not claim that a check was performed unless it appears in the data. "
                    "Scores are heuristic signals, not compliance certifications. "
                    "Return a JSON object with a 'recommendations' array containing at most "
                    "3 distinct, concise, actionable recommendations. Avoid repeating the "
                    "existing recommendations. Do not invent site-specific facts."
                ),
            },
            {"role": "user", "content": json.dumps(summary)},
        ],
    }

    try:
        response = requests.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=(3.05, 12),
        )
        response.raise_for_status()
        content = response.json()["choices"][0]["message"]["content"]
        result = json.loads(content)
        recommendations = result.get("recommendations", [])
        if not isinstance(recommendations, list):
            return []

        cleaned = []
        seen = {item.casefold() for item in existing}
        for item in recommendations:
            if not isinstance(item, str):
                continue
            item = " ".join(item.split())
            if not item or len(item) > 240 or item.casefold() in seen:
                continue
            seen.add(item.casefold())
            cleaned.append(f"AI insight: {item}")
            if len(cleaned) == 3:
                break
        return cleaned
    except (requests.RequestException, KeyError, IndexError, TypeError, ValueError) as exc:
        logger.warning("Groq recommendations unavailable; using local rules (%s)", type(exc).__name__)
        return []


def generate_recommendations(*, scores: dict, metrics: list):
    """
    Advanced, data-driven recommendation engine.
    No hardcoded thresholds.
    """

    if not metrics:
        return ["Insufficient data to generate recommendations."]

    total_pages = len(metrics)
    recommendations = []

    # ----------------------------------------------------
    # Aggregate once (efficient & deterministic)
    # ----------------------------------------------------
    load_times = [m["load_time"] for m in metrics]
    page_sizes = [m["page_size"] for m in metrics]
    requests = [m["requests"] for m in metrics]
    text_ratios = [m["text_ratio"] for m in metrics]
    word_counts = [m["word_count"] for m in metrics]

    avg_load_time = mean(load_times)
    med_load_time = median(load_times)

    avg_page_size = mean(page_sizes)
    med_page_size = median(page_sizes)

    avg_requests = mean(requests)
    med_requests = median(requests)

    avg_text_ratio = mean(text_ratios)
    med_text_ratio = median(text_ratios)

    avg_word_count = mean(word_counts)
    med_word_count = median(word_counts)

    total_images = sum(m["images"] for m in metrics)
    total_alt_missing = sum(m["alt_missing"] for m in metrics)

    pages_without_title = sum(not m["has_title"] for m in metrics)
    pages_without_meta = sum(not m["has_meta_desc"] for m in metrics)

    https_pages = sum(m["https"] for m in metrics)
    mixed_pages = sum(m["mixed_content"] for m in metrics)

    # ----------------------------------------------------
    # PERFORMANCE
    # ----------------------------------------------------
    if scores["performance"] < scores["overall"]:
        issues = []

        if avg_load_time > med_load_time:
            issues.append("slower-than-typical load times")

        if avg_page_size > med_page_size:
            issues.append("larger-than-average page sizes")

        if avg_requests > med_requests:
            issues.append("higher-than-average network requests")

        if issues:
            recommendations.append(
                "Performance optimization recommended due to "
                + ", ".join(issues)
                + ". Consider compression, caching, and code optimization."
            )

    # ----------------------------------------------------
    # SEO
    # ----------------------------------------------------
    if scores["seo"] < scores["overall"]:
        issues = []

        if pages_without_title:
            issues.append(f"{pages_without_title}/{total_pages} pages missing title tags")

        if pages_without_meta:
            issues.append(
                f"{pages_without_meta}/{total_pages} pages missing meta descriptions"
            )

        if total_alt_missing:
            issues.append("images missing ALT attributes")

        if issues:
            recommendations.append(
                "SEO improvements needed: "
                + "; ".join(issues)
                + ". Improving metadata consistency enhances visibility."
            )

    # ----------------------------------------------------
    # ACCESSIBILITY
    # ----------------------------------------------------
    if total_images and scores["accessibility"] < scores["overall"]:
        alt_coverage = 1 - (total_alt_missing / total_images)

        recommendations.append(
            f"Accessibility enhancement recommended. Image ALT coverage is "
            f"{round(alt_coverage * 100, 1)}%. Improving semantic markup will help."
        )

    # ----------------------------------------------------
    # SECURITY
    # ----------------------------------------------------
    security_issues = []

    if https_pages < total_pages:
        security_issues.append(
            f"{total_pages - https_pages}/{total_pages} pages not served over HTTPS"
        )

    if mixed_pages:
        security_issues.append(
            f"{mixed_pages}/{total_pages} pages contain mixed content"
        )

    if security_issues:
        recommendations.append(
            "Security improvements required: "
            + "; ".join(security_issues)
            + ". Enforcing HTTPS improves trust and safety."
        )

    # ----------------------------------------------------
    # CONTENT
    # ----------------------------------------------------
    if scores["content"] < scores["overall"]:
        issues = []

        if avg_word_count < med_word_count:
            issues.append("lower-than-typical word count")

        if avg_text_ratio < med_text_ratio:
            issues.append("low text-to-HTML ratio")

        if issues:
            recommendations.append(
                "Content quality can be improved due to "
                + ", ".join(issues)
                + ". Adding structured, meaningful content increases engagement."
            )

    # ----------------------------------------------------
    # FALLBACK
    # ----------------------------------------------------
    if not recommendations:
        recommendations.append(
            "Overall website quality is strong and well-balanced. "
            "Continue monitoring and maintaining best practices."
        )

    recommendations.extend(
        _groq_recommendations(scores=scores, metrics=metrics, existing=recommendations)
    )
    return recommendations
