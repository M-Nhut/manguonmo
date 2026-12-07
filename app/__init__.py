import gzip
import os
import traceback
from flask import Flask, request, url_for
from flask_login import LoginManager
from werkzeug.middleware.proxy_fix import ProxyFix
from config import Config
from app.models import db, User
from app.utils import (
    format_file_size, get_poster_image,
    render_video_embed, format_lesson_sections
)

login_manager = LoginManager()
login_manager.login_view = 'auth.login'
login_manager.login_message = 'Vui lòng đăng nhập để truy cập trang này.'
login_manager.login_message_category = 'warning'

@login_manager.user_loader
def load_user(user_id):
    try:
        return db.session.get(User, int(user_id))
    except (TypeError, ValueError):
        return None

def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    # Trust reverse proxy headers (Render / Nginx / Cloudflare) for HTTPS URLs & client IP
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)

    # Browser caching for static assets (CSS, JS, images) to eliminate slow reloads
    if not app.config.get('TESTING'):
        app.config.setdefault('SEND_FILE_MAX_AGE_DEFAULT', 86400)

    # Lightweight Gzip compression for HTML/JSON/CSS/JS responses > 1KB
    @app.after_request
    def compress_response(response):
        if (
            response.direct_passthrough
            or response.status_code < 200
            or response.status_code >= 300
            or 'Content-Encoding' in response.headers
            or 'gzip' not in (request.headers.get('Accept-Encoding') or '').lower()
        ):
            return response
        ct = (response.content_type or '').lower()
        if not any(t in ct for t in ('text/', 'application/json', 'application/javascript', 'image/svg+xml')):
            return response
        data = response.get_data()
        if len(data) < 1024:
            return response
        compressed = gzip.compress(data, compresslevel=5)
        if len(compressed) < len(data):
            response.set_data(compressed)
            response.headers['Content-Encoding'] = 'gzip'
            response.headers['Content-Length'] = len(compressed)
            response.vary.add('Accept-Encoding')
        return response

    @app.errorhandler(500)
    def handle_internal_error(err):
        db.session.rollback()
        app.logger.error("Internal Server Error: %s\n%s", err, traceback.format_exc())
        return (
            "<h1>Đã xảy ra lỗi hệ thống (500)</h1>"
            "<p>Hệ thống đã tự động khôi phục phiên làm việc. Vui lòng <a href='/'>tải lại trang</a>.</p>",
            500,
        )
    
    # Ensure upload directory exists
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    
    # Initialize plugins
    db.init_app(app)
    login_manager.init_app(app)
    
    # Template filters
    @app.template_filter('filesize')
    def filesize_filter(size):
        return format_file_size(size)

    @app.template_filter('poster_img')
    def poster_img_filter(title):
        return get_poster_image(title)

    @app.template_filter('poster_src')
    def poster_src_filter(item):
        if item is None:
            return url_for('static', filename='img/posters/poster_a_os.jpg')
        if isinstance(item, str):
            return url_for('static', filename=get_poster_image(item))
        custom = (getattr(item, 'poster_url', '') or '').strip()
        if custom:
            if custom.startswith('http://') or custom.startswith('https://') or custom.startswith('/'):
                return custom
            return url_for('static', filename=custom)
        title = getattr(item, 'title', '') or ''
        return url_for('static', filename=get_poster_image(title))

    @app.template_filter('video_embed_html')
    def video_embed_html_filter(raw_embed):
        return render_video_embed(raw_embed)

    @app.template_filter('lesson_sections')
    def lesson_sections_filter(content):
        return format_lesson_sections(content)
        
    # Register blueprints
    from app.auth import auth_bp
    from app.routes import main_bp
    
    app.register_blueprint(auth_bp, url_prefix='/auth')
    app.register_blueprint(main_bp)

    # Database schema initialization (PostgreSQL-safe + legacy SQLite column sync)
    if not app.config.get('SKIP_DB_INIT', False):
        with app.app_context():
            try:
                db.create_all()
            except Exception:
                db.session.rollback()

            if db.engine.dialect.name == 'sqlite':
                alter_statements = [
                    "ALTER TABLE questions ADD COLUMN question_type VARCHAR(20) NOT NULL DEFAULT 'mcq'",
                    "ALTER TABLE courses ADD COLUMN poster_url VARCHAR(500) NOT NULL DEFAULT ''",
                    "ALTER TABLE lessons ADD COLUMN poster_url VARCHAR(500) NOT NULL DEFAULT ''",
                    "ALTER TABLE lessons ADD COLUMN video_embed TEXT NOT NULL DEFAULT ''",
                    "ALTER TABLE exams ADD COLUMN access_code VARCHAR(32) NOT NULL DEFAULT ''",
                    "ALTER TABLE exams ADD COLUMN shuffle_questions BOOLEAN NOT NULL DEFAULT 1",
                ]
                for stmt in alter_statements:
                    try:
                        db.session.execute(db.text(stmt))
                        db.session.commit()
                    except Exception:
                        db.session.rollback()
    
    return app
