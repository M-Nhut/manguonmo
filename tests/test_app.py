import pytest
from app import create_app, db
from app.models import (
    User, Classroom, Course, Lesson, Exam, Question, ExamSubmission, ProctoringLog, ClassroomJoinRequest
)

class TestConfig:
    TESTING = True
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SECRET_KEY = 'test-secret-key'
    UPLOAD_FOLDER = '/tmp/test_uploads'

@pytest.fixture
def client():
    app = create_app(TestConfig)
    with app.app_context():
        db.create_all()
        # Seed test teacher and student
        teacher = User(username='test_teacher', email='teacher@test.com', full_name='Thầy Test', role='teacher')
        teacher.set_password('pass123')
        student = User(username='test_student', email='student@test.com', full_name='Em Test', role='student')
        student.set_password('pass123')
        db.session.add_all([teacher, student])
        db.session.commit()
        
        yield app.test_client()
        db.session.remove()
        db.drop_all()

def test_user_roles(client):
    teacher = User.query.filter_by(username='test_teacher').first()
    student = User.query.filter_by(username='test_student').first()
    
    assert teacher.is_teacher is True
    assert teacher.is_admin is False
    assert student.is_student is True
    assert student.check_password('pass123') is True
    assert student.check_password('wrongpass') is False

def test_login_logout(client):
    response = client.post('/auth/login', data={
        'login_input': 'test_student',
        'password': 'pass123'
    }, follow_redirects=True)
    assert response.status_code == 200
    assert b'G\xc3\xb3c H\xe1\xbb\x8dc T\xe1\xba\xadp' in response.data  # "Góc Học Tập"

    logout_resp = client.get('/auth/logout', follow_redirects=True)
    assert logout_resp.status_code == 200
    assert b'\xc4\x90\xc4\x83ng Nh\xe1\xba\xadp' in logout_resp.data  # "Đăng Nhập"

def test_classroom_and_exam_flow(client):
    # 1. Login as teacher
    client.post('/auth/login', data={'login_input': 'test_teacher', 'password': 'pass123'})
    
    # 2. Create classroom
    resp = client.post('/classrooms/create', data={
        'name': 'Lớp 11 Tin Học Ứng Dụng',
        'description': 'Mô tả lớp'
    }, follow_redirects=True)
    assert resp.status_code == 200
    
    classroom = Classroom.query.first()
    assert classroom is not None
    assert classroom.name == 'Lớp 11 Tin Học Ứng Dụng'
    
    # 3. Create Exam with Anti-cheating
    client.post(f'/classrooms/{classroom.id}/exams/create', data={
        'title': 'Đề Kiểm Tra Giữa Kỳ',
        'duration_minutes': 15,
        'max_violations': 2,
        'enable_fullscreen': True,
        'enable_tab_lock': True
    }, follow_redirects=True)
    
    exam = Exam.query.first()
    assert exam is not None
    assert exam.max_violations == 2
    
    # 4. Add Question
    client.post(f'/exams/{exam.id}/add-question', data={
        'content': 'Thẻ HTML nào tạo liên kết?',
        'option_a': '<a>',
        'option_b': '<link>',
        'option_c': '<href>',
        'option_d': '<nav>',
        'correct_option': 'A',
        'points': 10.0
    }, follow_redirects=True)
    
    assert Question.query.count() == 1
    
    # 5. Switch to student and request to join class -> teacher approves
    client.get('/auth/logout')
    client.post('/auth/login', data={'login_input': 'test_student', 'password': 'pass123'})
    
    join_resp = client.post('/classrooms/join', data={'code': classroom.code}, follow_redirects=True)
    assert join_resp.status_code == 200
    jreq = ClassroomJoinRequest.query.filter_by(classroom_id=classroom.id, status='pending').first()
    assert jreq is not None

    # Teacher approves student's request
    client.get('/auth/logout')
    client.post('/auth/login', data={'login_input': 'test_teacher', 'password': 'pass123'})
    client.post(f'/classrooms/requests/{jreq.id}/approve', follow_redirects=True)
    client.get('/auth/logout')
    client.post('/auth/login', data={'login_input': 'test_student', 'password': 'pass123'})
    
    # 6. Take Exam
    take_resp = client.get(f'/exams/{exam.id}/take')
    assert take_resp.status_code == 200
    
    submission = ExamSubmission.query.first()
    assert submission is not None
    assert submission.status == 'in_progress'
    
    # 7. Test Anti-cheating violation API
    v_resp = client.post(f'/api/exam/{submission.id}/violation', json={
        'event_type': 'TAB_SWITCH',
        'details': 'Học sinh chuyển sang tab khác'
    })
    v_data = v_resp.get_json()
    assert v_data['success'] is True
    assert v_data['violations_count'] == 1
    assert v_data['auto_submit'] is False
    
    # Second violation -> reaches max_violations (2) -> trigger auto submit
    v_resp2 = client.post(f'/api/exam/{submission.id}/violation', json={
        'event_type': 'EXIT_FULLSCREEN',
        'details': 'Học sinh thoát toàn màn hình'
    })
    v_data2 = v_resp2.get_json()
    assert v_data2['violations_count'] == 2
    assert v_data2['auto_submit'] is True
    
    # 8. Submit Answers and check scoring
    submit_resp = client.post(f'/exams/{submission.id}/submit', data={
        f'question_{Question.query.first().id}': 'A'
    }, follow_redirects=True)
    assert submit_resp.status_code == 200
    
    updated_sub = db.session.get(ExamSubmission, submission.id)
    assert updated_sub.score == 10.0

