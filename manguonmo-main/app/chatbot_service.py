"""
BiT-11 AI Chatbot Service — Tin Học 11 (Ứng Dụng)
- Powered by Google Gemini API (default: gemini-3.5-flash, fallback: gemini-2.5-flash)
- Read-only, role-scoped live SQLite querying (pending exams, scores, classes, weekly Arena rank)
- Grounded knowledge extraction from 7 Courses / 31 SGK Lessons, Materials & Question Bank
- Adaptive Learner Profile personalization
- Strict Anti-Cheat block when a student has an active `in_progress` exam submission
"""

from collections import deque
from datetime import datetime, timezone
import json
import re
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

from flask import current_app
from sqlalchemy import func

from app.models import (
    Classroom,
    Course,
    Exam,
    ExamSubmission,
    GameScore,
    Lesson,
    Material,
    ProctoringLog,
    User,
    db,
)
from app.utils import SYSTEM_QUESTION_BANK

SQL_QUICK_EXAMPLES = [
    {'scenario': 'Lọc học sinh có điểm Tin học >= 8.0', 'cmd': 'SELECT ho_ten, diem FROM hoc_sinh WHERE diem >= 8.0 ORDER BY diem DESC;'},
    {'scenario': 'Kết nối bảng học sinh và lớp bằng khóa ngoại', 'cmd': 'SELECT hs.ho_ten, l.ten_lop FROM hoc_sinh hs INNER JOIN lop l ON hs.ma_lop = l.ma_lop;'},
]

# Sliding-window rate limit: max 20 messages per 60 seconds per client key
_RATE_BUCKETS = {}
RATE_LIMIT_MAX = 20
RATE_LIMIT_WINDOW_SEC = 60

SITE_FEATURES_GUIDE = [
    {
        'key': 'lessons',
        'title': 'Mục Bài Học SGK (7 Chủ đề • 31 Bài)',
        'url': '/lessons',
        'keywords': ['bai hoc', 'sgk', 'chu de', 'ly thuyet', 'poster', 'video', 'hoc o dau'],
        'guide': 'Vào mục **Bài học SGK** (`/lessons`), chọn 1 trong 7 Chủ đề trọng tâm để mở danh sách bài học dạng thẻ Poster 16:9, xem video bài giảng YouTube và tải tài liệu đính kèm.',
    },
    {
        'key': 'practice',
        'title': 'Góc Ôn Luyện (Sinh đề 30 câu chuẩn)',
        'url': '/practice',
        'keywords': ['on luyen', 'sinh de', '30 cau', 'trac nghiem', 'dung sai', 'luyen de'],
        'guide': 'Vào **Ôn luyện đề 30 câu** (`/practice`), chọn chủ đề muốn ôn (hoặc Tổng hợp) để hệ thống tự sinh đề chuẩn gồm **24 câu MCQ (6đ) + 6 câu Đúng/Sai 4 ý (4đ)** kèm chấm điểm & giải thích ngay.',
    },
    {
        'key': 'arena',
        'title': 'Đấu Trường & BXH Tuần (4 Chế độ)',
        'url': '/arena',
        'keywords': ['dau truong', 'arena', 'bxh', 'bang xep hang', 'game', 'tro choi', 'shop', 'tuong', 'chien co', 'sql lab'],
        'guide': 'Vào **Đấu trường & BXH** (`/arena`) để thi đấu 4 chế độ học tập: *Vượt Ải 2D*, *Chiến Cơ 1945*, *Tia Chớp 60s*, và *Phòng Lab SQL*. Trong trận có nút **Gợi ý SGK (50/50)**, phím `[Q]` dừng đọc câu hỏi, `[F]` phóng to và **Cửa hàng Tướng & Chiến cơ** đổi bằng Vàng kiếm được.',
    },
    {
        'key': 'exams',
        'title': 'Kiểm Tra & Phòng Thi Anti-Cheat',
        'url': '/exams',
        'keywords': ['kiem tra', 'phong thi', 'de thi', 'anti cheat', 'chong gian lan', 'pin', 'vi pham', 'chua lam'],
        'guide': 'Vào **Kiểm tra & Phòng thi** (`/exams`) để xem danh sách đề đang mở, nhập mã PIN (nếu giáo viên đặt) và làm bài. Phòng thi bảo vệ bằng **7 cảm biến Anti-Cheat** (toàn màn hình, chuyển tab, rời cửa sổ, chia đôi màn hình...).',
    },
    {
        'key': 'materials',
        'title': 'Kho Tài Liệu Số (DOCX / PDF / PPTX / Video)',
        'url': '/materials',
        'keywords': ['tai lieu', 'pdf', 'docx', 'word', 'pptx', 'slide', 'powerpoint'],
        'guide': 'Vào **Kho tài liệu** (`/materials`) để lọc và xem trực tiếp tài liệu Word, PDF, Slide PowerPoint và Video bài giảng ngay trên trình duyệt.',
    },
    {
        'key': 'ai_advisor',
        'title': 'AI Tư Vấn Lộ Trình Học Tập',
        'url': '/ai-advisor',
        'keywords': ['lo trinh', 'ke hoach hoc', 'tu van', 'on thi', 'muc tieu'],
        'guide': 'Vào **AI Lộ trình học** (`/ai-advisor`), chọn mục tiêu điểm số, chủ đề cần cải thiện và quỹ thời gian mỗi ngày để nhận lộ trình 4 giai đoạn chi tiết.',
    },
    {
        'key': 'join_class',
        'title': 'Tham Gia Lớp Học Bằng Mã',
        'url': '/student/dashboard',
        'keywords': ['ma lop', 'tham gia lop', 'vao lop', 'tin11-a1', 'lop hoc'],
        'guide': 'Tại trang **Tổng quan** (`/student/dashboard`), nhập mã lớp do giáo viên cung cấp (ví dụ lớp mẫu `TIN11-A1`) vào ô góc trên phải rồi bấm **+ Tham gia lớp**.',
    },
    {
        'key': 'forum',
        'title': 'Diễn Đàn Hỏi Bài (Kiểu Facebook & Đánh giá 5★)',
        'url': '/forum',
        'keywords': ['dien dan', 'forum', 'hoi bai', 'dang bai', 'binh luan', 'danh gia sao', '5 sao', 'up anh'],
        'guide': 'Vào **Diễn đàn hỏi bài** (`/forum`) để đăng câu hỏi bài tập kèm ảnh chụp màn hình, xem phản hồi của bạn bè/giáo viên, thả thích, chọn *Lời giải chuẩn* và **đánh giá câu trả lời theo biểu đồ cột 5★**.',
    },
    {
        'key': 'teacher_tools',
        'title': 'Công Cụ Giáo Viên & Quản Trị',
        'url': '/teacher/dashboard',
        'keywords': ['tao lop', 'tao de', 'xuat excel', 'csv', 'import', 'cho thi lai', 'bien tap', 'quan tri'],
        'guide': 'Giáo viên vào **Tổng quan** (`/teacher/dashboard`) để tạo lớp mới, vào chi tiết lớp để tạo đề thi có mã PIN/đảo đề, nhập câu hỏi từ Word/CSV hoặc ngân hàng 30 câu, xem nhật ký Anti-Cheat và xuất bảng điểm Excel 1 chạm.',
    },
]


