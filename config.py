import os
from dotenv import load_dotenv

load_dotenv()

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-key")
DATABASE_PATH = os.path.join(os.path.dirname(__file__), "data", "linkedin_posts.db")
DOCUMENTS_DIR = os.path.join(os.path.dirname(__file__), "data", "documents")

# Default tracked creators
DEFAULT_CREATORS = [
    {"name": "Ethan Mollick", "url": "https://www.linkedin.com/in/emollick/"},
    {"name": "Allie K. Miller", "url": "https://www.linkedin.com/in/alliekmiller/"},
    {"name": "Cassie Kozyrkov", "url": "https://www.linkedin.com/in/kozyrkov/"},
    {"name": "Nate Herkelman", "url": "https://www.linkedin.com/in/nateherkelman/"},
]

# RSS feeds for trending news
NEWS_FEEDS = [
    {"name": "TechCrunch AI", "url": "https://techcrunch.com/category/artificial-intelligence/feed/"},
    {"name": "The Verge AI", "url": "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml"},
    {"name": "MIT Tech Review", "url": "https://www.technologyreview.com/feed/"},
    {"name": "Hacker News", "url": "https://hnrss.org/frontpage"},
    {"name": "AI News", "url": "https://buttondown.com/ainews/rss"},
]

# Content pillars
PILLARS = ["AI & Business Impact", "Entrepreneurship", "Productivity & Systems", "Industry Trends"]

# Post templates list
TEMPLATES = [
    "Hot Take / Contrarian View",
    "X Things I Learned About Y",
    "Mini Case Study / Client Story",
    "Before/After Transformation",
    "Tool/Trend Breakdown",
    "Personal Story + Business Lesson",
    "Data Point → Insight → Action",
    "Question-Led Post",
    "Myth-Busting",
    "Step-by-Step How-To",
    "I Was Wrong / Admission",
    "Observation + Prediction",
    "Two Types Comparison",
    "Behind the Scenes",
    "Rapid-Fire Quick Thoughts",
]

HOOK_TYPES = [
    "Contrarian",
    "Curiosity / Open Loop",
    "Story",
    "Data / Authority",
    "Direct Address",
    "Pattern Interrupt",
]
