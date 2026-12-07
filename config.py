import os
from urllib.parse import urlparse, parse_qsl, urlencode, urlunparse

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


def _load_local_dotenv(env_path):
    """Lightweight .env loader (does not overwrite existing environment variables)."""
    if not os.path.isfile(env_path):
        return
    try:
        with open(env_path, 'r', encoding='utf-8') as f:
            for raw_line in f:
                line = raw_line.strip()
                if not line or line.startswith('#') or '=' not in line:
                    continue
                key, value = line.split('=', 1)
                key = key.strip()
                value = value.strip().strip('"').strip("'")
                if key and key not in os.environ:
                    os.environ[key] = value
    except OSError:
        pass


_load_local_dotenv(os.path.join(BASE_DIR, '.env'))


def _normalize_database_url(raw_url):
    """Normalize DATABASE_URL for SQLAlchemy 2.0 + psycopg2 + Supabase PostgreSQL."""
    url = (raw_url or '').strip()
    if not url:
        return f"sqlite:///{os.path.join(BASE_DIR, 'elearning_tin11.sqlite3')}"

    # Normalize any PostgreSQL scheme (postgres://, postgresql://, postgresql+psycopg://, etc.)
    # to postgresql+psycopg2:// so psycopg2-binary handles both Session & Transaction Pooler cleanly.
    if url.startswith(('postgres://', 'postgresql://', 'postgres+', 'postgresql+')):
        scheme_end = url.find('://')
        if scheme_end != -1:
            url = 'postgresql+psycopg2://' + url[scheme_end + 3:]

        parsed = urlparse(url)
        host = (parsed.hostname or '').lower()
        query_params = dict(parse_qsl(parsed.query, keep_blank_values=True))
        # Strip Prisma/ORM-specific query params unsupported by libpq/psycopg2
        for unsupported_key in ('pgbouncer', 'connection_limit', 'schema'):
            query_params.pop(unsupported_key, None)
        # Supabase and hosted PostgreSQL instances require SSL connections
        if host not in ('localhost', '127.0.0.1', '::1') and 'sslmode' not in query_params:
            query_params['sslmode'] = 'require'
        url = urlunparse(parsed._replace(query=urlencode(query_params)))

    return url


def _build_engine_options(db_uri):
    """Return pool options tuned for Supabase PgBouncer / PostgreSQL."""
    if db_uri.startswith('postgresql'):
        return {
            'pool_pre_ping': True,
            'pool_recycle': 300,
            'pool_size': int(os.environ.get('DB_POOL_SIZE', 5)),
            'max_overflow': int(os.environ.get('DB_MAX_OVERFLOW', 5)),
        }
    return {}


_DATABASE_URI = _normalize_database_url(os.environ.get('DATABASE_URL'))
_IS_RENDER = bool(os.environ.get('RENDER'))


class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'tin-hoc-11-ung-dung-secret-key-2026'
    SQLALCHEMY_DATABASE_URI = _DATABASE_URI
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = _build_engine_options(_DATABASE_URI)

    # Cookie security (auto-enabled on Render HTTPS)
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    SESSION_COOKIE_SECURE = _IS_RENDER or (
        os.environ.get('SESSION_COOKIE_SECURE', '').strip().lower() == 'true'
    )

    # Upload configuration (can point to a Render persistent disk via UPLOAD_FOLDER)
    UPLOAD_FOLDER = os.environ.get('UPLOAD_FOLDER') or os.path.join(BASE_DIR, 'uploads')
    MAX_CONTENT_LENGTH = 200 * 1024 * 1024  # 200 MB max upload size (supports video lectures)
    ALLOWED_EXTENSIONS = {'pdf', 'docx', 'pptx', 'ppt', 'mp4', 'webm', 'ogg', 'mov'}

    # BiT-11 AI Chatbot — Google Gemini API configuration
    GEMINI_API_KEY = os.environ.get('GEMINI_API_KEY', '').strip()
    GEMINI_MODEL = os.environ.get('GEMINI_MODEL', 'gemini-3.5-flash').strip() or 'gemini-3.5-flash'
    GEMINI_FALLBACK_MODEL = 'gemini-2.5-flash'
