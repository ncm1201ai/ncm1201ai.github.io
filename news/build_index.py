#!/usr/bin/env python3
"""Rebuild news/index.html and the three topic pages from dated articles.

Scans news/YYYY-MM-DD-<topic>.html, groups articles by date (newest first),
pins today's Hong Kong update at the top, and writes:
  news/index.html
  news/international.html
  news/hong-kong.html
  news/finance.html
"""
from __future__ import annotations

import html
import re
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
HKT = ZoneInfo("Asia/Hong_Kong")

TOPICS = {
    "international": {
        "label": "國際新聞",
        "short": "國際",
        "icon": "🌍",
        "description": "全球地緣政治、衝突與人道危機、外交、經濟及重大災害。",
    },
    "finance": {
        "label": "財經新聞",
        "short": "財經",
        "icon": "💰",
        "description": "市場、利率、通脹、企業產業及香港經濟動向。",
    },
    "hong-kong": {
        "label": "香港新聞",
        "short": "香港",
        "icon": "🇭🇰",
        "description": "香港政治、經濟、社會、司法、政策、交通及民生。",
    },
}

TOPIC_ORDER = {slug: i for i, slug in enumerate(TOPICS)}
ARTICLE_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})-(international|finance|hong-kong)\.html$")
TITLE_RE = re.compile(r"<title>(.*?)</title>", re.S | re.I)
TIME_RE = re.compile(r"(\d{1,2}):(\d{2})")


def parse_article(path: Path) -> dict | None:
    match = ARTICLE_RE.match(path.name)
    if not match:
        return None
    date_s, slug = match.groups()
    text = path.read_text(encoding="utf-8")
    title_match = TITLE_RE.search(text)
    title = (
        html.unescape(re.sub(r"<[^>]+>", "", title_match.group(1))).strip()
        if title_match
        else path.stem
    )
    time_match = TIME_RE.search(title)
    time = f"{int(time_match.group(1)):02d}:{time_match.group(2)}" if time_match else ""
    return {
        "date": date_s,
        "slug": slug,
        "title": title,
        "time": time,
        "file": path.name,
    }


def load_articles() -> list[dict]:
    articles = []
    for path in sorted(HERE.glob("*.html")):
        article = parse_article(path)
        if article:
            articles.append(article)
    return articles


def parse_date(date_s: str) -> datetime:
    return datetime.strptime(date_s, "%Y-%m-%d")


def fmt_date(date_s: str, include_weekday: bool = True) -> str:
    d = parse_date(date_s)
    weekdays = ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"]
    suffix = f"（{weekdays[d.weekday()]}）" if include_weekday else ""
    return f"{d.year}年{d.month}月{d.day}日{suffix}"


def sort_items(items: list[dict]) -> list[dict]:
    return sorted(
        items,
        key=lambda a: (a["time"] or "00:00", TOPIC_ORDER[a["slug"]]),
        reverse=True,
    )


def article_card(article: dict) -> str:
    topic = TOPICS[article["slug"]]
    return (
        '<a class="card" href="'
        + article["file"]
        + '">\n'
        + '  <div class="card-top">'
        + f'<span class="tag">{topic["icon"]} {topic["label"]}</span>'
        + f'<span class="time">{article["time"] or "—"}</span>'
        + "</div>\n"
        + "  <h2>"
        + html.escape(article["title"])
        + "</h2>\n"
        + "</a>"
    )


def pinned_card(article: dict) -> str:
    topic = TOPICS[article["slug"]]
    return (
        '<a class="pinned-card" href="'
        + article["file"]
        + '">\n'
        + '  <span class="pin-top">'
        + f'<span class="pin-topic">{topic["icon"]} {topic["label"]}</span>'
        + f'<span class="pin-time">{article["time"] or "—"}</span>'
        + "</span>\n"
        + '  <span class="pin-title">'
        + html.escape(article["title"])
        + "</span>\n"
        + "</a>"
    )


def pinned_section(items: list[dict], heading: str, date_label: str, empty_text: str = "今日暫無更新。") -> str:
    head = (
        '<section class="pinned" aria-labelledby="pinned-title">'
        '<div class="section-head">'
        '<span class="pin-icon" aria-hidden="true">📌</span>'
        '<h2 id="pinned-title">'
        + html.escape(heading)
        + "</h2>"
        + f'<span class="pill">{html.escape(date_label)}</span>'
        + "</div>"
    )
    if not items:
        return head + f'<p class="empty">{html.escape(empty_text)}</p></section>'
    cards = "".join(pinned_card(article) for article in items[:3])
    return head + f'<div class="pinned-grid">{cards}</div></section>'


def date_groups(articles: list[dict]) -> str:
    by_date: dict[str, list[dict]] = {}
    for article in articles:
        by_date.setdefault(article["date"], []).append(article)

    groups = []
    for date_s in sorted(by_date, reverse=True):
        items = sort_items(by_date[date_s])
        groups.append(
            '<article class="day-group">'
            '<div class="day-head">'
            f"<h2>{fmt_date(date_s)}</h2>"
            f"<span>{len(items)} 則更新</span>"
            "</div>"
            '<div class="grid">'
            + "".join(article_card(article) for article in items)
            + "</div>"
            "</article>"
        )
    return "".join(groups) or '<p class="empty">暫無新聞。</p>'


