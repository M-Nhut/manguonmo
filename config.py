import os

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


class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'tin-hoc-11-ung-dung-secret-key-2026'
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or \
        f"sqlite:///{os.path.join(BASE_DIR, 'elearning_tin11.sqlite3')}"
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Upload configuration
    UPLOAD_FOLDER = os.path.join(BASE_DIR, 'uploads')
    MAX_CONTENT_LENGTH = 200 * 1024 * 1024  # 200 MB max upload size (supports video lectures)
    ALLOWED_EXTENSIONS = {'pdf', 'docx', 'pptx', 'ppt', 'mp4', 'webm', 'ogg', 'mov'}

    # BiT-11 AI Chatbot — Google Gemini API configuration
    GEMINI_API_KEY = os.environ.get('GEMINI_API_KEY', '').strip()
    GEMINI_MODEL = os.environ.get('GEMINI_MODEL', 'gemini-3.5-flash').strip() or 'gemini-3.5-flash'
    GEMINI_FALLBACK_MODEL = 'gemini-2.5-flash'
