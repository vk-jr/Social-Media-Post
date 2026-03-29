# PostGen — LinkedIn Post Generator

A self-improving LinkedIn post generator built for AI/Tech consultants who want organic leads through daily content.

## Quick Start

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Add your Claude API key
Edit the `.env` file:
```
ANTHROPIC_API_KEY=your-api-key-here
```
Or add it through the Settings page after starting the app.

### 3. Run the app
```bash
python app.py
```
Open http://localhost:5000 in your browser.

## Daily Workflow

1. **Check Trending** — Click "Refresh Feed" on the Trending page to get latest AI/tech/business news
2. **Generate Posts** — Pick a trending topic (or write your own), choose spice level, hit Generate
3. **Review & Edit** — Edit the posts inline, copy to clipboard
4. **Post to LinkedIn** — Paste morning post (7:30-8:30 AM) and evening post (5:00-6:30 PM)
5. **Mark as Posted** — Click "Mark as Posted" on each post
6. **Submit Feedback** — Next day, go to Feedback page, enter your metrics (likes, comments, shares)
7. **System Learns** — The generator adapts based on what performs well

## Pages

| Page | What it does |
|------|-------------|
| Dashboard | Today's posts, streak, stats, trending preview |
| Generate | Create 2 posts with template/mood/spice controls |
| Trending | Scraped news + creator content, one-click generate |
| Calendar | Weekly view of all posts, status tracking |
| Analytics | Charts showing engagement trends, best templates, pillars |
| Feedback | Input post performance metrics for the learning engine |
| History | Search/filter all past posts |
| Settings | API key, tracked creators, RSS feeds |

## The Learning Engine

Every time you submit feedback, the system:
- Tracks which templates get the most engagement
- Learns which hook styles perform best
- Identifies your best content pillars
- Finds optimal post length
- Adjusts spice/humor recommendations

This data feeds into every future generation, making posts progressively better.

## Tech Stack

- Python + Flask
- SQLite (zero config database)
- Tailwind CSS + Alpine.js (beautiful, reactive UI)
- Claude API (post generation)
- BeautifulSoup + feedparser (news scraping)
- Chart.js (analytics visualizations)