def test_sidebar_sections_access(client):
    # 1. Login as teacher
    client.post('/auth/login', data={'login_input': 'test_teacher', 'password': 'pass123'})
    
    # 2. Access Mục Bài Học (/lessons)
    resp_lessons = client.get('/lessons')
    assert resp_lessons.status_code == 200
    assert b'M\xe1\xbb\xa5c B\xc3\xa0i H\xe1\xbb\x8dc' in resp_lessons.data  # "Mục Bài Học"
    
    # 3. Access Mục Kiểm Tra (/exams)
    resp_exams = client.get('/exams')
    assert resp_exams.status_code == 200
    assert b'M\xe1\xbb\xa5c Ki\xe1\xbb\x83m Tra' in resp_exams.data  # "Mục Kiểm Tra"
    
    # 4. Access Mục Kho Tài Liệu (/materials)
    resp_materials = client.get('/materials')
    assert resp_materials.status_code == 200
    assert b'Kho T\xc3\xa0i Li\xe1\xbb\x87u' in resp_materials.data  # "Kho Tài Liệu"
    
    # 5. Access Mục Quản Trị (/admin/manage) as teacher
    resp_manage = client.get('/admin/manage')
    assert resp_manage.status_code == 200
    assert b'M\xe1\xbb\xa5c Qu\xe1\xba\xa3n Tr\xe1\xbb\x8b' in resp_manage.data  # "Mục Quản Trị"

    # 6. Access Góc Ôn Luyện (/practice) & topic filter
    resp_practice = client.get('/practice')
    assert resp_practice.status_code == 200
    assert 'Góc Ôn Luyện'.encode('utf-8') in resp_practice.data
    resp_practice_f = client.get('/practice?topic=F')
    assert resp_practice_f.status_code == 200
    assert 'SQL'.encode('utf-8') in resp_practice_f.data

    # 7. Access AI Tư Vấn Lộ Trình Học Tập (/ai-advisor) & API (/api/ai-learning-path)
    resp_ai = client.get('/ai-advisor')
    assert resp_ai.status_code == 200
    assert 'AI Tư Vấn Lộ Trình Học Tập'.encode('utf-8') in resp_ai.data

    api_ai_resp = client.post('/api/ai-learning-path', json={
        'goal': 'score_9',
        'topic': 'F',
        'daily_minutes': 30,
        'custom_note': 'Em muốn học nhanh SQL'
    })
    assert api_ai_resp.status_code == 200
    ai_json = api_ai_resp.get_json()
    assert ai_json['success'] is True
    assert len(ai_json['steps']) == 4


def test_free_student_question_types_and_excel_export(client):
    import io
    from app.utils import SYSTEM_QUESTION_BANK, generate_random_practice_exam, score_true_false_4

    # Verify only mcq and true_false exist in SYSTEM_QUESTION_BANK
    assert all(q['question_type'] in ('mcq', 'true_false') for q in SYSTEM_QUESTION_BANK)

    # Verify random practice generator produces 24 MCQ (0.25 pts) + 6 True/False 4-statement (1.0 pt)
    part1, part2 = generate_random_practice_exam('ALL')
    assert len(part1) == 24
    assert all(q['points'] == 0.25 for q in part1)
    assert round(sum(q['points'] for q in part1), 2) == 6.0
    assert len(part2) == 6
    assert all(q['question_type'] == 'true_false' and q['points'] == 1.0 for q in part2)

    # Verify 4-statement True/False scoring table: 1->0.1, 2->0.25, 3->0.5, 4->1.0
    assert score_true_false_4('S,D,S,D', 'D,S,D,S')[0] == 0.0
    assert score_true_false_4('D,D,S,D', 'D,S,D,S')[0] == 0.1
    assert score_true_false_4('D,S,S,D', 'D,S,D,S')[0] == 0.25
    assert score_true_false_4('D,S,D,D', 'D,S,D,S')[0] == 0.5
    assert score_true_false_4('D,S,D,S', 'D,S,D,S')[0] == 1.0

    # 1. Free student (not enrolled in any class) logs in and sees Public Hub lessons & exams
    client.post('/auth/login', data={'login_input': 'test_student', 'password': 'pass123'})
    resp_free_lessons = client.get('/lessons')
    assert resp_free_lessons.status_code == 200
    assert 'Kho Học Liệu Chung'.encode('utf-8') in resp_free_lessons.data

    resp_free_exams = client.get('/exams')
    assert resp_free_exams.status_code == 200
    assert 'Đề Ôn Luyện Tổng Hợp'.encode('utf-8') in resp_free_exams.data
    client.get('/auth/logout')

    # 2. Teacher creates classroom, exam, imports RANDOM_30 from bank, uploads CSV, adds 4-statement TF
    client.post('/auth/login', data={'login_input': 'test_teacher', 'password': 'pass123'})
    client.post('/classrooms/create', data={'name': '11A2', 'description': 'Lop 11A2'})
    cls = Classroom.query.filter_by(name='11A2').first()
    client.post(f'/classrooms/{cls.id}/exams/create', data={
        'title': 'De Kiem Tra Chuan Cau Truc',
        'duration_minutes': 45,
        'max_violations': 3
    })
    exam = Exam.query.filter_by(title='De Kiem Tra Chuan Cau Truc').first()

    # Add 4-statement True/False question
    client.post(f'/exams/{exam.id}/add-question', data={
        'question_type': 'true_false',
        'content': 'Xet cac phat bieu ve he dieu hanh nguon mo:',
        'option_a': 'Linux la he dieu hanh nguon mo.',
        'option_b': 'Khong ai duoc xem ma nguon Linux.',
        'option_c': 'Ubuntu phat trien dua tren nhan Linux.',
        'option_d': 'Android su dung nhan Linux.',
        'correct_option': 'D,S,D,D',
        'points': 1.0
    })

    # Import RANDOM_30 from System Question Bank (24 MCQ + 6 TF = 30 questions)
    client.post(f'/exams/{exam.id}/import-bank', data={'topic_quick': 'RANDOM_30'})

    # Upload CSV question file (MCQ)
    csv_bytes = b"question_type,content,option_a,option_b,option_c,option_d,correct_option,points\nmcq,Dinh dang anh nen trong suot,PNG,JPG,BMP,TXT,A,0.25\n"
    client.post(
        f'/exams/{exam.id}/upload-questions',
        data={'exam_file': (io.BytesIO(csv_bytes), 'de_mau.csv')},
        content_type='multipart/form-data'
    )

    assert exam.questions.count() == 32

    # Export Excel (.csv UTF-8 BOM)
    excel_resp = client.get(f'/exams/{exam.id}/export-excel')
    assert excel_resp.status_code == 200
    assert 'text/csv' in excel_resp.content_type
    assert b'Ho va Ten Hoc Sinh' in excel_resp.data


