import os
import sys
import gc
import json
from datetime import datetime
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS

sys.path.insert(0, os.path.dirname(__file__))

from models import (
    db, Project, BIMElement, ScheduleActivity, ElementScheduleMapping,
    ConstructionConflict, ConflictReport, TimelineKeyframe,
    User, ViewSync, Annotation, DiscussionMessage, CollaborationSession
)
from services.data_manager_v2 import DataManagerV2
from services.mapping_service_v2 import MappingServiceV2
from services.analysis_service import AnalysisService
from services.conflict_detection_service import (
    ConflictDetector, ConflictReportGenerator, TimelineService
)
from services.collaboration_service import (
    UserManager, ViewSyncService, AnnotationService,
    DiscussionService, CollaborationSessionService, CollaborationMessageHandler
)

app = Flask(__name__)
CORS(app, resources={r"/api/*": {"origins": "*"}})

basedir = os.path.abspath(os.path.dirname(__file__))
app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{os.path.join(basedir, "bim4d_v2.db")}'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SQLALCHEMY_ENGINE_OPTIONS'] = {
    'pool_pre_ping': True,
    'pool_recycle': 3600,
}
app.config['MAX_CONTENT_LENGTH'] = 500 * 1024 * 1024
app.config['UPLOAD_FOLDER'] = os.path.join(basedir, 'uploads')
app.config['BATCH_SIZE'] = 100
app.config['MAX_MEMORY_MB'] = 512.0

db.init_app(app)

data_manager = DataManagerV2(app.config['UPLOAD_FOLDER'])
mapping_service = MappingServiceV2()
analysis_service = AnalysisService()

conflict_detector = ConflictDetector()
conflict_report_generator = ConflictReportGenerator()
timeline_service = TimelineService()

user_manager = UserManager()
view_sync_service = ViewSyncService()
annotation_service = AnnotationService()
discussion_service = DiscussionService()
collaboration_session_service = CollaborationSessionService()
message_handler = CollaborationMessageHandler()


def serialize_model(obj, exclude=None):
    if not obj:
        return None
    exclude = exclude or []
    data = {}
    for column in obj.__table__.columns:
        if column.name in exclude:
            continue
        value = getattr(obj, column.name)
        if isinstance(value, datetime):
            data[column.name] = value.isoformat()
        else:
            data[column.name] = value
    return data


@app.route('/api/health', methods=['GET'])
def health_check():
    return jsonify({
        'status': 'ok',
        'timestamp': datetime.utcnow().isoformat(),
        'version': '2.0.0',
        'features': ['streaming_import', 'code_matching', 'performance_monitor']
    })


@app.route('/api/v2/health', methods=['GET'])
def health_check_v2():
    memory_info = {}
    try:
        import psutil
        mem_info = psutil.virtual_memory()
        process = psutil.Process()
        memory_info = {
            'total_mb': round(mem_info.total / (1024 * 1024), 2),
            'available_mb': round(mem_info.available / (1024 * 1024), 2),
            'process_mb': round(process.memory_info().rss / (1024 * 1024), 2),
            'percent': round(mem_info.percent, 2)
        }
    except ImportError:
        memory_info = {
            'total_mb': 0,
            'available_mb': 0,
            'process_mb': 0,
            'percent': 0,
            'note': 'psutil not installed, install with: pip install psutil'
        }

    return jsonify({
        'status': 'ok',
        'timestamp': datetime.utcnow().isoformat(),
        'version': '2.0.0',
        'memory': memory_info,
        'config': {
            'batch_size': app.config['BATCH_SIZE'],
            'max_memory_mb': app.config['MAX_MEMORY_MB']
        }
    })


@app.route('/api/projects', methods=['GET'])
def get_projects():
    projects = data_manager.list_projects()
    return jsonify([serialize_model(p) for p in projects])


@app.route('/api/projects', methods=['POST'])
def create_project():
    data = request.get_json() or {}
    name = data.get('name')
    description = data.get('description', '')

    if not name:
        return jsonify({'error': 'Project name is required'}), 400

    project = data_manager.create_project(name, description)
    return jsonify(serialize_model(project)), 201


@app.route('/api/projects/<int:project_id>', methods=['GET'])
def get_project(project_id):
    project = data_manager.get_project(project_id)
    if not project:
        return jsonify({'error': 'Project not found'}), 404
    return jsonify(serialize_model(project))


