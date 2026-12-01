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
    ("Googleニュース (スプラトゥーン3 アプデ)", f"https://news.google.com/rss/search?q={quote('スプラトゥーン3 アップデート OR Ver.')}&hl=ja&gl=JP&ceid=JP:ja"),
    ("Googleニュース (スプラトゥーン3)", f"https://news.google.com/rss/search?q={quote('スプラトゥーン3')}&hl=ja&gl=JP&ceid=JP:ja"),
]

KEYWORDS = [
    "スプラトゥーン3",
    "スプラトゥーン",
    "splatoon 3",
    "splatoon3",
    "splatoon",
    "アップデート",
    "ver.",
    "サーモンラン",
    "フェス",
    "バンカラ",
]

CURATED_GUIDES = [
    {
        "category": "アプデ情報",
        "title": "Ver. 12.0.0 / 12.0.1 の主な変更点",
        "points": [
            "バンカラマッチ（チャレンジ）のマッチメイク調整および不具合修正が実施",
            "ボールド・シャープマーカーは火力強化の一方でインク消費量が増加（.52は塗り半径縮小）",
            "サメライドは爆発後の無敵時間が延びつつ爆発範囲が縮小、マルチミサイルやエナスタにも調整",
        ],
    },
    {
        "category": "スプラシューター運用",
        "title": "スプラシューターの立ち回り・注目ポイント",
        "points": [
            "射程と連射力・塗りのバランスが良く、前線維持からキル・カバーまで万能にこなせる",
            "対面は遮蔽物と足元塗りを活かして横回り込み・潜伏から先手を取り、撃ち合いの土俵を作る",
            "高台や長射程にはサブで圧をかけ、スペシャルは打開・人数有利の押し込み・高台どかしに切る",
        ],
    },
    {
        "category": "全ステージ強ポジ（前半）",
        "title": "ユノハナ / シー Sour / マヒマヒ / アマビ / チョウザメ / ザトウ / ゴンズイ",
        "points": [
            "ユノハナ大渓谷：中央高台〜左右通路の確保。崖下や中央低所に長居せず高台から射線を管理",
            "ゴンズイ地区：中央の高台・橋周辺と左右ルート。塗りを広げて挟み込みと逃げ道を確保",
            "ヤガラ市場：中央のブロック・高台周り。敵の侵入ルートを遮蔽物で切りつつ側面から詰める",
            "マヒマヒリゾート＆スパ：水位変化に合わせて中央・高台を素早く取り直し、孤立しないよう注意",
            "海女美術大学：中央の台座・高台と左右の通路。正面の撃ち合いを避けて横から圧をかける",
            "チョウザメ造船：中央の高台・ベルトコンベア周辺。相手の高台をサブやスペシャルでどかしてから詰める",
            "ザトウマーケット：中央の高台・スロープ周り。塗りで足場を作り、敵の潜伏位置をクリアリング",
        ],
    },
    {
        "category": "全ステージ強ポジ（中盤）",
        "title": "スメーシー / カジキ / ナンプラー / マテガイ / ナメロウ / キンメダイ / マサバ",
        "points": [
            "スメーシーワールド：中央の回転床・高台。床の動きに合わせて射線と退路を常に意識",
            "カジキ空港：中央広場〜左右の高台・通路。見通しが良い場所では遮蔽物を使って射線を切る",
            "ナンプラー遺跡：中央高台と左右ルート。足場が狭い箇所が多いため、塗り状況と落下・囲まれに注意",
            "マテガイ放水路：中央高台〜左右の通路。高台から下へ降りるタイミングと退路の確保が鍵",
            "ナメロウ金属：中央のエリア・高台周辺。左右の移動ルートを活かして相手の視線を散らす",
            "キンメダイ美術館：中央の回転台・高台。回転台の上は狙われやすいため、壁や高台と組み合わせて使う",
            "マサバ海峡大橋：中央〜橋上の高台・遮蔽物。一本道になりやすいため、無理な突撃を控えて挟む",
        ],
    },
    {
        "category": "全ステージ強ポジ（後半・追加）",
        "title": "クサヤ / ヒラメ / マンタ / タラポート / コンブ / オヒョウ / タカアシ / デカライン / カラマリア",
        "points": [
            "クサヤ温泉：中央〜左右の段差・高台。段差を活かした撃ち合いと、裏取り・側面ケアが重要",
            "ヒラメが丘団地：高低差のある屋根・高台が要。高い位置から塗り・キルを作りつつ降り際をケア",
            "マンタマリア号：中央甲板〜高台・マスト周辺。遮蔽物が多く、潜伏と対面力の見せ場が多い",
            "タラポートショッピングパーク：中央高台〜左右の通路。高台を取れたら射線管理とカウント維持に集中",
            "コンブトラック：中央のすり鉢・高台周辺。高低差と壁を活かして相手のエイムをずらす",
            "オヒョウ海運：コンテナや高台を遮蔽物に使う。コンテナ裏の潜伏・奇襲と退路確保がポイント",
            "タカアシ経済特区：中央高台と左右のルート。高台を奪われたら無理せず引いて立て直す",
            "デカライン高架下：中央の高台・広場周辺。塗り広げと高台からの射線コントロールが重要",
            "バイガイ亭 / カラマリアなど追加ステージ：中央の高台・段差と側面ルートを優先し、孤立を避けて味方と合わせる",
        ],
    },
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
                    "summary": summary[:110],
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
        "q": "スプラトゥーン3 スプラシューター",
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
        "guides": CURATED_GUIDES,
        "news": fetch_news(limit=8),
        "videos": fetch_videos(limit=6),
    }

    with open("data/status.json", "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    print(f"Updated data/status.json at {now_jst} (guides={len(payload['guides'])}, news={len(payload['news'])}, videos={len(payload['videos'])})")


if __name__ == "__main__":
    main()
