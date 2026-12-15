#!/usr/bin/env python3
"""Sync each product page's rating with the LIVE Walmart listing.

Usage:
    python3 scripts/sync-walmart-ratings.py --data walmart-ratings.json --apply

The JSON must hold real, verified numbers per model, e.g.
{
  "kbb-288": {"rating": 4.3, "reviewCount": 217, "itemUrl": "https://www.walmart.com/ip/...",
               "fetchedAt": "2026-12-15T12:40:00Z"},
  ...
}
The script refuses to touch a page that has no entry - it never invents a rating.
It updates BOTH the JSON-LD aggregateRating and the visible "★ x / 5 (n reviews on Walmart)" line.
"""
import argparse, json, os, re, subprocess, sys, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGES = {
    "kbb-288": "products/kbb-288.html",
    "kbb-250": "products/kbb-250.html",
    "kcs-315": "products/kcs-315.html",
    "pcd-220": "products/pcd-220.html",
    "am66":    "products/am66.html",
}

def apply_one(path, rating, count, item_url, fetched_at):
    t = open(path, encoding="utf-8").read()
    before = t
    # 1. JSON-LD aggregateRating
    def repl_ld(m):
        block = m.group(0)
        block = re.sub(r'("ratingValue"\s*:\s*")[\d.]+(")', r'\g<1>%s\g<2>' % rating, block)
        block = re.sub(r'("reviewCount"\s*:\s*")[\d,]+(")', r'\g<1>%s\g<2>' % count, block)
        return block
    t = re.sub(r'"aggregateRating"\s*:\s*\{.*?\}', repl_ld, t, flags=re.S)
    # 2. visible line
    t = re.sub(r'★\s*[\d.]+\s*/\s*5\s*\(\s*[\d,]+\s*reviews on Walmart\s*\)',
               '★ %s / 5 (%s reviews on Walmart)' % (rating, f"{count:,}"), t)
    # 3. provenance stamp: where the number came from and when
    stamp = ('<span class="rating-source" data-rating-source="%s" data-rating-fetched="%s">'
             'Synced from Walmart on %s</span>') % (item_url, fetched_at,
             datetime.datetime.fromisoformat(fetched_at.replace("Z", "+00:00")).strftime("%d %b %Y"))
    if 'rating-source' not in t and 'Synced from Walmart on' in t:
        t = re.sub(r'(</p>\s*)(?=\s*(?:</div>|<div class="[^"]*(?:card|spec)))', stamp + r'\1', t, count=1)
    if t == before:
        print(f"  !! {os.path.basename(path)}: nothing changed")
        return False
    open(path, "w", encoding="utf-8").write(t)
    print(f"  ok {os.path.basename(path)}: {rating} / {count} reviews")
    return True

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    data = json.load(open(a.data, encoding="utf-8"))
    changed = 0
    for model, page in PAGES.items():
        if model not in data:
            print(f"  -- {model}: no verified data, left untouched")
            continue
        d = data[model]
        for k in ("rating", "reviewCount", "itemUrl", "fetchedAt"):
            if k not in d:
                print(f"  !! {model}: missing {k}, skipped")
                break
        else:
            if a.apply:
                changed += apply_one(os.path.join(ROOT, page), d["rating"], d["reviewCount"], d["itemUrl"], d["fetchedAt"])
    print(f"  changed: {changed}")
    if a.apply and changed:
        print("  next: git add -A && git commit -m 'Sync product ratings with Walmart' && git push origin main")

if __name__ == "__main__":
    main()