@app.route('/api/projects/<int:project_id>', methods=['PUT'])
def update_project(project_id):
    data = request.get_json() or {}
    project = data_manager.update_project(project_id, **data)
    if not project:
        return jsonify({'error': 'Project not found'}), 404
    return jsonify(serialize_model(project))


@app.route('/api/projects/<int:project_id>', methods=['DELETE'])
def delete_project(project_id):
    success = data_manager.delete_project(project_id)
    if not success:
        return jsonify({'error': 'Project not found'}), 404
    gc.collect()
    return jsonify({'message': 'Project deleted successfully'})


@app.route('/api/projects/<int:project_id>/upload/ifc', methods=['POST'])
def upload_ifc(project_id):
    if 'file' not in request.files:
        return jsonify({'error': 'No file part'}), 400

    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No selected file'}), 400

    result = data_manager.upload_ifc_file(project_id, file)
    if result is None:
        return jsonify({'error': 'Project not found'}), 404

    if 'error' in result:
        return jsonify(result), 500

    return jsonify(result)


@app.route('/api/v2/projects/<int:project_id>/upload/ifc', methods=['POST'])
def upload_ifc_v2(project_id):
    if 'file' not in request.files:
        return jsonify({'error': 'No file part'}), 400

    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No selected file'}), 400

    def progress_callback(status, stats):
        print(f"Import {status}: {stats.get('processed_elements', 0)}/{stats.get('total_elements', 0)}")

    result = data_manager.upload_ifc_file(project_id, file)

    if result is None:
        return jsonify({'error': 'Project not found'}), 404

    if 'error' in result:
        return jsonify(result), 500

    return jsonify({
        'success': True,
        'version': 'v2',
        **result
    })


@app.route('/api/projects/<int:project_id>/upload/schedule', methods=['POST'])
def upload_schedule(project_id):
    if 'file' not in request.files:
        return jsonify({'error': 'No file part'}), 400

    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No selected file'}), 400

    result = data_manager.upload_schedule_file(project_id, file)
    if result is None:
        return jsonify({'error': 'Project not found'}), 404

    if 'error' in result:
        return jsonify(result), 500

    return jsonify(result)


@app.route('/api/projects/<int:project_id>/elements', methods=['GET'])
def get_elements(project_id):
    category = request.args.get('category')
    level = request.args.get('level')
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 100, type=int)

    result = data_manager.get_elements_paginated(project_id, page, per_page, category, level)
    return jsonify({
        'total': result['total'],
        'page': result['page'],
        'per_page': result['per_page'],
        'total_pages': result['total_pages'],
        'elements': [serialize_model(e) for e in result['elements']]
    })


@app.route('/api/v2/projects/<int:project_id>/elements/stream', methods=['GET'])
def get_elements_stream(project_id):
    category = request.args.get('category')
    level = request.args.get('level')
    batch_size = request.args.get('batch_size', 100, type=int)

    all_elements = data_manager.list_elements(project_id, category, level)

    def generate_batches():
        for i in range(0, len(all_elements), batch_size):
            batch = all_elements[i:i + batch_size]
            yield json.dumps({
                'batch': i // batch_size + 1,
                'total_batches': (len(all_elements) + batch_size - 1) // batch_size,
                'elements': [serialize_model(e) for e in batch]
            }) + '\n'

    return app.response_class(
        generate_batches(),
        mimetype='application/json-seq'
    )


@app.route('/api/projects/<int:project_id>/elements/<int:element_id>', methods=['GET'])
def get_element(project_id, element_id):
    element = data_manager.get_element(element_id)
    if not element or element.project_id != project_id:
        return jsonify({'error': 'Element not found'}), 404
    return jsonify(serialize_model(element))


@app.route('/api/projects/<int:project_id>/elements/categories', methods=['GET'])
def get_element_categories(project_id):
    categories = data_manager.get_element_categories(project_id)
    return jsonify(categories)


@app.route('/api/projects/<int:project_id>/levels', methods=['GET'])
def get_project_levels(project_id):
    levels = data_manager.get_project_levels(project_id)
    return jsonify(levels)


@app.route('/api/projects/<int:project_id>/activities', methods=['GET'])
def get_activities(project_id):
    phase = request.args.get('phase')
    activities = data_manager.list_activities(project_id, phase)
    return jsonify([serialize_model(a) for a in activities])