def normalize_vi(text):
    """Strip Vietnamese diacritics and lowercase for fast fuzzy matching."""
    if not text:
        return ''
    s = unicodedata.normalize('NFD', str(text))
    s = ''.join(ch for ch in s if unicodedata.category(ch) != 'Mn')
    s = s.replace('đ', 'd').replace('Đ', 'D')
    return re.sub(r'\s+', ' ', s.lower()).strip()


def _tokenize_vi(text):
    norm = normalize_vi(text)
    stop = {
        'la', 'gi', 'cua', 'cho', 'toi', 'minh', 'em', 'ban', 've', 'co', 'khong',
        'nao', 'nhu', 'the', 'va', 'hay', 'de', 'trong', 'o', 'dau', 'lam', 'sao',
        'giup', 'voi', 'duoc', 'mot', 'cac', 'nhung', 'nay', 'do', 'tai', 'tu',
    }
    tokens = [t for t in re.findall(r'[a-z0-9_]+', norm) if len(t) >= 2 and t not in stop]
    return tokens


def check_rate_limit(client_key):
    now = time.time()
    bucket = _RATE_BUCKETS.setdefault(client_key, deque())
    while bucket and (now - bucket[0]) > RATE_LIMIT_WINDOW_SEC:
        bucket.popleft()
    if len(bucket) >= RATE_LIMIT_MAX:
        return False
    bucket.append(now)
    return True


def has_active_exam_submission(user):
    """Return active in-progress ExamSubmission if user is currently taking a proctored exam."""
    if not user or not getattr(user, 'is_authenticated', False):
        return None
    if getattr(user, 'is_teacher', False) or getattr(user, 'is_admin', False):
        return None
    return ExamSubmission.query.filter_by(student_id=user.id, status='in_progress').first()


def _current_week_key():
    iso = datetime.now(timezone.utc).isocalendar()
    return f'{iso[0]}-W{iso[1]:02d}'


