from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()

# Association table for Classroom <-> Student
classroom_students = db.Table(
    'classroom_students',
    db.Column('classroom_id', db.Integer, db.ForeignKey('classrooms.id'), primary_key=True),
    db.Column('student_id', db.Integer, db.ForeignKey('users.id'), primary_key=True),
    db.Column('joined_at', db.DateTime, default=datetime.utcnow)
)

class User(UserMixin, db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    full_name = db.Column(db.String(100), nullable=False)
    role = db.Column(db.String(20), default='student', nullable=False)  # 'admin', 'teacher', 'student'
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    classrooms_taught = db.relationship('Classroom', backref='teacher', lazy='dynamic', foreign_keys='Classroom.teacher_id')
    enrolled_classes = db.relationship('Classroom', secondary=classroom_students, backref=db.backref('students', lazy='dynamic'))
    submissions = db.relationship('ExamSubmission', backref='student', lazy='dynamic')
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
        
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    @property
    def is_admin(self):
        return self.role == 'admin'
        
    @property
    def is_teacher(self):
        return self.role in ['teacher', 'admin']
        
    @property
    def is_student(self):
        return self.role == 'student'


class Classroom(db.Model):
    __tablename__ = 'classrooms'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    code = db.Column(db.String(16), unique=True, nullable=False)
    description = db.Column(db.Text, default='')
    teacher_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    courses = db.relationship('Course', backref='classroom', lazy='dynamic', cascade='all, delete-orphan')
    exams = db.relationship('Exam', backref='classroom', lazy='dynamic', cascade='all, delete-orphan')


class Course(db.Model):
    __tablename__ = 'courses'
    
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text, default='')
    poster_url = db.Column(db.String(500), default='')
    classroom_id = db.Column(db.Integer, db.ForeignKey('classrooms.id'), nullable=False)
    teacher_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    lessons = db.relationship('Lesson', backref='course', lazy='dynamic', cascade='all, delete-orphan')


class Lesson(db.Model):
    __tablename__ = 'lessons'
    
    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey('courses.id'), nullable=False)
    title = db.Column(db.String(150), nullable=False)
    content = db.Column(db.Text, default='')
    poster_url = db.Column(db.String(500), default='')
    video_embed = db.Column(db.Text, default='')
    order_index = db.Column(db.Integer, default=1)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    materials = db.relationship('Material', backref='lesson', lazy='dynamic', cascade='all, delete-orphan')


class Material(db.Model):
    __tablename__ = 'materials'
    
    id = db.Column(db.Integer, primary_key=True)
    lesson_id = db.Column(db.Integer, db.ForeignKey('lessons.id'), nullable=False)
    title = db.Column(db.String(150), nullable=False)
    file_type = db.Column(db.String(10), nullable=False)  # 'pdf', 'docx', 'pptx'
    file_name = db.Column(db.String(255), nullable=False)
    original_name = db.Column(db.String(255), nullable=False)
    file_size = db.Column(db.Integer, default=0)  # bytes
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)


class Exam(db.Model):
    __tablename__ = 'exams'
    
    id = db.Column(db.Integer, primary_key=True)
    classroom_id = db.Column(db.Integer, db.ForeignKey('classrooms.id'), nullable=False)
    teacher_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    title = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text, default='')
    duration_minutes = db.Column(db.Integer, default=15, nullable=False)
    max_violations = db.Column(db.Integer, default=3, nullable=False)
    enable_fullscreen = db.Column(db.Boolean, default=True)
    enable_tab_lock = db.Column(db.Boolean, default=True)
    access_code = db.Column(db.String(32), default='')
    shuffle_questions = db.Column(db.Boolean, default=True)
    is_published = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    questions = db.relationship('Question', backref='exam', lazy='dynamic', cascade='all, delete-orphan')
    submissions = db.relationship('ExamSubmission', backref='exam', lazy='dynamic', cascade='all, delete-orphan')


class Question(db.Model):
    __tablename__ = 'questions'
    
    id = db.Column(db.Integer, primary_key=True)
    exam_id = db.Column(db.Integer, db.ForeignKey('exams.id'), nullable=False)
    question_type = db.Column(db.String(20), default='mcq', nullable=False)  # 'mcq', 'true_false'
    content = db.Column(db.Text, nullable=False)
    option_a = db.Column(db.String(255), default='', nullable=False)
    option_b = db.Column(db.String(255), default='', nullable=False)
    option_c = db.Column(db.String(255), default='', nullable=False)
    option_d = db.Column(db.String(255), default='', nullable=False)
    correct_option = db.Column(db.String(255), nullable=False)  # 'A'-'D' or 'D,S,D,D'
    points = db.Column(db.Float, default=1.0)


class ExamSubmission(db.Model):
    __tablename__ = 'exam_submissions'
    
    id = db.Column(db.Integer, primary_key=True)
    exam_id = db.Column(db.Integer, db.ForeignKey('exams.id'), nullable=False)
    student_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    score = db.Column(db.Float, default=0.0)
    total_points = db.Column(db.Float, default=0.0)
    violations_count = db.Column(db.Integer, default=0)
    status = db.Column(db.String(30), default='in_progress')  # 'in_progress', 'submitted', 'auto_submitted_violation'
    answers_json = db.Column(db.Text, default='{}')
    started_at = db.Column(db.DateTime, default=datetime.utcnow)
    submitted_at = db.Column(db.DateTime, nullable=True)
    
    logs = db.relationship('ProctoringLog', backref='submission', lazy='dynamic', cascade='all, delete-orphan')