def test_guest_landing_and_admin_lesson_editing(client):
    # 1. Verify Guest Landing page renders cleanly
    guest_resp = client.get('/')
    assert guest_resp.status_code == 200
    assert 'Tin Học 11'.encode('utf-8') in guest_resp.data

    # 2. Seed an admin user and login
    admin = User(username='test_admin', email='admin@test.com', full_name='Quản Trị Viên', role='admin')
    admin.set_password('admin123')
    db.session.add(admin)
    db.session.commit()

    client.post('/auth/login', data={'login_input': 'test_admin', 'password': 'admin123'})

    # Verify Admin Dashboard renders 200 cleanly
    admin_dash = client.get('/admin')
    assert admin_dash.status_code == 200
    assert 'Tổng quan giám sát thi'.encode('utf-8') in admin_dash.data

    # Ensure public hub 7 topics & 31 lessons exist on /lessons
    lessons_resp = client.get('/lessons')
    assert lessons_resp.status_code == 200
    assert Course.query.count() == 7
    assert Lesson.query.count() == 31
    assert 'Chủ đề 1. Máy tính và xã hội tri thức'.encode('utf-8') in lessons_resp.data
    assert 'Chủ đề 7. Phần mềm chỉnh sửa ảnh và làm video'.encode('utf-8') in lessons_resp.data
    assert 'Thực hành tạo phim hoạt hình'.encode('utf-8') in lessons_resp.data
    lesson = Lesson.query.first()
    assert lesson is not None

    # 3. Admin freely edits lesson title, headings/sections, poster_url, and YouTube video_embed
    edit_resp = client.post(f'/lessons/{lesson.id}/edit', data={
        'order_index': 5,
        'title': 'Bài 5. Kiến trúc Hệ điều hành & Thực hành Linux',
        'content': '# I. Khái niệm hệ điều hành\n## 1. Vai trò điều phối\n- Quản lý CPU và bộ nhớ RAM',
        'poster_url': 'img/posters/poster_f_web.jpg',
        'video_embed': 'https://www.youtube.com/watch?v=dQw4w9WgXcQ'
    }, follow_redirects=True)
    assert edit_resp.status_code == 200
    html = edit_resp.data.decode('utf-8')
    assert 'Bài 5. Kiến trúc Hệ điều hành &amp; Thực hành Linux' in html or 'Bài 5. Kiến trúc Hệ điều hành' in html
    assert 'I. Khái niệm hệ điều hành' in html
    assert 'poster_f_web.jpg' in html
    assert 'https://www.youtube.com/embed/dQw4w9WgXcQ' in html

    # 4. Admin also tests raw HTML iframe embed in video_embed
    edit_html_resp = client.post(f'/lessons/{lesson.id}/edit', data={
        'order_index': 5,
        'title': 'Bài 5. Kiến trúc Hệ điều hành',
        'content': '# I. Tổng quan',
        'poster_url': 'img/posters/poster_c_cloud.jpg',
        'video_embed': '<iframe src="https://www.youtube.com/embed/abc123xyz" allowfullscreen></iframe>'
    }, follow_redirects=True)
    assert edit_html_resp.status_code == 200
    assert b'https://www.youtube.com/embed/abc123xyz' in edit_html_resp.data


def test_strict_exam_management_and_anticheating_v2(client):
    from app.models import ExamSubmission

    # 1. Teacher creates classroom and exam with PIN, fullscreen lock, tab lock, and question shuffling
    client.post('/auth/login', data={'login_input': 'test_teacher', 'password': 'pass123'})
    client.post('/classrooms/create', data={'name': '11A9-PROCTOR', 'description': 'Lop thi nghiem ngat'})
    cls = Classroom.query.filter_by(name='11A9-PROCTOR').first()

    client.post(f'/classrooms/{cls.id}/exams/create', data={
        'title': 'Kiem Tra 15p Chuyen Sau',
        'duration_minutes': 20,
        'max_violations': 2,
        'access_code': 'TIN11VIP',
        'enable_fullscreen': 'on',
        'enable_tab_lock': 'on',
        'shuffle_questions': 'on',
        'is_published': 'on'
    })
    exam = Exam.query.filter_by(title='Kiem Tra 15p Chuyen Sau').first()
    assert exam is not None
    assert exam.access_code == 'TIN11VIP'
    assert exam.shuffle_questions is True

    # Add 2 questions
    client.post(f'/exams/{exam.id}/add-question', data={
        'question_type': 'mcq',
        'content': 'Khoa chinh trong SQL la tu khoa nao?',
        'option_a': 'PRIMARY KEY',
        'option_b': 'FOREIGN KEY',
        'option_c': 'UNIQUE',
        'option_d': 'CHECK',
        'correct_option': 'A',
        'points': 5.0
    })
    client.post(f'/exams/{exam.id}/add-question', data={
        'question_type': 'mcq',
        'content': 'Câu hỏi phụ để test xóa',
        'option_a': 'A',
        'option_b': 'B',
        'option_c': 'C',
        'option_d': 'D',
        'correct_option': 'B',
        'points': 1.0
    })
    assert exam.questions.count() == 2

    # Delete the second question
    q_to_del = exam.questions.order_by(Question.id.desc()).first()
    client.post(f'/questions/{q_to_del.id}/delete', follow_redirects=True)
    assert exam.questions.count() == 1
    q_main = exam.questions.first()

    # Teacher locks exam with 1-click toggle
    client.post(f'/exams/{exam.id}/toggle-status')
    db.session.refresh(exam)
    assert exam.is_published is False
    client.get('/auth/logout')

    # 2. Student requests to join class -> teacher approves -> tries locked exam -> blocked
    client.post('/auth/login', data={'login_input': 'test_student', 'password': 'pass123'})
    client.post('/classrooms/join', data={'class_code': cls.code})
    jreq = ClassroomJoinRequest.query.filter_by(classroom_id=cls.id, status='pending').first()
    assert jreq is not None
    client.get('/auth/logout')
    client.post('/auth/login', data={'login_input': 'test_teacher', 'password': 'pass123'})
    client.post(f'/classrooms/requests/{jreq.id}/approve')
    client.get('/auth/logout')
    client.post('/auth/login', data={'login_input': 'test_student', 'password': 'pass123'})
    locked_resp = client.get(f'/exams/{exam.id}/take', follow_redirects=True)
    assert 'Phòng thi hiện đang tạm khóa'.encode('utf-8') in locked_resp.data
    client.get('/auth/logout')

    # 3. Teacher unlocks exam
    client.post('/auth/login', data={'login_input': 'test_teacher', 'password': 'pass123'})
    client.post(f'/exams/{exam.id}/toggle-status')
    db.session.refresh(exam)
    assert exam.is_published is True
    client.get('/auth/logout')

    # 4. Student enters exam -> sees PIN gate first
    client.post('/auth/login', data={'login_input': 'test_student', 'password': 'pass123'})
    pin_gate_resp = client.get(f'/exams/{exam.id}/take')
    assert pin_gate_resp.status_code == 200
    assert 'Nhập mã PIN phòng thi'.encode('utf-8') in pin_gate_resp.data
    assert ExamSubmission.query.filter_by(exam_id=exam.id).count() == 0

    # Student enters wrong PIN -> still on PIN gate
    wrong_pin_resp = client.post(f'/exams/{exam.id}/take', data={'access_code': 'WRONGPIN'})
    assert 'Mã PIN phòng thi không chính xác'.encode('utf-8') in wrong_pin_resp.data
    assert ExamSubmission.query.filter_by(exam_id=exam.id).count() == 0

    # Student enters correct PIN -> submission starts!
    ok_pin_resp = client.post(f'/exams/{exam.id}/take', data={'access_code': 'tin11vip'})
    assert ok_pin_resp.status_code == 200
    assert b'PROCTORING v2.0' in ok_pin_resp.data
    sub = ExamSubmission.query.filter_by(exam_id=exam.id).first()
    assert sub is not None
    assert sub.status == 'in_progress'

    # 5. Student autosaves answer A (worth 5.0 pts)
    autosave_resp = client.post(f'/api/exam/{sub.id}/autosave', json={
        'answers': {str(q_main.id): 'A'}
    })
    assert autosave_resp.status_code == 200
    assert autosave_resp.get_json()['saved'] is True

    # 6. Anti-cheat sensors log 2 violations -> auto-submits AND grades the autosaved answer!
    v1 = client.post(f'/api/exam/{sub.id}/violation', json={
        'event_type': 'SPLIT_SCREEN_RESIZE',
        'details': 'Chia đôi màn hình làm bài'
    }).get_json()
    assert v1['violations_count'] == 1
    assert v1['auto_submit'] is False

    v2 = client.post(f'/api/exam/{sub.id}/violation', json={
        'event_type': 'DEVTOOLS_ATTEMPT',
        'details': 'Mở F12 DevTools'
    }).get_json()
    assert v2['violations_count'] == 2
    assert v2['auto_submit'] is True

    db.session.refresh(sub)
    assert sub.status == 'auto_submitted_violation'
    assert sub.score == 5.0  # Autosaved answer was automatically graded!

    # Student cannot retake while locked
    retake_resp = client.get(f'/exams/{exam.id}/take', follow_redirects=False)
    assert retake_resp.status_code == 302
    client.get('/auth/logout')

    # 7. Teacher views teacher dashboard, proctoring report, and resets submission so student can retake
    client.post('/auth/login', data={'login_input': 'test_teacher', 'password': 'pass123'})
    teacher_dash = client.get('/teacher/dashboard')
    assert teacher_dash.status_code == 200
    assert 'Bảng Điều Khiển Giáo Viên'.encode('utf-8') in teacher_dash.data
    rep_resp = client.get(f'/submissions/{sub.id}/proctoring-report')
    assert rep_resp.status_code == 200
    assert b'SPLIT_SCREEN_RESIZE' in rep_resp.data
    assert b'DEVTOOLS_ATTEMPT' in rep_resp.data

    reset_resp = client.post(f'/submissions/{sub.id}/reset', follow_redirects=True)
    assert reset_resp.status_code == 200
    assert ExamSubmission.query.filter_by(exam_id=exam.id).count() == 0