def build_user_db_context(user):
    """
    Strictly read-only, role-scoped live SQLite summary + Adaptive Learner Profile.
    Never exposes password hashes, emails, or exam answer keys.
    """
    if not user or not getattr(user, 'is_authenticated', False):
        course_count = Course.query.count()
        lesson_count = Lesson.query.count()
        return {
            'role': 'guest',
            'display_name': 'Bạn',
            'tier': 'Khách trải nghiệm',
            'pedagogical_style': 'Thân thiện, súc tích, giới thiệu rõ giá trị học tập của Tin Học 11 và hướng dẫn đăng ký miễn phí hoặc dùng tài khoản trải nghiệm nhanh (hs.nam / gv.huong / admin).',
            'pending_exams': [],
            'summary_text': (
                f'Người dùng hiện CHƯA ĐĂNG NHẬP (Khách). '
                f'Hệ thống hiện có {course_count} chủ đề công khai và {lesson_count} bài học SGK Tin học 11. '
                f'Có lớp mẫu TIN11-A1 và 3 tài khoản dùng thử 1-click trên trang chủ (hs.nam, gv.huong, admin).'
            ),
            'quick_chips': [
                'Web này có những tính năng gì?',
                'Giải thích Khóa chính & Khóa ngoại',
                'Cú pháp SELECT WHERE trong SQL?',
                'Cách dùng thử nhanh tài khoản?',
            ],
            'greeting': 'Xin chào! Mình là **BiT-11**, trợ lý AI Tin Học 11. Bạn muốn hỏi kiến thức SGK, thực hành SQL hay tìm hiểu các tính năng của web?',
        }

    # Authenticated user
    name = user.full_name or user.username

    if user.is_admin:
        total_users = User.query.count()
        total_teachers = User.query.filter_by(role='teacher').count()
        total_students = User.query.filter_by(role='student').count()
        total_classes = Classroom.query.count()
        total_exams = Exam.query.count()
        total_subs = ExamSubmission.query.count()
        total_violations = ProctoringLog.query.count()
        return {
            'role': 'admin',
            'display_name': name,
            'tier': 'Quản trị hệ thống',
            'pedagogical_style': 'Chuyên nghiệp, trực diện, tập trung vào vận hành hệ thống, quản lý nội dung SGK, an ninh phòng thi Anti-Cheat và thống kê.',
            'pending_exams': [],
            'summary_text': (
                f'Người dùng: {name} (Vai trò: Quản trị viên). '
                f'Thống kê DB trực tiếp: {total_users} tài khoản ({total_teachers} GV, {total_students} HS), '
                f'{total_classes} lớp học, {total_exams} đề thi, {total_subs} lượt nộp bài, {total_violations} bản ghi giám sát Anti-Cheat.'
            ),
            'quick_chips': [
                'Thống kê tổng quan hệ thống hiện tại',
                'Cách biên tập bài học & nhúng Video?',
                'Xem nhật ký vi phạm Anti-Cheat ở đâu?',
                'Hướng dẫn các tính năng quản trị',
            ],
            'greeting': f'Xin chào Quản trị viên **{name}**! Mình là **BiT-11** — sẵn sàng tra cứu thống kê hệ thống, nội dung SGK và hướng dẫn quản trị.',
        }

    if user.is_teacher:
        taught = user.classrooms_taught.all()
        class_ids = [c.id for c in taught]
        exams = Exam.query.filter(Exam.classroom_id.in_(class_ids)).all() if class_ids else []
        exam_ids = [e.id for e in exams]
        sub_count = ExamSubmission.query.filter(ExamSubmission.exam_id.in_(exam_ids)).count() if exam_ids else 0
        viol_count = (
            ProctoringLog.query.join(ExamSubmission, ProctoringLog.submission_id == ExamSubmission.id)
            .filter(ExamSubmission.exam_id.in_(exam_ids))
            .count()
            if exam_ids else 0
        )
        cls_desc = ', '.join(f'{c.name} (mã: {c.code}, {c.students.count()} HS)' for c in taught[:6]) or 'Chưa tạo lớp nào'
        return {
            'role': 'teacher',
            'display_name': name,
            'tier': 'Giáo viên',
            'pedagogical_style': 'Chuyên nghiệp, thực tế, hỗ trợ nhanh về tổ chức lớp học, tạo đề thi chuẩn GDPT 2018, import Word/CSV, Anti-Cheat và xuất Excel.',
            'pending_exams': [],
            'summary_text': (
                f'Người dùng: {name} (Vai trò: Giáo viên). '
                f'Lớp đang phụ trách ({len(taught)}): {cls_desc}. '
                f'Tổng số đề thi đã tạo: {len(exams)}, tổng lượt nộp bài: {sub_count}, cảnh báo Anti-Cheat: {viol_count}.'
            ),
            'quick_chips': [
                'Lớp của tôi hiện có bao nhiêu học sinh?',
                'Cách tạo đề thi có mã PIN & đảo đề?',
                'Hướng dẫn import câu hỏi từ Word/CSV',
                'Cách xuất bảng điểm Excel?',
            ],
            'greeting': f'Chào thầy/cô **{name}**! Mình là **BiT-11**, sẵn sàng hỗ trợ tra cứu lớp học, tạo đề thi, chấm điểm và nội dung giảng dạy Tin Học 11.',
        }

    # Student — full live DB stats + Adaptive Learner Profile
    enrolled = list(user.enrolled_classes)
    enrolled_ids = [c.id for c in enrolled]
    public_cls = Classroom.query.filter(
        (Classroom.code == 'TIN11-PUBLIC') | (Classroom.name.ilike('%Kho Học Liệu Chung%'))
    ).first()
    visible_class_ids = list(enrolled_ids)
    if public_cls and public_cls.id not in visible_class_ids:
        visible_class_ids.append(public_cls.id)

    all_subs = user.submissions.order_by(ExamSubmission.started_at.desc()).all()
    done_subs = [s for s in all_subs if s.status != 'in_progress']
    submitted_exam_ids = {s.exam_id for s in done_subs}

    available_exams = (
        Exam.query.filter(Exam.classroom_id.in_(visible_class_ids), Exam.is_published.is_(True))
        .order_by(Exam.created_at.desc())
        .all()
        if visible_class_ids else []
    )
    pending_exams = [ex for ex in available_exams if ex.id not in submitted_exam_ids]

    # Average score normalized to scale of 10
    ratios = []
    for s in done_subs:
        if s.total_points and s.total_points > 0:
            ratios.append(round((s.score / s.total_points) * 10.0, 2))
    avg_10 = round(sum(ratios) / len(ratios), 2) if ratios else 0.0

    # Weekly Arena rank & XP
    wk = _current_week_key()
    my_wk_xp = (
        db.session.query(func.coalesce(func.sum(GameScore.xp_earned), 0))
        .filter_by(user_id=user.id, week_key=wk)
        .scalar()
        or 0
    )
    lb_rows = (
        db.session.query(GameScore.user_id, func.sum(GameScore.xp_earned).label('xp'))
        .filter_by(week_key=wk)
        .group_by(GameScore.user_id)
        .order_by(func.sum(GameScore.xp_earned).desc())
        .all()
    )
    my_rank = None
    top3_names = []
    for idx, row in enumerate(lb_rows, 1):
        if row.user_id == user.id:
            my_rank = idx
        if idx <= 3:
            u_obj = db.session.get(User, row.user_id)
            if u_obj:
                top3_names.append(f'#{idx} {u_obj.full_name} ({int(row.xp)} XP)')

    # Adaptive Learner Tier
    if not done_subs:
        tier = 'Mới bắt đầu'
        pedagogical_style = (
            'Khích lệ, dễ hiểu, giải thích từng bước từ khái niệm cơ bản với ví dụ đời sống, '
            'gợi ý học sinh đọc bài SGK nền tảng và làm thử Góc Ôn Luyện hoặc Đấu Trường.'
        )
    elif avg_10 < 6.5:
        tier = 'Cần củng cố nền tảng'
        pedagogical_style = (
            'Chậm rãi, chia nhỏ kiến thức thành từng bước dễ nhớ, tránh thuật ngữ quá hàn lâm, '
            'luôn gắn kèm link bài học SGK để ôn lại gốc rễ trước khi làm đề.'
        )
    elif avg_10 < 8.5:
        tier = 'Trung bình – Khá'
        pedagogical_style = (
            'Rõ ràng, cân bằng giữa lý thuyết và thực hành, chỉ ra các lỗi dễ mất điểm trong đề 24 MCQ + 6 Đúng/Sai và bài tập SQL.'
        )
    else:
        tier = 'Khá – Giỏi (Săn điểm 9–10)'
        pedagogical_style = (
            'Súc tích, nâng cao tư duy phân tích, nhấn mạnh mẹo tránh bẫy câu Đúng/Sai 4 ý, '
            'tối ưu truy vấn SQL nâng cao (JOIN, GROUP BY, ORDER BY) và thử thách leo Top BXH Đấu Trường.'
        )

    pending_lines = [
        {
            'id': ex.id,
            'title': ex.title,
            'classroom': ex.classroom.name if ex.classroom else 'Chung',
            'duration': ex.duration_minutes,
            'has_pin': bool(ex.access_code),
            'url': f'/exams/{ex.id}/take',
        }
        for ex in pending_exams[:6]
    ]
    recent_lines = [
        f'{s.exam.title if s.exam else "Đề #" + str(s.exam_id)}: {round(s.score, 2)}/{round(s.total_points, 2)}'
        for s in done_subs[:4]
    ]
    cls_str = ', '.join(f'{c.name} (mã {c.code})' for c in enrolled) or 'Chưa tham gia lớp riêng nào (đang dùng Kho Học Liệu Chung)'
    pending_str = (
        '; '.join(f'"{p["title"]}" ({p["classroom"]}, {p["duration"]} phút)' for p in pending_lines)
        if pending_lines else 'Không còn đề kiểm tra nào chưa làm.'
    )

    summary_text = (
        f'Học sinh: {name} | Nhóm năng lực: {tier} | Điểm TB hệ 10: {avg_10}/10 ({len(done_subs)} bài đã nộp).\n'
        f'Lớp đang tham gia: {cls_str}.\n'
        f'Bài kiểm tra CHƯA LÀM ({len(pending_exams)} đề): {pending_str}.\n'
        f'Điểm các bài gần nhất: {", ".join(recent_lines) if recent_lines else "Chưa có bài nộp"}.\n'
        f'Đấu trường tuần {wk}: {int(my_wk_xp)} XP'
        f'{f" (Hạng #{my_rank})" if my_rank else " (Chưa xếp hạng)"}. '
        f'Top BXH tuần: {", ".join(top3_names) if top3_names else "Chưa có dữ liệu"}.'
    )

    chips = []
    if pending_exams:
        chips.append(f'Tôi còn {len(pending_exams)} bài kiểm tra nào chưa làm?')
    else:
        chips.append('Hôm nay mình nên ôn chủ đề nào?')
    chips.append('Phân tích kết quả & gợi ý lộ trình cho tôi')
    chips.append('Giải thích SELECT WHERE và JOIN trong SQL')
    chips.append('Hướng dẫn dùng Đấu Trường & Ôn luyện')

    if pending_exams:
        greeting = (
            f'Chào **{name}**! Mình là **BiT-11** — trợ lý học tập của bạn. '
            f'Hiện bạn còn **{len(pending_exams)} bài kiểm tra chưa làm**'
            f'{f" • Điểm TB: **{avg_10}/10**" if done_subs else ""}. Bạn cần mình hỗ trợ gì nào?'
        )
    else:
        greeting = (
            f'Chào **{name}**! Mình là **BiT-11** — trợ lý AI Tin Học 11'
            f'{f" (Điểm TB hiện tại: **{avg_10}/10**)" if done_subs else ""}. '
            f'Hỏi mình bất kỳ bài học SGK, câu lệnh SQL hay tính năng nào trên web nhé!'
        )

    return {
        'role': 'student',
        'display_name': name,
        'tier': tier,
        'avg_10': avg_10,
        'pending_exams': pending_lines,
        'recent_scores': recent_lines,
        'enrolled_classes': [{'name': c.name, 'code': c.code} for c in enrolled],
        'weekly_xp': int(my_wk_xp),
        'weekly_rank': my_rank,
        'top3': top3_names,
        'pedagogical_style': pedagogical_style,
        'summary_text': summary_text,
        'quick_chips': chips[:4],
        'greeting': greeting,
    }