class ProctoringLog(db.Model):
    __tablename__ = 'proctoring_logs'
    
    id = db.Column(db.Integer, primary_key=True)
    submission_id = db.Column(db.Integer, db.ForeignKey('exam_submissions.id'), nullable=False)
    event_type = db.Column(db.String(50), nullable=False)  # TAB_SWITCH, WINDOW_BLUR, EXIT_FULLSCREEN, DEVTOOLS_ATTEMPT, AUTO_SUBMIT
    details = db.Column(db.Text, default='')
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)


class GameScore(db.Model):
    __tablename__ = 'game_scores'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    classroom_id = db.Column(db.Integer, db.ForeignKey('classrooms.id'), nullable=True, index=True)
    game_mode = db.Column(db.String(32), default='blitz', nullable=False)  # 'blitz', 'sql_puzzle', 'memory'
    topic_code = db.Column(db.String(16), default='ALL', nullable=False)
    score = db.Column(db.Integer, default=0, nullable=False)
    xp_earned = db.Column(db.Integer, default=0, nullable=False)
    correct_count = db.Column(db.Integer, default=0, nullable=False)
    total_count = db.Column(db.Integer, default=0, nullable=False)
    max_combo = db.Column(db.Integer, default=0, nullable=False)
    duration_sec = db.Column(db.Integer, default=0, nullable=False)
    week_key = db.Column(db.String(16), nullable=False, index=True)  # e.g. '2026-W47'
    played_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)

    player = db.relationship('User', backref=db.backref('game_scores', lazy='dynamic'))
    classroom = db.relationship('Classroom', backref=db.backref('game_scores', lazy='dynamic'))


class ForumPost(db.Model):
    __tablename__ = 'forum_posts'

    id = db.Column(db.Integer, primary_key=True)
    author_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    topic_code = db.Column(db.String(20), default='ALL', nullable=False, index=True)  # A, C, F, E, HOMEWORK, ALL
    title = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text, nullable=False)
    image_filename = db.Column(db.String(255), default='')
    is_solved = db.Column(db.Boolean, default=False, nullable=False)
    is_pinned = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    author = db.relationship('User', backref=db.backref('forum_posts', lazy='dynamic'))
    likes = db.relationship('ForumPostLike', backref='post', lazy='dynamic', cascade='all, delete-orphan')
    replies = db.relationship('ForumReply', backref='post', lazy='dynamic', cascade='all, delete-orphan')


class ForumPostLike(db.Model):
    __tablename__ = 'forum_post_likes'
    __table_args__ = (db.UniqueConstraint('post_id', 'user_id', name='uq_forum_post_like'),)

    id = db.Column(db.Integer, primary_key=True)
    post_id = db.Column(db.Integer, db.ForeignKey('forum_posts.id'), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class ForumReply(db.Model):
    __tablename__ = 'forum_replies'

    id = db.Column(db.Integer, primary_key=True)
    post_id = db.Column(db.Integer, db.ForeignKey('forum_posts.id'), nullable=False, index=True)
    author_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    content = db.Column(db.Text, nullable=False)
    image_filename = db.Column(db.String(255), default='')
    is_accepted = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)

    author = db.relationship('User', backref=db.backref('forum_replies', lazy='dynamic'))
    ratings = db.relationship('ForumReplyRating', backref='reply', lazy='dynamic', cascade='all, delete-orphan')


class ForumReplyRating(db.Model):
    __tablename__ = 'forum_reply_ratings'
    __table_args__ = (db.UniqueConstraint('reply_id', 'user_id', name='uq_forum_reply_rating'),)

    id = db.Column(db.Integer, primary_key=True)
    reply_id = db.Column(db.Integer, db.ForeignKey('forum_replies.id'), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    stars = db.Column(db.Integer, nullable=False)  # 1..5
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class ArenaProfile(db.Model):
    __tablename__ = 'arena_profiles'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), unique=True, nullable=False, index=True)
    coins = db.Column(db.Integer, default=240, nullable=False)
    state_json = db.Column(db.Text, default='{}', nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = db.relationship('User', backref=db.backref('arena_profile', uselist=False))


class ClassroomJoinRequest(db.Model):
    __tablename__ = 'classroom_join_requests'
    __table_args__ = (
        db.UniqueConstraint('classroom_id', 'student_id', name='uq_classroom_join_request'),
    )

    id = db.Column(db.Integer, primary_key=True)
    classroom_id = db.Column(db.Integer, db.ForeignKey('classrooms.id'), nullable=False, index=True)
    student_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    status = db.Column(db.String(20), default='pending', nullable=False, index=True)  # 'pending', 'approved', 'rejected'
    note = db.Column(db.String(255), default='')
    requested_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    reviewed_at = db.Column(db.DateTime, nullable=True)
    reviewed_by_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)

    classroom = db.relationship('Classroom', backref=db.backref('join_requests', lazy='dynamic', cascade='all, delete-orphan'))
    student = db.relationship('User', foreign_keys=[student_id], backref=db.backref('join_requests', lazy='dynamic'))
    reviewed_by = db.relationship('User', foreign_keys=[reviewed_by_id])




