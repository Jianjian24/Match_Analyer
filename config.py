"""Project configuration constants."""

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
DATA_DIR = PROJECT_ROOT / "data"
CACHE_DIR = DATA_DIR / "cache"
FIXTURES_CACHE_DIR = CACHE_DIR / "fixtures"
DETAIL_CACHE_DIR = FIXTURES_CACHE_DIR / "detail"
META_CACHE_DIR = CACHE_DIR / "meta"

API_BASE_URL = "https://v3.football.api-sports.io"
API_DAILY_LIMIT = 100
API_WARN_THRESHOLD = 95
API_DEFAULT_MAX_CALLS_PER_RUN = 90

# Rate limit: free tier ~10 requests/minute
API_REQUEST_INTERVAL_SEC = 6.5
API_RETRY_COUNT = 5
API_RETRY_DELAY_SEC = 10
FIXTURE_IDS_BATCH_SIZE = 20  # paid plans only; free tier uses single-id requests

# Premier League
DEFAULT_LEAGUE_ID = 39
DEFAULT_LEAGUE_NAME = "Premier League"
DEFAULT_SEASONS = [2024, 2025]

# Cache TTL (seconds)
TTL_FINISHED = None  # permanent
TTL_LIVE = 60
TTL_ONGOING_SEASON_LIST = 6 * 3600

# Analysis default
DEFAULT_CHECK_MINUTE = 80
