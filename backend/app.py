import os
import sys
from datetime import datetime
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS

sys.path.insert(0, os.path.dirname(__file__))

from models import db, Project, BIMElement, ScheduleActivity, ElementScheduleMapping
from services.data_manager import DataManager
from services.mapping_service import MappingService
from services.analysis_service import AnalysisService

app = Flask(__name__)
CORS(app)

basedir = os.path.abspath(os.path.dirname(__file__))
app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{os.path.join(basedir, "bim4d.db")}'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['MAX_CONTENT_LENGTH'] = 500 * 1024 * 1024
app.config['UPLOAD_FOLDER'] = os.path.join(basedir, 'uploads')

db.init_app(app)

data_manager = DataManager(app.config['UPLOAD_FOLDER'])
mapping_service = MappingService()
analysis_service = AnalysisService()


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
    return jsonify({'status': 'ok', 'timestamp': datetime.utcnow().isoformat()})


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

    return jsonify(result)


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

    return jsonify(result)


@app.route('/api/projects/<int:project_id>/elements', methods=['GET'])
def get_elements(project_id):
    category = request.args.get('category')
    level = request.args.get('level')

    elements = data_manager.list_elements(project_id, category, level)
    return jsonify([serialize_model(e) for e in elements])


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


@app.route('/api/projects/<int:project_id>/mapping/auto', methods=['POST'])
def auto_map(project_id):
    result = mapping_service.auto_map(project_id)
    if 'error' in result:
        return jsonify(result), 404
    return jsonify(result)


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


@app.route('/api/projects/<int:project_id>/4d', methods=['GET'])
def get_4d_data(project_id):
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
    return jsonify(data)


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
        'mapping': mapping_result
    })


@app.route('/uploads/<filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)


with app.app_context():
    db.create_all()
    print("Database initialized successfully")


if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
