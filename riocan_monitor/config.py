"""Settings for the demo. Change values here, not in the other files."""
import os
from datetime import date

from dotenv import load_dotenv

load_dotenv()  # reads OPENROUTER_API_KEY (and optional AI_MODEL) from the .env file

# The page we monitor
SOURCE_NAME = "CSSB (Canadian Sustainability Standards Board)"
SOURCE_URL = "https://www.frascanada.ca/en/cssb/news-listings"
SOURCE_TYPE = "Primary"  # official standard setter, not media

# The RioCan ESG report (used by the ESG Gap Checker)
RIOCAN_PDF = os.path.join("data", "riocan_esg_report.pdf")
RIOCAN_DOC_NAME = "RioCan 2026 ESG Report"

# All RioCan documents that are chunked and embedded for RAG (official RioCan PDFs; build_index.bat downloads them)
_Q4 = "https://s29.q4cdn.com/937534249/files/"
RIOCAN_DOCS = [
    {"id": "esg", "name": "2026 ESG Report", "path": RIOCAN_PDF,
     "url": _Q4 + "doc_downloads/2026/06/15/RioCan-2026-ESG-report.pdf"},
    {"id": "esg_supplement", "name": "2026 ESG Supplement (reporting year 2025)",
     "path": os.path.join("data", "docs", "RioCan-2026-ESG-Supplement.xlsx"),
     "url": _Q4 + "doc_downloads/2026/06/15/RioCan-2026-ESG-Supplement.xlsx"},
    {"id": "annual", "name": "2025 Annual Report (Q4 2025 Report to Unitholders)",
     "path": os.path.join("data", "docs", "REI-Q4-2025-Report-to-Unitholders.pdf"),
     "url": _Q4 + "doc_financials/2025/q4/REI-Q4-2025-Report-to-Unitholders.pdf"},
    {"id": "aif", "name": "2026 Annual Information Form", "path": os.path.join("data", "docs", "Q4-2025-AIF-Final.pdf"),
     "url": _Q4 + "doc_downloads/2026/Q4-2025-AIF-Final.pdf"},
    {"id": "q3", "name": "Q3 2026 Report to Unitholders",
     "path": os.path.join("data", "docs", "REI-Q3-2026-Report-to-Unitholders.pdf"),
     "url": _Q4 + "content_files/REI-Q3-2026-Report-to-Unitholders.pdf"},
    {"id": "supp", "name": "Q3 2026 Supplemental Information", "path": os.path.join("data", "docs", "Q3-2026-Supplemental.pdf"),
     "url": _Q4 + "content_files/Q3-2026-Supplemental.pdf"},
]

# Local database that remembers what we saw last time
DB_PATH = os.path.join("data", "monitor.db")

# Sample mode: real CSSB items and pre-computed AI results, works with no internet / API key
SAMPLE_DIR = "sample_data"

# How far back each run looks, and cost control for AI calls
NEWS_DAYS = 14            # news published in the last 14 days
PERMIT_DAYS = 60          # building permits issued/applied in the last 60 days
MAX_NEW_PER_SOURCE = 8    # at most 8 new items analysed per source per run
AI_WORKERS = 6            # AI calls made in parallel
# Politeness (MGOC50 Technical Implementation): at most one request per minute to the same server.
# Live source checks use the course's one-request-per-minute limit by default.
# The prepared Sample mode is available for a quick classroom demonstration.
POLITE_SECONDS = max(60.0, float(os.getenv("POLITE_SECONDS", "60")))

# Demo: pretend our previous check happened on this date
DEFAULT_LAST_CHECK = date(2026, 8, 1)

# AI model via OpenRouter (team key from the course; model can be overridden in .env)
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
AI_MODEL = os.getenv("AI_MODEL", "deepseek/deepseek-v4.1-flash")
MAX_TOKENS = 2048  # instructor's recommended output limit
EMBED_MODEL = os.getenv("EMBED_MODEL", "openai/text-embedding-3-small")  # embeddings, also via OpenRouter
DUPLICATE_SIMILARITY = 0.80  # headline cosine similarity above which reports from DIFFERENT outlets count as the same story
# (calibrated on real data, Nov 23: same-story pairs scored 0.80-0.90; one outlet's separate announcements can score 0.90, hence the different-outlet rule)
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "").strip()
HAS_API_KEY = OPENROUTER_API_KEY.startswith("sk-or-")