def test_cyber_arena_and_weekly_leaderboard(client):
    # Login as student
    client.post('/auth/login', data={'login_input': 'test_student', 'password': 'pass123'})

    # 1. Access Cyber Arena & Weekly Leaderboard (/arena) -> Pre-Match Lobby shown first, questions hidden until Bắt Đầu
    arena_resp = client.get('/arena')
    assert arena_resp.status_code == 200
    arena_html = arena_resp.data.decode('utf-8')
    assert 'Đấu Trường Tin Học 11' in arena_html
    assert 'Bảng Xếp Hạng Tuần' in arena_html
    assert 'BẮT ĐẦU THI ĐẤU NGAY' in arena_html
    assert 'Hiệp Sĩ Diệt Boss' in arena_html
    assert 'Bắn Quái Vũ Trụ' in arena_html
    assert 'poster_boss_rpg.png' in arena_html
    assert 'poster_space_shooter.png' in arena_html
    assert 'map_platformer_world.png' in arena_html
    assert 'map_air_battlefield.png' in arena_html
    assert 'sprite_plat_mario.png' in arena_html
    assert 'sheet_hero_yasuo.png' in arena_html
    assert 'sheet_hero_lauriel.png' in arena_html
    assert 'part_head_yasuo.png' in arena_html
    assert 'part_thigh_yasuo.png' in arena_html
    assert 'part_shin_boot_yasuo.png' in arena_html
    assert 'triggerPlatformerDash' in arena_html
    assert 'prop_knowledge_gate.png' in arena_html
    assert 'sprite_boss_dreadnought.png' in arena_html
    assert 'Kaelen — Phong Kiếm Sư' in arena_html
    assert 'Seraphina — Quang Minh Thiên Sứ' in arena_html
    assert 'moba-skill-cd-overlay' in arena_html
    assert 'vfx_tornado_cyclone.png' in arena_html
    assert 'vfx_divine_sword_drop.png' in arena_html
    assert 'weapon_yasuo_katana.png' in arena_html
    assert 'sheet_boss_caesar.png' in arena_html
    assert 'sprite_jet_falcon.png' in arena_html
    assert 'sprite_wingman_plane.png' in arena_html
    assert 'arena-shop-modal' in arena_html
    assert 'arena-compact-quiz-dock' in arena_html
    assert 'id="arena-hud-bar" class="arena-hud-bar hidden"' in arena_html
    assert 'id="stage-panel-boss_rpg" role="tabpanel" hidden' in arena_html
    assert 'id="stage-panel-space_shooter" role="tabpanel" hidden' in arena_html

    # 2. Submit a high-score fast-time Boss RPG session -> verify Top 1 ranking by (Highest Score, Shortest Time)
    sub_resp = client.post('/api/arena/submit', json={
        'game_mode': 'boss_rpg',
        'topic_code': 'F',
        'score': 1350,
        'correct_count': 10,
        'total_count': 10,
        'max_combo': 5,
        'duration_sec': 25
    })
    assert sub_resp.status_code == 200
    sub_json = sub_resp.get_json()
    assert sub_json['success'] is True
    assert sub_json['new_rank'] == 1
    lb = sub_json['leaderboard']
    assert len(lb) >= 6
    # Verify leaderboard is sorted from Top 1 downward by (-best_score, best_duration_sec)
    for i in range(len(lb) - 1):
        curr_key = (-lb[i]['best_score'], lb[i]['best_duration_sec'])
        next_key = (-lb[i + 1]['best_score'], lb[i + 1]['best_duration_sec'])
        assert curr_key <= next_key

    # 3. Verify Practice Hub generator flow: hidden before clicking Sinh Đề, visible with countdown timer when generated=1
    p_init = client.get('/practice').data.decode('utf-8')
    assert 'Thiết Lập Đề Ôn Luyện Ngẫu Nhiên' in p_init
    assert 'id="practice-exam-workspace" class="flex flex-col gap-6 hidden"' in p_init

    p_gen = client.get('/practice?generated=1&topic=F&duration=30').data.decode('utf-8')
    assert 'id="practice-exam-workspace" class="flex flex-col gap-6 "' in p_gen
    assert '30:00' in p_gen
    assert 'Tự học • Không giám sát' in p_gen


