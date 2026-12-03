"""Rule-based matching between lost item reports and found item reports.

A found item is only visible to a lost-item owner if:
  1. Its category matches the lost item's category, AND
  2. At least one meaningful keyword from the lost item's name or
     description matches the found item's name or description.

Among valid keyword matches, similarity is scored from:
  - shared keywords in name/description (+2 per keyword)
  - location overlap                    (+3)
  - date proximity <= 7 days            (+2)
Higher score = more likely match, returned sorted descending by score.
"""
from datetime import date, datetime
import re

STOPWORDS = {
    "the", "and", "with", "that", "this", "from", "have", "were", "into",
    "near", "lost", "found", "item", "left", "color", "brand", "marks",
}
_TOKEN_RE = re.compile(r"[a-z0-9]+")


def _as_date(value):
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        return datetime.strptime(value, "%Y-%m-%d").date()
    return None


def _keywords(name, description):
    text = f"{name or ''} {description or ''}".lower()
    return {w for w in _TOKEN_RE.findall(text) if len(w) >= 3 and w not in STOPWORDS}


def _matched_keywords(lost_item, found_item):
    kw_lost = _keywords(lost_item.get("item_name"), lost_item.get("description"))
    kw_found_tokens = _keywords(found_item.get("item_name"), found_item.get("description"))
    kw_found_text = f"{found_item.get('item_name', '')} {found_item.get('description', '')}".lower()

    matched = []
    for w in sorted(kw_lost):
        if w in kw_found_tokens or (len(w) >= 4 and w in kw_found_text):
            matched.append(w)
    return matched


def score_pair(lost_item, found_item):
    if lost_item["category"] != found_item["category"]:
        return -1

    matched_kw = _matched_keywords(lost_item, found_item)
    if not matched_kw:
        return -1

    score = len(matched_kw) * 2

    loc_l = (lost_item["location"] or "").lower().strip()
    loc_f = (found_item["location"] or "").lower().strip()
    if loc_l and loc_f and (loc_l in loc_f or loc_f in loc_l):
        score += 3

    d1 = _as_date(lost_item["lost_date"])
    d2 = _as_date(found_item["found_date"])
    if d1 and d2 and abs((d1 - d2).days) <= 7:
        score += 2

    return score


def explain_match(lost_item, found_item):
    """Return score, human-readable match reasons, and confidence level."""
    if lost_item["category"] != found_item["category"]:
        return {"score": -1, "reasons": [], "confidence": "None"}

    matched_kw = _matched_keywords(lost_item, found_item)
    if not matched_kw:
        return {"score": -1, "reasons": [], "confidence": "None"}

    score = len(matched_kw) * 2
    kw_preview = ", ".join(matched_kw[:3])
    reasons = [
        f"Keywords: {kw_preview}" + ("…" if len(matched_kw) > 3 else ""),
        f"Category: {lost_item['category']}",
    ]

    loc_l = (lost_item["location"] or "").lower().strip()
    loc_f = (found_item["location"] or "").lower().strip()
    if loc_l and loc_f and (loc_l in loc_f or loc_f in loc_l):
        score += 3
        reasons.append("Location match")

    d1 = _as_date(lost_item["lost_date"])
    d2 = _as_date(found_item["found_date"])
    if d1 and d2 and abs((d1 - d2).days) <= 7:
        score += 2
        reasons.append("Within 7 days")

    if score >= 6:
        confidence = "Strong Match"
    elif score >= 4:
        confidence = "Good Match"
    else:
        confidence = "Keyword Match"

    return {"score": score, "reasons": reasons, "confidence": confidence}


def find_matches(lost_item, found_items):
    """Return found_items that match lost_item's category and keywords, best first."""
    scored = []
    for f in found_items:
        if f["status"] != "Found":
            continue
        s = score_pair(lost_item, f)
        if s > 0:
            scored.append((s, f))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [f for _, f in scored]
