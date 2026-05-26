from datetime import datetime
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


class Project(db.Model):
    __tablename__ = 'projects'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    ifc_file_path = db.Column(db.String(500))
    schedule_file_path = db.Column(db.String(500))

    elements = db.relationship('BIMElement', backref='project', lazy=True, cascade='all, delete-orphan')
    activities = db.relationship('ScheduleActivity', backref='project', lazy=True, cascade='all, delete-orphan')
    mappings = db.relationship('ElementScheduleMapping', backref='project', lazy=True, cascade='all, delete-orphan')


class BIMElement(db.Model):
    __tablename__ = 'bim_elements'

    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id'), nullable=False)
    ifc_id = db.Column(db.String(100), nullable=False)
    name = db.Column(db.String(200))
    type = db.Column(db.String(100))
    category = db.Column(db.String(100))
    level = db.Column(db.String(50))
    volume = db.Column(db.Float)
    area = db.Column(db.Float)
    material = db.Column(db.String(100))
    properties = db.Column(db.JSON)
    geometry_data = db.Column(db.JSON)

    mappings = db.relationship('ElementScheduleMapping', backref='element', lazy=True)


class ScheduleActivity(db.Model):
    __tablename__ = 'schedule_activities'

    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id'), nullable=False)
    activity_id = db.Column(db.String(100), nullable=False)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    start_date = db.Column(db.DateTime)
    end_date = db.Column(db.DateTime)
    duration = db.Column(db.Float)
    progress = db.Column(db.Float, default=0.0)
    status = db.Column(db.String(20), default='not_started')
    predecessors = db.Column(db.JSON)
    phase = db.Column(db.String(100))
    responsible_party = db.Column(db.String(100))

    mappings = db.relationship('ElementScheduleMapping', backref='activity', lazy=True)


class ElementScheduleMapping(db.Model):
    __tablename__ = 'element_schedule_mappings'

    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id'), nullable=False)
    element_id = db.Column(db.Integer, db.ForeignKey('bim_elements.id'), nullable=False)
    activity_id = db.Column(db.Integer, db.ForeignKey('schedule_activities.id'), nullable=False)
    mapping_type = db.Column(db.String(50), default='automatic')
    confidence = db.Column(db.Float, default=1.0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class ProgressRecord(db.Model):
    __tablename__ = 'progress_records'

    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id'), nullable=False)
    record_date = db.Column(db.DateTime, default=datetime.utcnow)
    element_id = db.Column(db.Integer, db.ForeignKey('bim_elements.id'))
    activity_id = db.Column(db.Integer, db.ForeignKey('schedule_activities.id'))
    status = db.Column(db.String(20))
    progress_percent = db.Column(db.Float)
    notes = db.Column(db.Text)


class ConstructionConflict(db.Model):
    __tablename__ = 'construction_conflicts'

    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id'), nullable=False)
    conflict_type = db.Column(db.String(50), nullable=False)
    severity = db.Column(db.String(20), default='medium')
    status = db.Column(db.String(20), default='detected')
    description = db.Column(db.Text)

    element1_id = db.Column(db.Integer, db.ForeignKey('bim_elements.id'))
    element2_id = db.Column(db.Integer, db.ForeignKey('bim_elements.id'))
    activity1_id = db.Column(db.Integer, db.ForeignKey('schedule_activities.id'))
    activity2_id = db.Column(db.Integer, db.ForeignKey('schedule_activities.id'))

    conflict_time_start = db.Column(db.DateTime)
    conflict_time_end = db.Column(db.DateTime)
    location_data = db.Column(db.JSON)
    detected_at = db.Column(db.DateTime, default=datetime.utcnow)
    resolved_at = db.Column(db.DateTime)
    resolution_notes = db.Column(db.Text)

    element1 = db.relationship('BIMElement', foreign_keys=[element1_id])
    element2 = db.relationship('BIMElement', foreign_keys=[element2_id])
    activity1 = db.relationship('ScheduleActivity', foreign_keys=[activity1_id])
    activity2 = db.relationship('ScheduleActivity', foreign_keys=[activity2_id])


class ConflictReport(db.Model):
    __tablename__ = 'conflict_reports'

    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id'), nullable=False)
    report_type = db.Column(db.String(50), default='full')
    generated_at = db.Column(db.DateTime, default=datetime.utcnow)
    total_conflicts = db.Column(db.Integer, default=0)
    critical_conflicts = db.Column(db.Integer, default=0)
    high_conflicts = db.Column(db.Integer, default=0)
    medium_conflicts = db.Column(db.Integer, default=0)
    low_conflicts = db.Column(db.Integer, default=0)
    report_data = db.Column(db.JSON)
    file_path = db.Column(db.String(500))


class TimelineKeyframe(db.Model):
    __tablename__ = 'timeline_keyframes'

    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id'), nullable=False)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    timestamp = db.Column(db.DateTime, nullable=False)
    frame_type = db.Column(db.String(50), default='milestone')
    camera_data = db.Column(db.JSON)
    created_by = db.Column(db.String(100))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    color = db.Column(db.String(20), default='#FF9800')


class User(db.Model):
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100), unique=True, nullable=False)
    display_name = db.Column(db.String(200))
    email = db.Column(db.String(200))
    avatar_color = db.Column(db.String(20), default='#2196F3')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_active = db.Column(db.DateTime, default=datetime.utcnow)


class ViewSync(db.Model):
    __tablename__ = 'view_syncs'

    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    session_id = db.Column(db.String(100), nullable=False)
    camera_data = db.Column(db.JSON)
    is_following = db.Column(db.Boolean, default=False)
    follow_user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    updated_at = db.Column(db.DateTime, default=datetime.utcnow)

    user = db.relationship('User', foreign_keys=[user_id])


class Annotation(db.Model):
    __tablename__ = 'annotations'

    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    element_id = db.Column(db.Integer, db.ForeignKey('bim_elements.id'))
    content = db.Column(db.Text, nullable=False)
    position = db.Column(db.JSON)
    annotation_type = db.Column(db.String(50), default='comment')
    is_public = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow)
    resolved = db.Column(db.Boolean, default=False)
    resolved_at = db.Column(db.DateTime)

    user = db.relationship('User')
    element = db.relationship('BIMElement')


class DiscussionMessage(db.Model):
    __tablename__ = 'discussion_messages'

    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    annotation_id = db.Column(db.Integer, db.ForeignKey('annotations.id'))
    content = db.Column(db.Text, nullable=False)
    message_type = db.Column(db.String(50), default='text')
    msg_metadata = db.Column(db.JSON)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    user = db.relationship('User')
    annotation = db.relationship('Annotation')


class CollaborationSession(db.Model):
    __tablename__ = 'collaboration_sessions'

    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id'), nullable=False)
    session_name = db.Column(db.String(200), nullable=False)
    host_user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    ended_at = db.Column(db.DateTime)

    host_user = db.relationship('User')