@app.route('/api/projects/<int:project_id>/activities/<int:activity_id>', methods=['GET'])
def get_activity(project_id, activity_id):
    activity = data_manager.get_activity(activity_id)
    if not activity or activity.project_id != project_id:
        return jsonify({'error': 'Activity not found'}), 404
    return jsonify(serialize_model(activity))


@app.route('/api/v2/projects/<int:project_id>/mapping/auto', methods=['POST'])
def auto_map_v2(project_id):
    result = mapping_service.auto_map(project_id)
    if 'error' in result:
        return jsonify(result), 404
    return jsonify({
        'success': True,
        'version': 'v2',
        'code_matching_enabled': True,
        **result
    })


@app.route('/api/v2/projects/<int:project_id>/mapping/suggest/<int:element_id>', methods=['GET'])
def suggest_mappings(project_id, element_id):
    limit = request.args.get('limit', 5, type=int)
    suggestions = mapping_service.suggest_mappings(project_id, element_id, limit)
    return jsonify({
        'element_id': element_id,
        'suggestions': suggestions
    })


@app.route('/api/v2/projects/<int:project_id>/mapping/quality', methods=['GET'])
def mapping_quality(project_id):
    quality = mapping_service.analyze_mapping_quality(project_id)
    if 'error' in quality:
        return jsonify(quality), 404
    return jsonify({
        'version': 'v2',
        **quality
    })


@app.route('/api/projects/<int:project_id>/mapping/auto', methods=['POST'])
def auto_map(project_id):
    return auto_map_v2(project_id)


@app.route('/api/projects/<int:project_id>/mapping', methods=['POST'])
def manual_map(project_id):
    data = request.get_json() or {}
    element_id = data.get('element_id')
    activity_id = data.get('activity_id')
    confidence = data.get('confidence', 1.0)

    if not element_id or not activity_id:
        return jsonify({'error': 'element_id and activity_id are required'}), 400

    mapping = mapping_service.manual_map(project_id, element_id, activity_id, confidence)
    return jsonify(serialize_model(mapping)), 201


@app.route('/api/projects/<int:project_id>/mapping', methods=['GET'])
def get_mappings(project_id):
    mappings = mapping_service.get_project_mappings(project_id)
    return jsonify([{
        'id': m.id,
        'element_id': m.element_id,
        'activity_id': m.activity_id,
        'mapping_type': m.mapping_type,
        'confidence': m.confidence,
        'element_name': m.element.name if m.element else None,
        'activity_name': m.activity.name if m.activity else None,
    } for m in mappings])


@app.route('/api/mapping/<int:mapping_id>', methods=['DELETE'])
def delete_mapping(mapping_id):
    success = mapping_service.delete_mapping(mapping_id)
    if not success:
        return jsonify({'error': 'Mapping not found'}), 404
    return jsonify({'message': 'Mapping deleted successfully'})


@app.route('/api/v2/projects/<int:project_id>/4d', methods=['GET'])
def get_4d_data_v2(project_id):
    target_date_str = request.args.get('date')
    target_date = None

    if target_date_str:
        try:
            target_date = datetime.fromisoformat(target_date_str)
        except:
            return jsonify({'error': 'Invalid date format, use ISO format (YYYY-MM-DD)'}), 400

    data = mapping_service.get_4d_data(project_id, target_date)
    if 'error' in data:
        return jsonify(data), 404
    return jsonify({
        'version': 'v2',
        **data
    })


@app.route('/api/projects/<int:project_id>/4d', methods=['GET'])
def get_4d_data(project_id):
    return get_4d_data_v2(project_id)


@app.route('/api/v2/projects/<int:project_id>/4d/batch', methods=['POST'])
def get_4d_data_batch(project_id):
    data = request.get_json() or {}
    dates = data.get('dates', [])

    if not dates:
        return jsonify({'error': 'dates array is required'}), 400

    results = []
    for date_str in dates:
        try:
            target_date = datetime.fromisoformat(date_str)
            day_data = mapping_service.get_4d_data(project_id, target_date)
            if 'error' not in day_data:
                results.append({
                    'date': date_str,
                    'statistics': day_data['statistics']
                })
        except:
            continue

    return jsonify({
        'project_id': project_id,
        'batch_size': len(results),
        'data': results
    })