def extract_site_knowledge(message, current_path=''):
    """
    Extract grounded snippets & clickable links directly from the website's SQLite DB
    (current page lesson/course, matching lessons, materials, question bank, SQL lab, and feature map).
    """
    tokens = _tokenize_vi(message)
    norm_msg = normalize_vi(message)
    snippets = []
    links = []
    seen_urls = set()

    def _add_link(title, subtitle, url, kind='lesson'):
        if url in seen_urls or len(links) >= 4:
            return
        seen_urls.add(url)
        links.append({'title': title, 'subtitle': subtitle, 'url': url, 'kind': kind})

    # 1. Current page awareness (/lessons/<id> or /courses/<id>)
    m_lesson = re.search(r'/lessons/(\d+)', current_path or '')
    if m_lesson:
        cur_lesson = db.session.get(Lesson, int(m_lesson.group(1)))
        if cur_lesson:
            excerpt = re.sub(r'\s+', ' ', (cur_lesson.content or '')).strip()[:450]
            snippets.append(f'[BÀI HỌC ĐANG MỞ] {cur_lesson.title}: {excerpt}')
            _add_link(cur_lesson.title, 'Bài học bạn đang xem', f'/lessons/{cur_lesson.id}', 'lesson')

    m_course = re.search(r'/courses/(\d+)', current_path or '')
    if m_course:
        cur_course = db.session.get(Course, int(m_course.group(1)))
        if cur_course:
            lesson_titles = ', '.join(l.title for l in cur_course.lessons.order_by(Lesson.order_index).limit(8))
            snippets.append(f'[CHỦ ĐỀ ĐANG MỞ] {cur_course.title}: {cur_course.description}. Các bài: {lesson_titles}')
            _add_link(cur_course.title, 'Chủ đề bạn đang xem', f'/courses/{cur_course.id}', 'course')

    # 2. Search across all Lessons in SQLite
    lesson_scores = []
    if tokens or re.search(r'bai\s*\d+', norm_msg):
        bai_match = re.search(r'bai\s*(\d+)', norm_msg)
        bai_num = int(bai_match.group(1)) if bai_match else None
        for ls in Lesson.query.order_by(Lesson.order_index).all():
            title_norm = normalize_vi(ls.title)
            body_norm = normalize_vi(ls.content or '')
            score = 0
            if bai_num is not None and (ls.order_index == bai_num or f'bai {bai_num}' in title_norm):
                score += 12
            for tk in tokens:
                if tk in title_norm:
                    score += 4
                elif tk in body_norm:
                    score += 1
            if score > 0:
                lesson_scores.append((score, ls))
        lesson_scores.sort(key=lambda x: x[0], reverse=True)
        for _sc, ls in lesson_scores[:3]:
            course_name = ls.course.title if ls.course else 'Tin học 11'
            excerpt = re.sub(r'\s+', ' ', (ls.content or '')).strip()[:360]
            snippets.append(f'[TRÍCH XUẤT SGK — {ls.title} | {course_name}]: {excerpt}')
            _add_link(ls.title, course_name, f'/lessons/{ls.id}', 'lesson')

    # 3. Search Materials if user asks for files/docs/slides/videos
    if any(k in norm_msg for k in ['tai lieu', 'pdf', 'docx', 'slide', 'pptx', 'video', 'word']):
        mat_matches = []
        for mat in Material.query.limit(40).all():
            m_norm = normalize_vi(f'{mat.title} {mat.file_type}')
            sc = sum(2 for tk in tokens if tk in m_norm)
            if sc > 0 or not tokens:
                mat_matches.append((sc, mat))
        mat_matches.sort(key=lambda x: x[0], reverse=True)
        for _sc, mat in mat_matches[:2]:
            snippets.append(f'[TÀI LIỆU WEB]: {mat.title} (Định dạng: {mat.file_type.upper()})')
            _add_link(mat.title, f'Tài liệu {mat.file_type.upper()}', f'/materials/{mat.id}/view', 'material')

    # 4. Search Question Bank & SQL Challenges for concrete examples
    if tokens:
        q_hits = []
        for q in SYSTEM_QUESTION_BANK:
            q_norm = normalize_vi(f"{q.get('content', '')} {q.get('explanation', '')}")
            sc = sum(2 for tk in tokens if tk in q_norm)
            if sc >= 2:
                q_hits.append((sc, q))
        q_hits.sort(key=lambda x: x[0], reverse=True)
        for _sc, q in q_hits[:2]:
            snippets.append(
                f"[CÂU HỎI ÔN TẬP MẪU]: {q.get('content')} | Giải thích: {q.get('explanation', '')}"
            )

        if any(k in norm_msg for k in ['sql', 'select', 'where', 'join', 'order', 'group', 'truy van', 'bang']):
            for ch in SQL_QUICK_EXAMPLES:
                snippets.append(f"[VÍ DỤ SQL LAB]: {ch['scenario']} -> `{ch['cmd']}`")

    # 5. Match Website Features Guide
    matched_features = []
    for feat in SITE_FEATURES_GUIDE:
        if any(kw in norm_msg for kw in feat['keywords']):
            matched_features.append(feat)
            snippets.append(f"[HƯỚNG DẪN TÍNH NĂNG — {feat['title']}]: {feat['guide']}")
            _add_link(feat['title'], 'Mở tính năng trên web', feat['url'], 'feature')

    return {
        'snippets': snippets[:8],
        'links': links,
        'matched_features': matched_features,
        'matched_lessons': [ls for _s, ls in lesson_scores[:3]],
    }