def test_bit11_chatbot_gemini_db_and_anticheat(client, monkeypatch):
    import app.chatbot_service as cb_svc

    # 1. Guest sees BiT-11 Chibi Robot widget (no chip clutter, has exam toast element) & bootstrap works
    guest_html = client.get('/').data.decode('utf-8')
    assert 'id="tin11-chatbot-root"' in guest_html
    assert 'bit11-mascot-svg' in guest_html
    assert 'id="tin11-exam-toast"' in guest_html
    assert 'id="tin11-chatbot-chips"' not in guest_html

    boot_guest = client.get('/api/chatbot/bootstrap?path=/')
    assert boot_guest.status_code == 200
    boot_data = boot_guest.get_json()
    assert boot_data['success'] is True
    assert boot_data['blocked'] is False
    assert boot_data['role'] == 'guest'
    assert boot_data['model'] == 'gemini-3.5-flash'

    # 2. Seed classroom & exam as teacher, then enroll student
    client.post('/auth/login', data={'login_input': 'test_teacher', 'password': 'pass123'})
    client.post('/classrooms/create', data={'name': '11A-CHAT', 'description': 'Lop test chatbot'})
    cls = Classroom.query.filter_by(name='11A-CHAT').first()
    client.post(f'/classrooms/{cls.id}/exams/create', data={
        'title': 'Kiểm Tra 15p SQL Thực Hành',
        'duration_minutes': 15,
        'max_violations': 3,
        'is_published': 'on',
    })
    exam = Exam.query.filter_by(title='Kiểm Tra 15p SQL Thực Hành').first()
    client.post(f'/exams/{exam.id}/add-question', data={
        'content': 'Mệnh đề lọc dữ liệu SQL?',
        'option_a': 'WHERE', 'option_b': 'ORDER', 'option_c': 'FROM', 'option_d': 'JOIN',
        'correct_option': 'A', 'points': 10.0,
    })
    client.get('/auth/logout')

    # Student requests to join class -> teacher approves -> bootstrap reports pending_exams_count!
    client.post('/auth/login', data={'login_input': 'test_student', 'password': 'pass123'})
    client.post('/classrooms/join', data={'code': cls.code})
    jreq = ClassroomJoinRequest.query.filter_by(classroom_id=cls.id, status='pending').first()
    assert jreq is not None
    client.get('/auth/logout')
    client.post('/auth/login', data={'login_input': 'test_teacher', 'password': 'pass123'})
    client.post(f'/classrooms/requests/{jreq.id}/approve')
    client.get('/auth/logout')
    client.post('/auth/login', data={'login_input': 'test_student', 'password': 'pass123'})

    boot_stu = client.get('/api/chatbot/bootstrap?path=/student/dashboard').get_json()
    assert boot_stu['pending_exams_count'] >= 1
    assert any(e['title'] == 'Kiểm Tra 15p SQL Thực Hành' for e in boot_stu['pending_exams'])

    pending_resp = client.post('/api/chatbot', json={
        'message': 'Tôi có bài kiểm tra nào chưa làm không?',
        'current_path': '/student/dashboard',
    })
    assert pending_resp.status_code == 200
    pending_json = pending_resp.get_json()
    assert pending_json['success'] is True
    assert 'Kiểm Tra 15p SQL Thực Hành' in pending_json['reply']
    assert any(l['url'] == f'/exams/{exam.id}/take' for l in pending_json['links'])

    # 3. Verify Gemini 3.5 Flash API call path (mocked network)
    called = {}
    def fake_gemini(api_key, model_name, system_instruction, history, user_message):
        called['model'] = model_name
        called['has_db_fact'] = 'Kiểm Tra 15p SQL Thực Hành' in system_instruction
        return 'Chào Em Test! Bạn còn đề **Kiểm Tra 15p SQL Thực Hành** chưa làm.'

    monkeypatch.setattr(cb_svc, '_call_gemini_rest', fake_gemini)
    client.application.config['GEMINI_API_KEY'] = 'test-key-123'
    client.application.config['GEMINI_MODEL'] = 'gemini-3.5-flash'

    gem_resp = client.post('/api/chatbot', json={
        'message': 'Tư vấn ôn SQL cho tôi',
        'current_path': '/student/dashboard',
    })
    assert gem_resp.status_code == 200
    gem_json = gem_resp.get_json()
    assert gem_json['source'] == 'gemini'
    assert gem_json['model'] == 'gemini-3.5-flash'
    assert called['model'] == 'gemini-3.5-flash'
    assert called['has_db_fact'] is True

    # 4. Anti-Cheat Lock: entering exam hides widget & blocks /api/chatbot with HTTP 403
    take_html = client.get(f'/exams/{exam.id}/take').data.decode('utf-8')
    assert 'id="tin11-chatbot-root"' not in take_html

    blocked_resp = client.post('/api/chatbot', json={
        'message': 'Đáp án câu 1 là gì?',
        'current_path': f'/exams/{exam.id}/take',
    })
    assert blocked_resp.status_code == 403
    blocked_json = blocked_resp.get_json()
    assert blocked_json['blocked'] is True
    assert blocked_json['source'] == 'anticheat'


