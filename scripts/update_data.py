import json
import os
import re
from datetime import datetime, timezone, timedelta
from html import unescape
from urllib.parse import quote
import feedparser
import requests

JST = timezone(timedelta(hours=9))

RSS_FEEDS = [
    ("任天堂トピックス", "https://www.nintendo.com/jp/topics/rss.xml"),
    ("4Gamer", "https://www.4gamer.net/rss/index.xml"),
    ("GAME Watch", "https://game.watch.impress.co.jp/data/rss/1.0/gmw/feed.rdf"),
    ("Googleニュース (スプラトゥーン3)", f"https://news.google.com/rss/search?q={quote('スプラトゥーン3')}&hl=ja&gl=JP&ceid=JP:ja"),
]

KEYWORDS = [
    "スプラトゥーン3",
    "スプラトゥーン",
    "splatoon 3",
    "splatoon3",
    "splatoon",
    "サーモンラン",
    "フェス",
    "バンカラ",
]


def clean_text(text: str) -> str:
    if not text:
        return ""
    no_tags = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", unescape(no_tags)).strip()


def is_splatoon_related(title: str, summary: str) -> bool:
    target = f"{title} {summary}".lower()
    return any(kw.lower() in target for kw in KEYWORDS)


def format_entry_date(entry) -> str:
    for attr in ("published_parsed", "updated_parsed"):
        parsed = getattr(entry, attr, None)
        if parsed:
            dt = datetime(*parsed[:6], tzinfo=timezone.utc).astimezone(JST)
            return dt.strftime("%Y-%m-%d %H:%M")
    return datetime.now(JST).strftime("%Y-%m-%d %H:%M")


def fetch_news(limit: int = 8) -> list[dict]:
    matched = []
    fallback = []
    seen_links = set()

    for source_name, url in RSS_FEEDS:
        try:
            feed = feedparser.parse(url)
            for entry in getattr(feed, "entries", [])[:15]:
                title = clean_text(getattr(entry, "title", ""))
                link = getattr(entry, "link", "").strip()
                summary = clean_text(getattr(entry, "summary", ""))
                if not title or not link or link in seen_links:
                    continue
                seen_links.add(link)

                item = {
                    "title": title,
                    "link": link,
                    "source": source_name,
                    "published": format_entry_date(entry),
                    "summary": summary[:100],
                }

                if is_splatoon_related(title, summary):
                    matched.append(item)
                elif len(fallback) < 5:
                    fallback.append(item)
        except Exception as e:
            print(f"[WARN] RSS fetch failed ({source_name}): {e}")

    combined = matched[:limit]
    if len(combined) < 4:
        for item in fallback:
            if item["link"] not in {x["link"] for x in combined}:
                combined.append(item)
            if len(combined) >= 4:
                break

    return combined


def fetch_videos(limit: int = 6) -> list[dict]:
    api_key = os.environ.get("YOUTUBE_API_KEY", "").strip()
    if not api_key:
        print("[INFO] YOUTUBE_API_KEY is not set; skipping YouTube fetch.")
        return []

    params = {
        "part": "snippet",
        "q": "スプラトゥーン3",
        "type": "video",
        "order": "date",
        "maxResults": limit,
        "regionCode": "JP",
        "relevanceLanguage": "ja",
        "key": api_key,
    }

    try:
        res = requests.get("https://www.googleapis.com/youtube/v3/search", params=params, timeout=15)
        res.raise_for_status()
        data = res.json()
    except Exception as e:
        print(f"[WARN] YouTube API request failed: {e}")
        return []

    videos = []
    for item in data.get("items", []):
        video_id = item.get("id", {}).get("videoId", "")
        snippet = item.get("snippet", {})
        if not video_id:
            continue
        thumbnails = snippet.get("thumbnails", {})
        thumb_url = (
            thumbnails.get("high", {}).get("url")
            or thumbnails.get("medium", {}).get("url")
            or thumbnails.get("default", {}).get("url")
            or f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg"
        )
        videos.append({
            "title": clean_text(snippet.get("title", "")),
            "channel": clean_text(snippet.get("channelTitle", "")),
            "published": snippet.get("publishedAt", "")[:10],
            "url": f"https://www.youtube.com/watch?v={video_id}",
            "thumbnail": thumb_url,
        })

    return videos


def main() -> None:
    os.makedirs("data", exist_ok=True)
    now_jst = datetime.now(JST).strftime("%Y-%m-%d %H:%M JST")

    payload = {
        "updated_at": now_jst,
        "news": fetch_news(limit=8),
        "videos": fetch_videos(limit=6),
    }

    with open("data/status.json", "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    print(f"Updated data/status.json at {now_jst} (news={len(payload['news'])}, videos={len(payload['videos'])})")


if __name__ == "__main__":
    main()