@app.route('/api/projects/<int:project_id>/timeline', methods=['GET'])
def get_timeline(project_id):
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    interval = request.args.get('interval', 1, type=int)

    data = mapping_service.get_timeline_data(project_id, start_date, end_date, interval)
    if 'error' in data:
        return jsonify(data), 404
    return jsonify(data)


@app.route('/api/projects/<int:project_id>/progress', methods=['POST'])
def add_progress_record(project_id):
    data = request.get_json() or {}
    element_id = data.get('element_id')
    activity_id = data.get('activity_id')
    status = data.get('status')
    progress_percent = data.get('progress_percent')
    notes = data.get('notes')

    if progress_percent is None and not status:
        return jsonify({'error': 'progress_percent or status is required'}), 400

    record = data_manager.add_progress_record(
        project_id, element_id, activity_id, status, progress_percent, notes
    )
    return jsonify(serialize_model(record)), 201


@app.route('/api/projects/<int:project_id>/analysis/summary', methods=['GET'])
def get_analysis_summary(project_id):
    result = analysis_service.get_project_summary(project_id)
    if 'error' in result:
        return jsonify(result), 404
    return jsonify(result)


@app.route('/api/projects/<int:project_id>/analysis/phase', methods=['GET'])
def get_analysis_phase(project_id):
    result = analysis_service.get_progress_by_phase(project_id)
    return jsonify(result)


@app.route('/api/projects/<int:project_id>/analysis/level', methods=['GET'])
def get_analysis_level(project_id):
    result = analysis_service.get_progress_by_level(project_id)
    return jsonify(result)


@app.route('/api/projects/<int:project_id>/analysis/category', methods=['GET'])
def get_analysis_category(project_id):
    result = analysis_service.get_progress_by_category(project_id)
    return jsonify(result)


@app.route('/api/projects/<int:project_id>/analysis/eva', methods=['GET'])
def get_analysis_eva(project_id):
    result = analysis_service.get_earned_value_analysis(project_id)
    if 'error' in result:
        return jsonify(result), 404
    return jsonify(result)


@app.route('/api/projects/<int:project_id>/analysis/report', methods=['GET'])
def get_report(project_id):
    report_type = request.args.get('type', 'summary')
    result = analysis_service.generate_progress_report(project_id, report_type)
    if 'error' in result:
        return jsonify(result), 404
    return jsonify(result)


@app.route('/api/projects/<int:project_id>/analysis/chart/<chart_type>', methods=['GET'])
def get_chart(project_id, chart_type):
    result = analysis_service.get_progress_chart_data(project_id, chart_type)
    if 'error' in result:
        return jsonify(result), 404
    return jsonify(result)


@app.route('/api/v2/projects/<int:project_id>/elements/codes/extract', methods=['POST'])
def extract_element_codes(project_id):
    data = request.get_json() or {}
    text = data.get('text', '')

    if not text:
        return jsonify({'error': 'text is required'}), 400

    codes = mapping_service.code_matcher.extract_codes(text)
    return jsonify({
        'text': text,
        'codes': list(codes),
        'normalized': [mapping_service.code_matcher.normalize_code(c) for c in codes]
    })


@app.route('/api/v2/projects/<int:project_id>/match/test', methods=['POST'])
def test_match(project_id):
    data = request.get_json() or {}
    element_id = data.get('element_id')
    activity_id = data.get('activity_id')

    if not element_id or not activity_id:
        return jsonify({'error': 'element_id and activity_id are required'}), 400

    element = data_manager.get_element(element_id)
    activity = data_manager.get_activity(activity_id)

    if not element or not activity:
        return jsonify({'error': 'Element or activity not found'}), 404

    match_result = mapping_service.code_matcher.match_element_to_activity(element, activity)
    return jsonify({
        'element': {
            'id': element.id,
            'name': element.name,
            'category': element.category,
            'level': element.level
        },
        'activity': {
            'id': activity.id,
            'name': activity.name,
            'phase': activity.phase
        },
        'match_details': match_result
    })


@app.route('/api/projects/<int:project_id>/init-sample', methods=['POST'])
def init_sample_data(project_id):
    project = data_manager.get_project(project_id)
    if not project:
        return jsonify({'error': 'Project not found'}), 404

    ifc_result = data_manager.import_ifc_elements(project_id)
    schedule_result = data_manager.import_schedule_activities(project_id)
    mapping_result = mapping_service.auto_map(project_id)

    return jsonify({
        'ifc_import': ifc_result,
        'schedule_import': schedule_result,
        'mapping': mapping_result,
        'version': 'v2'
    })