def _call_gemini_rest(api_key, model_name, system_instruction, history, user_message):
    """Call Google Gemini REST generateContent endpoint using Python stdlib urllib."""
    endpoint = (
        f'https://generativelanguage.googleapis.com/v1beta/models/'
        f'{urllib.parse.quote(model_name, safe="")}:generateContent'
        f'?key={urllib.parse.quote(api_key, safe="")}'
    )

    contents = []
    for item in (history or [])[-8:]:
        role = 'model' if item.get('role') in ('assistant', 'model', 'bot') else 'user'
        text = str(item.get('text') or '').strip()
        if text:
            contents.append({'role': role, 'parts': [{'text': text[:900]}]})
    contents.append({'role': 'user', 'parts': [{'text': user_message}]})

    payload = {
        'systemInstruction': {'parts': [{'text': system_instruction}]},
        'contents': contents,
        'generationConfig': {
            'temperature': 0.55,
            'maxOutputTokens': 768,
            'topP': 0.9,
        },
    }

    req = urllib.request.Request(
        endpoint,
        data=json.dumps(payload).encode('utf-8'),
        headers={'Content-Type': 'application/json'},
        method='POST',
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        raw = json.loads(resp.read().decode('utf-8'))

    candidates = raw.get('candidates') or []
    if not candidates:
        raise ValueError('Gemini returned no candidates')
    parts = (candidates[0].get('content') or {}).get('parts') or []
    text_out = ''.join(p.get('text', '') for p in parts if isinstance(p, dict)).strip()
    if not text_out:
        raise ValueError('Gemini returned empty text')
    return text_out


def build_local_fallback_reply(message, user_ctx, site_ctx):
    """High-utility grounded fallback when GEMINI_API_KEY is unset or Gemini API is unreachable."""
    norm = normalize_vi(message)
    links = list(site_ctx['links'])

    # 1. Pending exams / scores / personal progress query from live DB
    if any(k in norm for k in ['chua lam', 'kiem tra', 'de thi', 'bai thi']):
        if user_ctx['role'] == 'student':
            pending = user_ctx.get('pending_exams') or []
            if pending:
                lines = [
                    f"- **{p['title']}** ({p['classroom']} • {p['duration']} phút{' • Có mã PIN' if p['has_pin'] else ''})"
                    for p in pending
                ]
                for p in pending[:3]:
                    if not any(l['url'] == p['url'] for l in links):
                        links.insert(0, {'title': p['title'], 'subtitle': f"{p['classroom']} • {p['duration']} phút", 'url': p['url'], 'kind': 'exam'})
                return (
                    f"Chào **{user_ctx['display_name']}**, hiện bạn còn **{len(pending)} bài kiểm tra chưa làm**:\n"
                    + '\n'.join(lines)
                    + '\n\nBạn có thể bấm trực tiếp vào thẻ đề bên dưới để vào làm bài ngay!'
                ), links[:4]
            return (
                f"Tuyệt vời **{user_ctx['display_name']}**! Bạn đã hoàn thành toàn bộ bài kiểm tra đang mở. "
                f"Bạn có thể sang **Góc Ôn Luyện** hoặc **Đấu Trường** để nâng cao điểm số nhé."
            ), links[:4]

    if any(k in norm for k in ['diem', 'lo trinh', 'ket qua', 'nang luc', 'tien do', 'phan tich', 'xep hang', 'hang', 'bxh']):
        if user_ctx['role'] == 'student':
            return (
                f"**Hồ sơ học tập của {user_ctx['display_name']}:**\n"
                f"- Nhóm năng lực: **{user_ctx['tier']}**\n"
                f"- Điểm trung bình hệ 10: **{user_ctx['avg_10']}/10**\n"
                f"- Bài kiểm tra chưa làm: **{len(user_ctx.get('pending_exams', []))} đề**\n"
                f"- Đấu trường tuần này: **{user_ctx.get('weekly_xp', 0)} XP**"
                + (f" (Hạng **#{user_ctx['weekly_rank']}**)" if user_ctx.get('weekly_rank') else '')
                + f"\n\n**Gợi ý cá nhân hóa:** {user_ctx['pedagogical_style']}"
            ), links[:4]
        return f"**Thông tin hệ thống hiện tại:**\n{user_ctx['summary_text']}", links[:4]

    if any(k in norm for k in ['lop', 'thong ke', 'bao nhieu hoc sinh']) and user_ctx['role'] in ('teacher', 'admin', 'student'):
        return f"**Thông tin lớp học & hệ thống từ CSDL:**\n{user_ctx['summary_text']}", links[:4]

    # 2. Website feature guide match
    if site_ctx['matched_features']:
        feat_lines = [f"- **{f['title']}:** {f['guide']}" for f in site_ctx['matched_features'][:3]]
        return 'Mình hướng dẫn bạn cách sử dụng tính năng trên web:\n' + '\n'.join(feat_lines), links[:4]

    # 3. Extracted SGK lesson knowledge
    if site_ctx['matched_lessons']:
        ls = site_ctx['matched_lessons'][0]
        excerpt = re.sub(r'\s+', ' ', (ls.content or '')).strip()[:360]
        return (
            f"Theo nội dung trích xuất từ **{ls.title}** trên hệ thống:\n\n"
            f"{excerpt}...\n\n"
            f"Bạn có thể bấm thẻ bài học bên dưới để đọc đầy đủ Poster, tài liệu & video nhé!"
        ), links[:4]

    # 4. General overview
    return (
        f"Mình là **BiT-11** — trợ lý học tập Tin Học 11! Hiện mình có thể giúp bạn:\n"
        f"- **Tra cứu kiến thức 31 bài SGK** (Hệ điều hành, CSDL, SQL, GIMP...)\n"
        f"- **Kiểm tra dữ liệu thật của bạn** (đề chưa làm, điểm số, hạng Đấu trường)\n"
        f"- **Hướng dẫn mọi tính năng của web** (Ôn luyện 30 câu, Đấu trường 4 game, Phòng thi Anti-Cheat).\n\n"
        f"Bạn hãy thử hỏi cụ thể hơn nhé!"
    ), links[:4]


def process_chat_message(user, message, history=None, current_path='', client_key='anon'):
    """Main entry point for POST /api/chatbot."""
    clean_msg = (message or '').strip()
    if not clean_msg:
        return {'success': False, 'error': 'Vui lòng nhập nội dung câu hỏi.'}, 400
    if len(clean_msg) > 1000:
        return {'success': False, 'error': 'Tin nhắn tối đa 1.000 ký tự.'}, 400

    # 1. Strict Anti-Cheat block if student has an active in-progress exam
    active_sub = has_active_exam_submission(user)
    if active_sub is not None:
        return {
            'success': False,
            'blocked': True,
            'source': 'anticheat',
            'reply': 'Trợ lý BiT-11 tạm khóa vì bạn đang trong phiên làm bài kiểm tra có giám sát Anti-Cheat. Hãy nộp bài trước khi tiếp tục sử dụng nhé!',
            'links': [],
            'suggestions': [],
        }, 403

    # 2. Rate limit
    if not check_rate_limit(client_key):
        return {
            'success': False,
            'error': 'Bạn gửi tin nhắn hơi nhanh — vui lòng đợi vài giây rồi thử lại nhé.',
        }, 429

    # 3. Build role-scoped live DB context + grounded website knowledge extraction
    user_ctx = build_user_db_context(user)
    site_ctx = extract_site_knowledge(clean_msg, current_path=current_path)

    # Inject direct pending exam links if student asks about exams
    norm = normalize_vi(clean_msg)
    links = list(site_ctx['links'])
    if user_ctx['role'] == 'student' and any(k in norm for k in ['kiem tra', 'chua lam', 'de thi', 'bai thi']):
        for p in user_ctx.get('pending_exams', [])[:3]:
            if not any(l['url'] == p['url'] for l in links):
                links.insert(0, {
                    'title': p['title'],
                    'subtitle': f"{p['classroom']} • {p['duration']} phút",
                    'url': p['url'],
                    'kind': 'exam',
                })
    links = links[:4]

    # 4. Try Google Gemini API (gemini-3.5-flash -> fallback gemini-2.5-flash on 404)
    api_key = (current_app.config.get('GEMINI_API_KEY') or '').strip()
    primary_model = (current_app.config.get('GEMINI_MODEL') or 'gemini-3.5-flash').strip()
    fallback_model = (current_app.config.get('GEMINI_FALLBACK_MODEL') or 'gemini-2.5-flash').strip()

    feature_summary = '\n'.join(f"- {f['title']} ({f['url']}): {f['guide']}" for f in SITE_FEATURES_GUIDE)
    extracted_block = '\n'.join(site_ctx['snippets']) if site_ctx['snippets'] else 'Chưa có đoạn trích trực tiếp.'

    system_instruction = (
        "Bạn là **BiT-11**, trợ lý AI chính thức của nền tảng học tập & khảo thí trực tuyến **Tin Học 11 (Ứng dụng — GDPT 2018)**.\n"
        "NHIỆM VỤ:\n"
        "1. Trả lời bằng tiếng Việt tự nhiên, rõ ràng, thân thiện, ngắn gọn (ưu tiên gạch đầu dòng & code block ```sql``` khi nói về SQL).\n"
        "2. Dựa vào **DỮ LIỆU THỰC TẾ TỪ CSDL** và **NỘI DUNG TRÍCH XUẤT TỪ WEBSITE** bên dưới — tuyệt đối không bịa đặt điểm số, tên đề thi hay bài học không có trong dữ liệu.\n"
        "3. Cá nhân hóa cách giải thích theo **Phong cách sư phạm** phù hợp với từng người học.\n"
        "4. Khi người dùng hỏi cách dùng web, hướng dẫn ngắn gọn từng bước theo **Bản đồ tính năng**.\n"
        "5. Không tiết lộ đáp án đề kiểm tra đang thi hoặc thông tin bảo mật hệ thống.\n\n"
        f"=== HỒ SƠ & DỮ LIỆU CSDL THỜI GIAN THỰC ===\n{user_ctx['summary_text']}\n"
        f"Phong cách sư phạm áp dụng: {user_ctx['pedagogical_style']}\n"
        f"Trang người dùng đang xem: {current_path or '/'}\n\n"
        f"=== NỘI DUNG TRÍCH XUẤT TỪ WEBSITE (SGK / TÀI LIỆU / NGÂN HÀNG CÂU HỎI) ===\n{extracted_block}\n\n"
        f"=== BẢN ĐỒ TÍNH NĂNG WEBSITE ===\n{feature_summary}"
    )

    reply_text = None
    source_used = 'local_rag'
    model_used = None

    if api_key:
        models_to_try = [primary_model]
        if fallback_model and fallback_model != primary_model:
            models_to_try.append(fallback_model)
        for m_name in models_to_try:
            try:
                reply_text = _call_gemini_rest(api_key, m_name, system_instruction, history, clean_msg)
                source_used = 'gemini'
                model_used = m_name
                break
            except urllib.error.HTTPError as http_err:
                # Retry fallback model on 404 (model not found); otherwise degrade cleanly
                if http_err.code == 404 and m_name != models_to_try[-1]:
                    continue
                break
            except Exception:
                break

    if not reply_text:
        reply_text, links = build_local_fallback_reply(clean_msg, user_ctx, site_ctx)
        source_used = 'local_rag'

    return {
        'success': True,
        'blocked': False,
        'reply': reply_text,
        'links': links,
        'suggestions': user_ctx['quick_chips'],
        'source': source_used,
        'model': model_used or primary_model,
        'tier': user_ctx['tier'],
    }, 200


def build_bootstrap_payload(user, current_path=''):
    """Initial personalized greeting, learner tier & quick-action chips when opening BiT-11."""
    if has_active_exam_submission(user) is not None:
        return {
            'success': True,
            'blocked': True,
            'greeting': 'Trợ lý BiT-11 tạm khóa trong suốt thời gian làm bài kiểm tra Anti-Cheat.',
            'suggestions': [],
            'tier': 'Đang làm bài thi',
            'gemini_configured': bool((current_app.config.get('GEMINI_API_KEY') or '').strip()),
            'model': current_app.config.get('GEMINI_MODEL', 'gemini-3.5-flash'),
        }

    ctx = build_user_db_context(user)
    suggestions = list(ctx['quick_chips'])
    if re.search(r'/lessons/\d+', current_path or ''):
        suggestions = ['Tóm tắt trọng tâm bài học đang xem'] + suggestions[:3]

    pending_list = ctx.get('pending_exams') or []
    return {
        'success': True,
        'blocked': False,
        'greeting': ctx['greeting'],
        'suggestions': suggestions[:4],
        'tier': ctx['tier'],
        'role': ctx['role'],
        'display_name': ctx.get('display_name', 'Bạn'),
        'pending_exams_count': len(pending_list),
        'pending_exams': pending_list[:3],
        'gemini_configured': bool((current_app.config.get('GEMINI_API_KEY') or '').strip()),
        'model': current_app.config.get('GEMINI_MODEL', 'gemini-3.5-flash'),
    }