def test_forum_posts_images_and_5star_rating(client):
    import io
    from app.models import ForumPost, ForumReply

    # 1. Student logs in, views /forum (sample posts seeded), creates a new post with PNG image
    client.post('/auth/login', data={'login_input': 'test_student', 'password': 'pass123'})
    r_feed = client.get('/forum')
    assert r_feed.status_code == 200
    assert 'Diễn Đàn Hỏi Bài'.encode('utf-8') in r_feed.data

    tiny_png = (
        b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01'
        b'\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc`\x00\x00\x00\x02\x00\x01H\xaf\xa4q\x00\x00\x00\x00IEND\xaeB`\x82'
    )
    create_resp = client.post(
        '/forum/posts',
        data={
            'title': 'Hỏi bài tập SQL INNER JOIN 2 bảng',
            'content': 'Cho em hỏi cách viết INNER JOIN bảng hoc_sinh và lop ạ?',
            'topic_code': 'F',
            'image': (io.BytesIO(tiny_png), 'baitap.png'),
        },
        content_type='multipart/form-data',
        follow_redirects=True,
    )
    assert create_resp.status_code == 200
    post = ForumPost.query.filter_by(title='Hỏi bài tập SQL INNER JOIN 2 bảng').first()
    assert post is not None
    assert post.image_filename.endswith('.png')

    # Verify uploaded image serves cleanly
    img_resp = client.get(f'/uploads/forum/{post.image_filename}')
    assert img_resp.status_code == 200

    # Toggle like on post
    like_resp = client.post(f'/forum/posts/{post.id}/like')
    assert like_resp.status_code == 200
    assert like_resp.get_json()['like_count'] == 1

    # 2. Teacher logs in, posts a reply with image, cannot self-rate
    client.get('/auth/logout')
    client.post('/auth/login', data={'login_input': 'test_teacher', 'password': 'pass123'})
    rep_resp = client.post(
        f'/forum/posts/{post.id}/replies',
        data={
            'content': 'Dùng SELECT * FROM hoc_sinh INNER JOIN lop ON hoc_sinh.ma_lop = lop.ma_lop;',
            'image': (io.BytesIO(tiny_png), 'loigiai.png'),
        },
        content_type='multipart/form-data',
        follow_redirects=True,
    )
    assert rep_resp.status_code == 200
    reply = ForumReply.query.filter_by(post_id=post.id).first()
    assert reply is not None
    assert reply.image_filename.endswith('.png')

    self_rate = client.post(f'/forum/replies/{reply.id}/rate', json={'stars': 5})
    assert self_rate.status_code == 400

    # 3. Student logs back in, rates teacher's reply 5 stars -> verify 5-column star bar chart data
    client.get('/auth/logout')
    client.post('/auth/login', data={'login_input': 'test_student', 'password': 'pass123'})
    rate_resp = client.post(f'/forum/replies/{reply.id}/rate', json={'stars': 5})
    assert rate_resp.status_code == 200
    rt = rate_resp.get_json()['rating']
    assert rt['avg'] == 5.0
    assert rt['count'] == 1
    assert rt['my_stars'] == 5
    bar5 = next(b for b in rt['bars'] if b['star'] == 5)
    assert bar5['count'] == 1 and bar5['pct'] == 100

    # Student marks teacher's reply as Accepted Best Answer -> post becomes solved
    acc_resp = client.post(f'/forum/replies/{reply.id}/accept')
    assert acc_resp.status_code == 200
    assert acc_resp.get_json()['is_accepted'] is True
    assert acc_resp.get_json()['is_solved'] is True

    # 4. Edit Post + Reject Fake Image Magic Bytes + AJAX Reply + Arena SQLite Profile + Sample Materials
    edit_resp = client.post(f'/forum/posts/{post.id}/edit', json={
        'title': 'Hỏi bài tập SQL INNER JOIN 2 bảng (Đã cập nhật)',
        'content': 'Nội dung mới rõ ràng hơn.',
        'topic_code': 'F',
    })
    assert edit_resp.status_code == 200
    assert edit_resp.get_json()['post']['title'].endswith('(Đã cập nhật)')

    fake_img_resp = client.post(
        '/forum/posts',
        data={
            'title': 'Test fake image',
            'content': 'Should be rejected by magic bytes',
            'topic_code': 'F',
            'image': (io.BytesIO(b'NOT_A_REAL_PNG_FILE_CONTENT'), 'fake.png'),
        },
        content_type='multipart/form-data',
        follow_redirects=True,
    )
    assert ForumPost.query.filter_by(title='Test fake image').first() is None

    ajax_rep = client.post(
        f'/forum/posts/{post.id}/replies',
        data={'content': 'Cảm ơn thầy cô rất nhiều!'},
        headers={'X-Requested-With': 'fetch'},
    )
    assert ajax_rep.status_code == 201
    assert ajax_rep.get_json()['success'] is True

    # Arena SQLite profile persistence
    prof_save = client.post('/api/arena/profile', json={
        'coins': 880,
        'state': {'coins': 880, 'ownedHeroes': ['kaelen', 'lyra'], 'selectedHero': 'lyra'},
    })
    assert prof_save.status_code == 200
    prof_load = client.get('/api/arena/profile').get_json()
    assert prof_load['profile']['coins'] == 880
    assert 'lyra' in prof_load['profile']['state']['ownedHeroes']

    # Sample study materials auto-seeded on /materials
    mat_resp = client.get('/materials')
    assert mat_resp.status_code == 200
    assert 'Sổ tay Tóm tắt Hệ điều hành'.encode('utf-8') in mat_resp.data


    # 4. Edit Post & Magic-Bytes Validation & Arena SQLite Profile & Sample Materials
    edit_resp = client.post(f'/forum/posts/{post.id}/edit', json={
        'title': 'Hỏi bài tập SQL INNER JOIN 2 bảng (Đã cập nhật)',
        'content': 'Em đã thêm điều kiện ON ma_lop.',
        'topic_code': 'F',
    })
    assert edit_resp.status_code == 200
    assert edit_resp.get_json()['post']['title'].endswith('(Đã cập nhật)')

    # Fake PNG (wrong magic bytes) must be rejected and not saved
    fake_resp = client.post(
        '/forum/posts',
        data={
            'title': 'Fake image post',
            'content': 'Testing magic bytes',
            'topic_code': 'F',
            'image': (io.BytesIO(b'not-really-a-png-file-header'), 'fake.png'),
        },
        content_type='multipart/form-data',
        follow_redirects=True,
    )
    assert fake_resp.status_code == 200
    assert ForumPost.query.filter_by(title='Fake image post').first() is None

    # Arena SQLite Profile persistence (coins + unlocked heroes survive reload/device change)
    save_prof = client.post('/api/arena/profile', json={
        'coins': 880,
        'state': {'coins': 880, 'ownedHeroes': ['kaelen', 'lyra'], 'selectedHero': 'lyra'},
    })
    assert save_prof.status_code == 200
    get_prof = client.get('/api/arena/profile').get_json()
    assert get_prof['profile']['coins'] == 880
    assert 'lyra' in get_prof['profile']['state']['ownedHeroes']

    # Sample study materials auto-seeded on /materials
    mat_resp = client.get('/materials')
    assert mat_resp.status_code == 200
    assert 'Bảng tra cứu nhanh Câu lệnh SQL'.encode('utf-8') in mat_resp.data