@app.route('/api/v2/gc', methods=['POST'])
def force_gc():
    import gc
    gc.collect()
    gc.collect(generation=2)

    memory_after = 0
    try:
        import psutil
        process = psutil.Process()
        memory_after = round(process.memory_info().rss / (1024 * 1024), 2)
    except ImportError:
        pass

    return jsonify({
        'success': True,
        'memory_after_gc_mb': memory_after
    })


@app.route('/api/v2/projects/<int:project_id>/conflicts/detect', methods=['POST'])
def detect_conflicts(project_id):
    project = data_manager.get_project(project_id)
    if not project:
        return jsonify({'error': 'Project not found'}), 404

    result = conflict_detector.detect_all_conflicts(project_id)
    return jsonify({
        'success': True,
        **result
    })


@app.route('/api/v2/projects/<int:project_id>/conflicts', methods=['GET'])
def get_conflicts(project_id):
    severity = request.args.get('severity')
    conflict_type = request.args.get('type')
    status = request.args.get('status')

    query = ConstructionConflict.query.filter_by(project_id=project_id)

    if severity:
        query = query.filter_by(severity=severity)
    if conflict_type:
        query = query.filter_by(conflict_type=conflict_type)
    if status:
        query = query.filter_by(status=status)

    conflicts = query.order_by(ConstructionConflict.detected_at.desc()).all()

    return jsonify([{
        'id': c.id,
        'type': c.conflict_type,
        'severity': c.severity,
        'status': c.status,
        'description': c.description,
        'element1_id': c.element1_id,
        'element2_id': c.element2_id,
        'activity1_id': c.activity1_id,
        'activity2_id': c.activity2_id,
        'time_start': c.conflict_time_start.isoformat() if c.conflict_time_start else None,
        'time_end': c.conflict_time_end.isoformat() if c.conflict_time_end else None,
        'location': c.location_data,
        'detected_at': c.detected_at.isoformat()
    } for c in conflicts])


@app.route('/api/v2/conflicts/<int:conflict_id>', methods=['PUT'])
def update_conflict(conflict_id):
    data = request.get_json() or {}
    conflict = ConstructionConflict.query.get(conflict_id)

    if not conflict:
        return jsonify({'error': 'Conflict not found'}), 404

    if 'status' in data:
        conflict.status = data['status']
    if 'resolution_notes' in data:
        conflict.resolution_notes = data['resolution_notes']
    if data.get('resolved'):
        conflict.resolved_at = datetime.utcnow()

    db.session.commit()
    return jsonify({'success': True, 'id': conflict_id})


@app.route('/api/v2/projects/<int:project_id>/conflicts/report', methods=['POST'])
def generate_conflict_report(project_id):
    report_type = request.args.get('type', 'full')

    report = conflict_report_generator.generate_report(project_id, report_type)
    return jsonify({
        'success': True,
        **report
    })


@app.route('/api/v2/projects/<int:project_id>/reports', methods=['GET'])
def get_reports(project_id):
    reports = ConflictReport.query.filter_by(
        project_id=project_id
    ).order_by(ConflictReport.generated_at.desc()).all()

    return jsonify([{
        'id': r.id,
        'report_type': r.report_type,
        'generated_at': r.generated_at.isoformat(),
        'total_conflicts': r.total_conflicts,
        'critical_conflicts': r.critical_conflicts,
        'high_conflicts': r.high_conflicts,
        'medium_conflicts': r.medium_conflicts,
        'low_conflicts': r.low_conflicts,
        'file_path': r.file_path
    } for r in reports])


@app.route('/api/v2/projects/<int:project_id>/keyframes', methods=['GET'])
def get_keyframes(project_id):
    keyframes = timeline_service.get_keyframes(project_id)
    return jsonify([{
        'id': k.id,
        'name': k.name,
        'description': k.description,
        'timestamp': k.timestamp.isoformat(),
        'frame_type': k.frame_type,
        'camera_data': k.camera_data,
        'created_by': k.created_by,
        'color': k.color
    } for k in keyframes])