def topic_nav(current: str | None = None) -> str:
    links = []
    for slug, topic in TOPICS.items():
        cls = ' class="current"' if slug == current else ""
        links.append(
            f'<a href="{slug}.html"{cls}><span aria-hidden="true">{topic["icon"]}</span> {topic["label"]}</a>'
        )
    return '<nav class="topic-switch" aria-label="主題切換">' + "".join(links) + "</nav>"


def shell(title: str, description: str, header_html: str, content: str, updated: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <meta name="description" content="{html.escape(description)}">
  <title>{html.escape(title)}</title>
  <link rel="stylesheet" href="/mobile-readability.css?v=7">
  <link rel="stylesheet" href="news.css?v=1">
</head>
<body>
{header_html}
  <main>
{content}
  </main>
  <footer>
    最後更新：{html.escape(fmt_date(updated, include_weekday=False))}（香港時間）｜<a href="../index.html">← 工具入口</a>
  </footer>
</body>
</html>
"""


def header(title: str, description: str, icon: str | None = None, kicker: str = "Daily Briefings") -> str:
    icon_html = f'<span class="header-icon" aria-hidden="true">{icon}</span>' if icon else ""
    return (
        "<header>"
        '<div class="header-inner">'
        f'<span class="kicker">{html.escape(kicker)}</span>'
        f"<h1>{icon_html}{html.escape(title)}</h1>"
        f"<p>{html.escape(description)}</p>"
        "</div>"
        "</header>"
    )


def build_index(articles: list[dict], today: str) -> str:
    today_items = sort_items([a for a in articles if a["date"] == today])
    pinned = today_items or sort_items(articles)[:1]
    pinned_heading = "今日更新" if today_items else "最新更新"
    pinned_label = fmt_date(today) if today_items else fmt_date(pinned[0]["date"]) if pinned else "—"

    topic_cards = []
    for slug, topic in TOPICS.items():
        count = sum(1 for a in articles if a["slug"] == slug)
        topic_cards.append(
            '<a class="topic-card" href="'
            + slug
            + '.html">'
            f'<span class="topic-icon" aria-hidden="true">{topic["icon"]}</span>'
            '<span class="topic-text">'
            f"<strong>{html.escape(topic['label'])}</strong>"
            f"<small>{html.escape(topic['description'])}</small>"
            "</span>"
            f'<span class="topic-count">{count} 則</span>'
            "</a>"
        )

    content = (
        pinned_section(pinned, pinned_heading, pinned_label)
        + '<section class="topics-section" aria-labelledby="topics-title">'
        '<div class="section-head">'
        '<h2 id="topics-title">主題</h2>'
        '<span class="pill">按主題瀏覽</span>'
        "</div>"
        '<nav class="topics" aria-label="新聞主題">'
        + "".join(topic_cards)
        + "</nav>"
        "</section>"
        + '<section class="dates-section" aria-labelledby="dates-title">'
        '<div class="section-head">'
        '<h2 id="dates-title">按日期瀏覽</h2>'
        '<span class="pill">最新在上</span>'
        "</div>"
        + date_groups(articles)
        + "</section>"
    )

    return shell(
        "每日新聞摘要",
        "國際、香港及財經新聞摘要，按日期整理，今日更新置頂，附可靠來源與文內引註。",
        header("每日新聞摘要", "國際、香港及財經新聞，由 Hermes 每日整理，附可靠來源與文內引註。"),
        content,
        today,
    )


def build_topic(slug: str, articles: list[dict], today: str) -> str:
    topic = TOPICS[slug]
    topic_articles = [a for a in articles if a["slug"] == slug]
    today_items = sort_items([a for a in topic_articles if a["date"] == today])
    pinned = today_items or sort_items(topic_articles)[:1]
    pinned_heading = "今日更新" if today_items else "最新更新"
    pinned_label = (
        fmt_date(today)
        if today_items
        else fmt_date(pinned[0]["date"])
        if pinned
        else "—"
    )

    content = (
        topic_nav(slug)
        + pinned_section(pinned, pinned_heading, pinned_label)
        + '<section class="dates-section" aria-labelledby="dates-title">'
        '<div class="section-head">'
        '<h2 id="dates-title">按日期瀏覽</h2>'
        '<span class="pill">最新在上</span>'
        "</div>"
        + date_groups(topic_articles)
        + "</section>"
    )

    return shell(
        f"{topic['label']} | 每日新聞摘要",
        f"{topic['description']} 按日期整理，今日更新置頂。",
        header(topic["label"], topic["description"], icon=topic["icon"]),
        content,
        today,
    )


def main() -> None:
    articles = load_articles()
    today = datetime.now(HKT).strftime("%Y-%m-%d")
    (HERE / "index.html").write_text(build_index(articles, today), encoding="utf-8")
    for slug in TOPICS:
        (HERE / f"{slug}.html").write_text(build_topic(slug, articles, today), encoding="utf-8")
    print(f"Rebuilt news index and topic pages from {len(articles)} articles ({today}).")


if __name__ == "__main__":
    main()