def test_new_features_approval_admin_crud_teacher_ui_and_bgd_word_export(client):
    import io
    from docx import Document

    # 1. Verify Gemini model badge is hidden in Chatbot UI
    home_html = client.get('/').data.decode('utf-8')
    assert 'id="tin11-chatbot-model"' not in home_html
    assert 'Gemini 3.5' not in home_html

    # 2. Admin CRUD: create, edit, change password, delete user
    admin = User(username='root_admin', email='root@test.com', full_name='Root Admin', role='admin')
    admin.set_password('admin123')
    db.session.add(admin)
    db.session.commit()

    client.post('/auth/login', data={'login_input': 'root_admin', 'password': 'admin123'})
    r_create = client.post('/admin/users/create', data={
        'full_name': 'Thầy Minh Mới',
        'username': 'gv.minh',
        'email': 'minh@test.com',
        'role': 'teacher',
        'password': 'password123',
    }, follow_redirects=True)
    assert r_create.status_code == 200
    created_u = User.query.filter_by(username='gv.minh').first()
    assert created_u is not None and created_u.role == 'teacher'

    # Edit user
    client.post(f'/admin/users/{created_u.id}/edit', data={
        'full_name': 'Thầy Minh Updated',
        'username': 'gv.minh',
        'email': 'minh2@test.com',
        'role': 'teacher',
    }, follow_redirects=True)
    db.session.refresh(created_u)
    assert created_u.full_name == 'Thầy Minh Updated'
    assert created_u.email == 'minh2@test.com'

    # Change password
    client.post(f'/admin/users/{created_u.id}/password', data={
        'new_password': 'newpass999',
    }, follow_redirects=True)
    db.session.refresh(created_u)
    assert created_u.check_password('newpass999') is True

    # Delete user
    client.post(f'/admin/users/{created_u.id}/delete', follow_redirects=True)
    assert User.query.filter_by(username='gv.minh').first() is None
    client.get('/auth/logout')

    # 3. Distinct Teacher UI + Teacher Lesson CRUD (own class) + Enrollment Approval Gate
    client.post('/auth/login', data={'login_input': 'test_teacher', 'password': 'pass123'})
    tdash_html = client.get('/teacher/dashboard').data.decode('utf-8')
    assert 'Không Gian Giảng Dạy' in tdash_html
    assert 'Soạn Đề Thi' in tdash_html
    assert 'Bài giảng lớp tôi' in tdash_html

    # Verify unified 2-option Exam Creation Hub renders both Online & A4 options
    hub_html = client.get('/teacher/exams/create').data.decode('utf-8')
    assert 'Soạn Đề Thi Trực Tuyến' in hub_html
    assert 'Sinh Đề Giấy A4' in hub_html

    client.post('/classrooms/create', data={'name': '11A5 Chuyên Tin', 'description': 'Lớp GV'})
    cls = Classroom.query.filter_by(name='11A5 Chuyên Tin').first()
    assert cls is not None

    # Teacher creates course & lesson inside their own class, edits and deletes lesson
    client.post(f'/classrooms/{cls.id}/courses/create', data={'title': 'Chuyên đề SQL Lớp 11A5'})
    cr = Course.query.filter_by(title='Chuyên đề SQL Lớp 11A5').first()
    assert cr is not None
    client.post(f'/courses/{cr.id}/lessons/create', data={
        'order_index': 1, 'title': 'Bài 1. SELECT cơ bản', 'content': '# I. Cú pháp'
    })
    ls = Lesson.query.filter_by(title='Bài 1. SELECT cơ bản').first()
    assert ls is not None
    tlessons_html = client.get('/teacher/lessons').data.decode('utf-8')
    assert 'Bài 1. SELECT cơ bản' in tlessons_html

    # Student tries to view classroom before approval -> blocked; requests join -> still blocked until approved
    client.get('/auth/logout')
    client.post('/auth/login', data={'login_input': 'test_student', 'password': 'pass123'})
    denied = client.get(f'/classrooms/{cls.id}', follow_redirects=False)
    assert denied.status_code == 302
    client.post(f'/classrooms/{cls.id}/request-join', follow_redirects=True)
    denied2 = client.get(f'/classrooms/{cls.id}', follow_redirects=False)
    assert denied2.status_code == 302

    # Teacher approves -> student can now access classroom
    req = ClassroomJoinRequest.query.filter_by(classroom_id=cls.id, status='pending').first()
    assert req is not None
    client.get('/auth/logout')
    client.post('/auth/login', data={'login_input': 'test_teacher', 'password': 'pass123'})
    client.post(f'/classrooms/requests/{req.id}/approve', follow_redirects=True)

    # 4. BGD A4 Word Exam Builder: generate + export .docx (verify A4, 2.5cm margins, Times New Roman 13pt)
    builder_page = client.get('/teacher/exam-builder')
    assert builder_page.status_code == 200
    assert 'Times New Roman'.encode('utf-8') in builder_page.data

    gen_resp = client.post('/api/teacher/exam-builder/generate', json={
        'exam_type': 'gk1',
        'selected_topics': [1, 2, 4],
        'part1_count': 12,
        'part1_pts': 0.25,
        'part2_count': 4,
        'part2_pts': 1.0,
        'part3_count': 2,
        'part3_pts': 1.5,
        'margin_cm': 2.5,
        'font_size': 13,
    })
    assert gen_resp.status_code == 200
    spec = gen_resp.get_json()['spec']
    assert len(spec['part1']) == 12
    assert len(spec['part2']) == 4
    assert len(spec['part3']) == 2
    assert spec['total_points'] == 10.0

    docx_resp = client.post('/api/teacher/exam-builder/export-docx', json=spec)
    assert docx_resp.status_code == 200
    assert 'wordprocessingml.document' in docx_resp.content_type
    doc = Document(io.BytesIO(docx_resp.data))
    sec = doc.sections[0]
    assert round(sec.page_width.cm, 1) == 21.0
    assert round(sec.page_height.cm, 1) == 29.7
    assert round(sec.left_margin.cm, 1) == 2.5
    assert round(sec.right_margin.cm, 1) == 2.5
    assert round(sec.top_margin.cm, 1) == 2.5
    assert round(sec.bottom_margin.cm, 1) == 2.5
    assert doc.styles['Normal'].font.name == 'Times New Roman'
    assert round(doc.styles['Normal'].font.size.pt) == 13
    full_text = '\n'.join(p.text for p in doc.paragraphs)
    assert 'PHẦN I.' in full_text
    assert 'PHẦN II.' in full_text
    assert 'PHẦN III.' in full_text
    assert 'ĐÁP ÁN VÀ HƯỚNG DẪN CHẤM' in full_text

    # Save generated exam directly into classroom as online exam
    save_resp = client.post('/api/teacher/exam-builder/save-online', json=dict(spec, classroom_id=cls.id))
    assert save_resp.status_code == 200
    assert save_resp.get_json()['success'] is True

    # Student logs in and enters classroom + checks 2-column take_exam layout
    client.get('/auth/logout')
    client.post('/auth/login', data={'login_input': 'test_student', 'password': 'pass123'})
    ok_cls = client.get(f'/classrooms/{cls.id}')
    assert ok_cls.status_code == 200
    new_exam_id = save_resp.get_json()['exam_id']
    take_html = client.get(f'/exams/{new_exam_id}/take').data.decode('utf-8')
    assert 'aside id="proctoringHud"' in take_html
    assert 'lg:col-span-8' in take_html