@app.route('/api/v2/projects/<int:project_id>/keyframes', methods=['POST'])
def create_keyframe(project_id):
    data = request.get_json() or {}

    name = data.get('name')
    timestamp_str = data.get('timestamp')

    if not name or not timestamp_str:
        return jsonify({'error': 'name and timestamp are required'}), 400

    try:
        timestamp = datetime.fromisoformat(timestamp_str)
    except:
        return jsonify({'error': 'Invalid timestamp format'}), 400

    keyframe = timeline_service.create_keyframe(
        project_id,
        name,
        timestamp,
        description=data.get('description', ''),
        frame_type=data.get('frame_type', 'milestone'),
        camera_data=data.get('camera_data'),
        created_by=data.get('created_by'),
        color=data.get('color', '#FF9800')
    )

    return jsonify({
        'success': True,
        'id': keyframe.id,
        'name': keyframe.name
    }), 201


@app.route('/api/v2/keyframes/<int:keyframe_id>', methods=['DELETE'])
def delete_keyframe(keyframe_id):
    success = timeline_service.delete_keyframe(keyframe_id)
    if not success:
        return jsonify({'error': 'Keyframe not found'}), 404
    return jsonify({'success': True})


@app.route('/api/v2/users', methods=['POST'])
def create_or_get_user():
    data = request.get_json() or {}
    username = data.get('username')

    if not username:
        return jsonify({'error': 'username is required'}), 400

    user = user_manager.get_or_create_user(
        username,
        display_name=data.get('display_name'),
        email=data.get('email'),
        avatar_color=data.get('avatar_color')
    )

    return jsonify({
        'id': user.id,
        'username': user.username,
        'display_name': user.display_name,
        'avatar_color': user.avatar_color,
        'last_active': user.last_active.isoformat()
    })


@app.route('/api/v2/users', methods=['GET'])
def get_users():
    users = user_manager.get_active_users()
    return jsonify([{
        'id': u.id,
        'username': u.username,
        'display_name': u.display_name,
        'avatar_color': u.avatar_color,
        'last_active': u.last_active.isoformat()
    } for u in users])


@app.route('/api/v2/projects/<int:project_id>/views', methods=['GET'])
def get_project_views(project_id):
    views = view_sync_service.get_project_views(project_id)
    return jsonify(views)


@app.route('/api/v2/projects/<int:project_id>/views', methods=['POST'])
def update_view(project_id):
    data = request.get_json() or {}
    user_id = data.get('user_id')
    session_id = data.get('session_id', 'default')
    camera_data = data.get('camera_data')

    if not user_id or not camera_data:
        return jsonify({'error': 'user_id and camera_data are required'}), 400

    view_sync = view_sync_service.update_view(
        project_id, user_id, session_id, camera_data
    )

    return jsonify({'success': True, 'updated_at': view_sync.updated_at.isoformat()})


@app.route('/api/v2/projects/<int:project_id>/follow', methods=['POST'])
def follow_user(project_id):
    data = request.get_json() or {}
    user_id = data.get('user_id')
    session_id = data.get('session_id', 'default')
    follow_user_id = data.get('follow_user_id')

    if not user_id:
        return jsonify({'error': 'user_id is required'}), 400

    success = view_sync_service.set_follow(
        project_id, user_id, session_id, follow_user_id
    )

    return jsonify({
        'success': success,
        'is_following': follow_user_id is not None,
        'follow_user_id': follow_user_id
    })


@app.route('/api/v2/projects/<int:project_id>/annotations', methods=['GET'])
def get_annotations(project_id):
    element_id = request.args.get('element_id', type=int)
    include_resolved = request.args.get('include_resolved', 'false').lower() == 'true'

    annotations = annotation_service.get_annotations(
        project_id, element_id, include_resolved
    )
    return jsonify(annotations)


@app.route('/api/v2/projects/<int:project_id>/annotations', methods=['POST'])
def create_annotation(project_id):
    data = request.get_json() or {}
    user_id = data.get('user_id')
    content = data.get('content')

    if not user_id or not content:
        return jsonify({'error': 'user_id and content are required'}), 400

    annotation = annotation_service.create_annotation(
        project_id,
        user_id,
        content,
        element_id=data.get('element_id'),
        position=data.get('position'),
        annotation_type=data.get('annotation_type', 'comment'),
        is_public=data.get('is_public', True)
    )

    return jsonify({
        'success': True,
        'id': annotation.id,
        'created_at': annotation.created_at.isoformat()
    }), 201


