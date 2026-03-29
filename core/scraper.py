import json
import feedparser
import requests
from bs4 import BeautifulSoup
from datetime import datetime
import config
from core import models


def _classify_pillar(text):
    """Simple keyword-based pillar classification."""
    text_lower = text.lower()

    ai_keywords = ["ai", "artificial intelligence", "machine learning", "llm", "gpt",
                    "claude", "openai", "generative", "neural", "deep learning",
                    "automation", "chatbot", "model", "transformer", "agent"]
    entrepreneurship_keywords = ["startup", "founder", "business", "revenue", "growth",
                                  "client", "consulting", "pricing", "sales", "entrepreneur",
                                  "company", "hiring", "team", "leadership", "management"]
    productivity_keywords = ["productivity", "workflow", "tool", "system", "efficiency",
                              "time", "automation", "process", "template", "hack",
                              "routine", "habit", "optimize"]
    trends_keywords = ["trend", "future", "prediction", "report", "study", "data",
                        "research", "industry", "market", "regulation", "policy",
                        "update", "release", "launch", "announce"]

    scores = {
        "AI & Business Impact": sum(1 for k in ai_keywords if k in text_lower),
        "Entrepreneurship": sum(1 for k in entrepreneurship_keywords if k in text_lower),
        "Productivity & Systems": sum(1 for k in productivity_keywords if k in text_lower),
        "Industry Trends": sum(1 for k in trends_keywords if k in text_lower),
    }

    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else "Industry Trends"


def scrape_rss_feeds():
    """Fetch trending topics from RSS feeds."""
    feeds_json = models.get_setting("feeds", "")
    if feeds_json:
        try:
            feeds = json.loads(feeds_json)
        except json.JSONDecodeError:
            feeds = config.NEWS_FEEDS
    else:
        feeds = config.NEWS_FEEDS

    topics = []
    for feed_info in feeds:
        try:
            parsed = feedparser.parse(feed_info["url"])
            for entry in parsed.entries[:5]:
                title = entry.get("title", "").strip()
                summary = entry.get("summary", "")
                if summary:
                    soup = BeautifulSoup(summary, "html.parser")
                    summary = soup.get_text()[:300]

                link = entry.get("link", "")

                if title:
                    topics.append({
                        "source": feed_info["name"],
                        "title": title,
                        "summary": summary,
                        "url": link,
                        "pillar": _classify_pillar(title + " " + summary),
                    })
        except Exception:
            continue

    return topics


def scrape_creator_mentions():
    """Search for recent content from tracked LinkedIn creators via Google News RSS."""
    creators_json = models.get_setting("creators", "")
    if creators_json:
        try:
            creators = json.loads(creators_json)
        except json.JSONDecodeError:
            creators = config.DEFAULT_CREATORS
    else:
        creators = config.DEFAULT_CREATORS

    topics = []
    for creator in creators:
        name = creator["name"] if isinstance(creator, dict) else creator
        try:
            # Use Google News RSS to find recent mentions
            search_query = f"{name} AI LinkedIn"
            url = f"https://news.google.com/rss/search?q={requests.utils.quote(search_query)}&hl=en-US&gl=US&ceid=US:en"
            parsed = feedparser.parse(url)

            for entry in parsed.entries[:3]:
                title = entry.get("title", "").strip()
                summary = entry.get("summary", "")
                if summary:
                    soup = BeautifulSoup(summary, "html.parser")
                    summary = soup.get_text()[:300]

                link = entry.get("link", "")

                if title:
                    topics.append({
                        "source": f"{name} (via News)",
                        "title": title,
                        "summary": summary,
                        "url": link,
                        "pillar": _classify_pillar(title + " " + summary),
                    })
        except Exception:
            continue

    return topics


def scrape_all():
    """Run all scrapers and return combined results."""
    all_topics = []

    # RSS feeds
    rss_topics = scrape_rss_feeds()
    all_topics.extend(rss_topics)

    # Creator mentions
    creator_topics = scrape_creator_mentions()
    all_topics.extend(creator_topics)

    # Deduplicate by title similarity
    seen_titles = set()
    unique_topics = []
    for topic in all_topics:
        title_key = topic["title"].lower()[:50]
        if title_key not in seen_titles:
            seen_titles.add(title_key)
            unique_topics.append(topic)

    return unique_topics