def test_exam_builder_difficulty_weights_swap_and_ai_mode(client, monkeypatch):
    import io
    from docx import Document
    import app.exam_builder as eb

    client.post('/auth/login', data={'login_input': 'test_teacher', 'password': 'pass123'})

    # 1. Bank mode with explicit custom difficulty weights (NB/TH/VD/VDC)
    r_bank = client.post('/api/teacher/exam-builder/generate', json={
        'generation_mode': 'bank',
        'exam_type': 'ck1',
        'selected_topics': [1, 2, 3, 4],
        'difficulty_weights': {'NB': 40, 'TH': 30, 'VD': 20, 'VDC': 10},
        'part1_count': 10,
        'part1_pts': 0.25,
        'part2_count': 2,
        'part2_pts': 1.0,
        'part3_count': 1,
        'part3_pts': 1.5,
    })
    assert r_bank.status_code == 200
    spec_bank = r_bank.get_json()['spec']
    assert spec_bank['source'] == 'bank'
    assert len(spec_bank['part1']) == 10
    lvl_counts = {x['code']: x['count'] for x in spec_bank['level_summary']}
    assert lvl_counts['NB'] >= 3 and lvl_counts['TH'] >= 2 and lvl_counts['VD'] >= 1

    # 2. Single-question swap endpoint
    first_id = spec_bank['part1'][0]['id']
    r_swap = client.post('/api/teacher/exam-builder/swap-question', json={
        'part': 'part1',
        'level': 'VD',
        'selected_topics': [1, 4, 6],
        'exclude_ids': [first_id],
    })
    assert r_swap.status_code == 200
    swapped = r_swap.get_json()['question']
    assert swapped['id'] != first_id
    assert swapped['level'] == 'VD'

    # 3. AI mode (mocked Gemini JSON response) + Word export containing Specification Matrix
    def fake_ai_call(api_key, model_name, system_prompt, user_prompt):
        return {
            'part1': [{
                'topic_num': 4, 'lesson_num': 14, 'level': 'VD',
                'content': 'Câu hỏi AI mới: Mệnh đề nào lọc nhóm trong SQL?',
                'option_a': 'HAVING', 'option_b': 'ORDER BY', 'option_c': 'FROM', 'option_d': 'AS',
                'correct_option': 'A',
            }],
            'part2': [{
                'topic_num': 4, 'lesson_num': 13, 'level': 'VDC',
                'content': 'Tình huống AI mới về thiết kế CSDL quản lý thư viện:',
                'option_a': 'Mỗi sách cần có mã sách duy nhất làm khóa chính.',
                'option_b': 'Khóa chính được phép để trống NULL.',
                'option_c': 'Bảng phiếu mượn liên kết tới bảng sách bằng khóa ngoại.',
                'option_d': 'Không cần khóa ngoại khi truy vấn JOIN.',
                'correct_option': 'D,S,D,S',
            }],
            'part3': [{
                'topic_num': 4, 'lesson_num': 14, 'level': 'VD',
                'content': 'Viết câu lệnh SQL liệt kê sách có số lượng > 5.',
                'answer_guide': 'SELECT * FROM SACH WHERE so_luong > 5;',
            }],
        }

    monkeypatch.setattr(eb, '_call_gemini_exam_json', fake_ai_call)
    client.application.config['GEMINI_API_KEY'] = 'fake-key'

    r_ai = client.post('/api/teacher/exam-builder/generate', json={
        'generation_mode': 'ai',
        'ai_prompt': 'Tập trung vào SQL quản lý thư viện',
        'selected_topics': [4],
        'difficulty_weights': {'NB': 0, 'TH': 0, 'VD': 70, 'VDC': 30},
        'part1_count': 1, 'part1_pts': 2.0,
        'part2_count': 1, 'part2_pts': 4.0,
        'part3_count': 1, 'part3_pts': 4.0,
        'include_matrix_in_docx': True,
    })
    assert r_ai.status_code == 200
    spec_ai = r_ai.get_json()['spec']
    assert spec_ai['source'] == 'ai'
    assert 'Câu hỏi AI mới' in spec_ai['part1'][0]['content']
    assert 'Tình huống AI mới' in spec_ai['part2'][0]['content']

    r_doc = client.post('/api/teacher/exam-builder/export-docx', json=spec_ai)
    assert r_doc.status_code == 200
    doc = Document(io.BytesIO(r_doc.data))
    full_text = '\n'.join(p.text for p in doc.paragraphs)
    assert 'Câu hỏi AI mới' in full_text
    assert 'Bảng Ma Trận Phân Bố Câu Hỏi' in full_text
    assert spec_ai['grounded_lessons_count'] > 0
    assert len(spec_ai['lesson_sources']) == spec_ai['grounded_lessons_count']


def test_ai_exam_builder_grounds_from_db_lessons(client, monkeypatch):
    """AI Exam Builder must automatically read real Lesson.content from SQLite into the Gemini prompt."""
    import app.exam_builder as eb
    from app.routes import ensure_public_hub

    ensure_public_hub()
    # Edit a real Topic 1 Lesson in DB with a unique custom knowledge snippet
    lesson_1 = Lesson.query.filter(Lesson.title.ilike('%Bài 1%')).first()
    assert lesson_1 is not None
    unique_marker = 'KIEN_THUC_TU_CHINH_SUA_HDH_LINUX_2026'
    lesson_1.content = (lesson_1.content or '') + f'\n## Ghi chú giáo viên\n- {unique_marker}'
    db.session.commit()

    captured = {}

    def spy_ai_call(api_key, model_name, system_prompt, user_prompt):
        captured['system_prompt'] = system_prompt
        captured['user_prompt'] = user_prompt
        return {
            'part1': [{
                'topic_num': 1, 'lesson_num': 1, 'level': 'NB',
                'content': 'Câu hỏi bám sát bài học 1?',
                'option_a': 'A1', 'option_b': 'B1', 'option_c': 'C1', 'option_d': 'D1',
                'correct_option': 'A',
            }],
            'part2': [],
            'part3': [],
        }

    monkeypatch.setattr(eb, '_call_gemini_exam_json', spy_ai_call)
    client.application.config['GEMINI_API_KEY'] = 'test-key'

    client.post('/auth/login', data={'login_input': 'test_teacher', 'password': 'pass123'})
    resp = client.post('/api/teacher/exam-builder/generate', json={
        'generation_mode': 'ai',
        'selected_topics': [1],
        'selected_lessons': [1],
        'difficulty_weights': {'NB': 100, 'TH': 0, 'VD': 0, 'VDC': 0},
        'part1_count': 1, 'part1_pts': 10.0,
        'part2_count': 0, 'part2_pts': 0.0,
        'part3_count': 0, 'part3_pts': 0.0,
    })
    assert resp.status_code == 200
    spec = resp.get_json()['spec']
    assert spec['source'] == 'ai'
    assert spec['grounded_lessons_count'] >= 1
    assert any('Bài 1' in s['title'] for s in spec['lesson_sources'])
    assert 'TÀI LIỆU BÀI HỌC THỰC TẾ TRÊN HỆ THỐNG' in captured['user_prompt']
    assert unique_marker in captured['user_prompt']