@app.route('/api/v2/annotations/<int:annotation_id>/resolve', methods=['POST'])
def resolve_annotation(annotation_id):
    data = request.get_json() or {}
    user_id = data.get('user_id')

    if not user_id:
        return jsonify({'error': 'user_id is required'}), 400

    success = annotation_service.resolve_annotation(annotation_id, user_id)
    return jsonify({'success': success})


@app.route('/api/v2/annotations/<int:annotation_id>', methods=['DELETE'])
def delete_annotation(annotation_id):
    data = request.get_json() or {}
    user_id = data.get('user_id')

    if not user_id:
        return jsonify({'error': 'user_id is required'}), 400

    success = annotation_service.delete_annotation(annotation_id, user_id)
    if not success:
        return jsonify({'error': 'Annotation not found or permission denied'}), 404
    return jsonify({'success': True})


@app.route('/api/v2/projects/<int:project_id>/messages', methods=['GET'])
def get_messages(project_id):
    annotation_id = request.args.get('annotation_id', type=int)
    limit = request.args.get('limit', 100, type=int)

    messages = discussion_service.get_messages(project_id, annotation_id, limit)
    return jsonify(messages)


@app.route('/api/v2/projects/<int:project_id>/messages', methods=['POST'])
def send_message(project_id):
    data = request.get_json() or {}
    user_id = data.get('user_id')
    content = data.get('content')

    if not user_id or not content:
        return jsonify({'error': 'user_id and content are required'}), 400

    message = discussion_service.add_message(
        project_id,
        user_id,
        content,
        annotation_id=data.get('annotation_id'),
        message_type=data.get('message_type', 'text'),
        metadata=data.get('metadata')
    )

    return jsonify({
        'success': True,
        'id': message.id,
        'created_at': message.created_at.isoformat()
    }), 201


@app.route('/api/v2/projects/<int:project_id>/collaboration/sessions', methods=['GET'])
def get_collaboration_sessions(project_id):
    sessions = collaboration_session_service.get_active_sessions(project_id)
    return jsonify([{
        'id': s.id,
        'session_name': s.session_name,
        'host_user_id': s.host_user_id,
        'is_active': s.is_active,
        'created_at': s.created_at.isoformat()
    } for s in sessions])


@app.route('/api/v2/projects/<int:project_id>/collaboration/sessions', methods=['POST'])
def create_collaboration_session(project_id):
    data = request.get_json() or {}
    host_user_id = data.get('host_user_id')
    session_name = data.get('session_name')

    if not host_user_id:
        return jsonify({'error': 'host_user_id is required'}), 400

    session = collaboration_session_service.create_session(
        project_id, host_user_id, session_name
    )

    return jsonify({
        'success': True,
        'session_id': session.id,
        'session_name': session.session_name
    }), 201


@app.route('/api/v2/collaboration/sessions/<int:session_id>/end', methods=['POST'])
def end_collaboration_session(session_id):
    data = request.get_json() or {}
    user_id = data.get('user_id')

    if not user_id:
        return jsonify({'error': 'user_id is required'}), 400

    success = collaboration_session_service.end_session(session_id, user_id)
    if not success:
        return jsonify({'error': 'Session not found or permission denied'}), 404
    return jsonify({'success': True})


@app.route('/api/v2/projects/<int:project_id>/collaboration/state', methods=['GET'])
def get_collaboration_state(project_id):
    return jsonify({
        'views': view_sync_service.get_project_views(project_id),
        'annotations': annotation_service.get_annotations(project_id),
        'messages': discussion_service.get_messages(project_id)
    })


@app.route('/uploads/<filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)


@app.errorhandler(MemoryError)
def handle_memory_error(error):
    gc.collect()
    return jsonify({
        'error': 'Memory limit exceeded',
        'message': 'The server encountered a memory error. Please try with a smaller batch size or fewer elements.',
        'max_memory_mb': app.config['MAX_MEMORY_MB']
    }), 507


@app.errorhandler(413)
def handle_payload_too_large(error):
    return jsonify({
        'error': 'File too large',
        'message': f'Maximum file size is {app.config["MAX_CONTENT_LENGTH"] // (1024 * 1024)} MB'
    }), 413


with app.app_context():
    db.create_all()
    print("Database initialized successfully (v2)")


if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000, threaded=True)
