import datetime
import json
import os
from pathlib import Path
from zoneinfo import ZoneInfo

import feedparser
import requests

JST = ZoneInfo("Asia/Tokyo")
now = datetime.datetime.now(JST)

root = Path(__file__).resolve().parent.parent
data_path = root / "data" / "status.json"
data_path.parent.mkdir(parents=True, exist_ok=True)

previous_data = {}
if data_path.exists():
    try:
        previous_data = json.loads(data_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        previous_data = {}

# 1. RSSフィードから関連記事を抽出
rss_urls = [
    "https://topics.nintendo.co.jp/rss",
]
keywords = ("スプラトゥーン3", "スプラトゥーン", "Splatoon 3", "Splatoon")

collected_news = []
for url in rss_urls:
    feed = feedparser.parse(url)
    for entry in getattr(feed, "entries", []):
        title = (entry.get("title") or "").strip()
        link = (entry.get("link") or "").strip()
        published = (entry.get("published") or entry.get("updated") or "").strip()
        if link and any(k.lower() in title.lower() for k in keywords):
            collected_news.append({
                "title": title,
                "url": link,
                "published": published,
            })

seen_urls = set()
news_items = []
for item in collected_news:
    if item["url"] not in seen_urls:
        seen_urls.add(item["url"])
        news_items.append(item)
news_items = news_items[:8]

if not news_items and previous_data.get("news"):
    news_items = previous_data["news"]

# 2. YouTube Data API v3 で話題動画を検索
api_key = os.environ.get("YOUTUBE_API_KEY", "").strip()
videos = []

if api_key:
    published_after = (
        (now - datetime.timedelta(days=3))
        .astimezone(datetime.timezone.utc)
        .strftime("%Y-%m-%dT%H:%M:%SZ")
    )
    try:
        resp = requests.get(
            "https://www.googleapis.com/youtube/v3/search",
            params={
                "key": api_key,
                "part": "snippet",
                "q": "スプラトゥーン3",
                "type": "video",
                "order": "viewCount",
                "publishedAfter": published_after,
                "regionCode": "JP",
                "relevanceLanguage": "ja",
                "maxResults": 6,
            },
            timeout=15,
        )
        resp.raise_for_status()
        for item in resp.json().get("items", []):
            vid = item.get("id", {}).get("videoId")
            snip = item.get("snippet", {})
            if vid:
                thumbs = snip.get("thumbnails", {})
                thumb_url = (
                    thumbs.get("medium", {}).get("url")
                    or thumbs.get("high", {}).get("url")
                    or thumbs.get("default", {}).get("url")
                    or ""
                )
                videos.append({
                    "title": snip.get("title", ""),
                    "channel": snip.get("channelTitle", ""),
                    "url": f"https://www.youtube.com/watch?v={vid}",
                    "thumbnail": thumb_url,
                    "published_at": snip.get("publishedAt", ""),
                })
    except requests.RequestException as exc:
        print(f"YouTube API request warning: {exc}")

if not videos and previous_data.get("videos"):
    videos = previous_data["videos"]

payload = {
    "last_updated_jst": now.strftime("%Y-%m-%d %H:%M JST"),
    "news": news_items,
    "videos": videos,
}

data_path.write_text(
    json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
    encoding="utf-8",
)