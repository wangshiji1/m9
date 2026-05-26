import os
from werkzeug.utils import secure_filename
from datetime import datetime

from models import db, Project, BIMElement, ScheduleActivity, ElementScheduleMapping, ProgressRecord
from utils.ifc_parser import IFCParser
from utils.excel_parser import ExcelScheduleParser


class DataManager:
    def __init__(self, upload_folder='uploads'):
        self.upload_folder = upload_folder
        os.makedirs(upload_folder, exist_ok=True)

    def create_project(self, name, description=None):
        project = Project(
            name=name,
            description=description,
            created_at=datetime.utcnow()
        )
        db.session.add(project)
        db.session.commit()
        return project

    def get_project(self, project_id):
        return Project.query.get(project_id)

    def list_projects(self):
        return Project.query.order_by(Project.created_at.desc()).all()

    def update_project(self, project_id, **kwargs):
        project = self.get_project(project_id)
        if not project:
            return None
        for key, value in kwargs.items():
            if hasattr(project, key):
                setattr(project, key, value)
        db.session.commit()
        return project

    def delete_project(self, project_id):
        project = self.get_project(project_id)
        if project:
            db.session.delete(project)
            db.session.commit()
            return True
        return False

    def upload_ifc_file(self, project_id, file):
        project = self.get_project(project_id)
        if not project:
            return None

        filename = secure_filename(f"project_{project_id}_{file.filename}")
        filepath = os.path.join(self.upload_folder, filename)
        file.save(filepath)

        project.ifc_file_path = filepath
        db.session.commit()

        return self.import_ifc_elements(project_id, filepath)

    def import_ifc_elements(self, project_id, ifc_file_path=None):
        project = self.get_project(project_id)
        if not project:
            return {'error': 'Project not found'}

        parser = IFCParser(ifc_file_path or project.ifc_file_path)
        elements_data = parser.parse(project_id)

        existing_ids = {e.ifc_id: e for e in BIMElement.query.filter_by(project_id=project_id).all()}

        for elem_data in elements_data:
            ifc_id = elem_data['ifc_id']
            if ifc_id in existing_ids:
                elem = existing_ids[ifc_id]
                for key, value in elem_data.items():
                    if key != 'project_id' and key != 'ifc_id':
                        setattr(elem, key, value)
            else:
                elem = BIMElement(**elem_data)
                db.session.add(elem)

        db.session.commit()

        return {
            'imported': len(elements_data),
            'updated': len([e for e in elements_data if e['ifc_id'] in existing_ids]),
            'created': len([e for e in elements_data if e['ifc_id'] not in existing_ids])
        }

    def upload_schedule_file(self, project_id, file):
        project = self.get_project(project_id)
        if not project:
            return None

        filename = secure_filename(f"project_{project_id}_{file.filename}")
        filepath = os.path.join(self.upload_folder, filename)
        file.save(filepath)

        project.schedule_file_path = filepath
        db.session.commit()

        return self.import_schedule_activities(project_id, filepath)

    def import_schedule_activities(self, project_id, excel_file_path=None):
        project = self.get_project(project_id)
        if not project:
            return {'error': 'Project not found'}

        parser = ExcelScheduleParser(excel_file_path or project.schedule_file_path)
        activities_data = parser.parse(project_id)

        existing_ids = {a.activity_id: a for a in ScheduleActivity.query.filter_by(project_id=project_id).all()}

        for act_data in activities_data:
            activity_id = act_data['activity_id']
            if activity_id in existing_ids:
                act = existing_ids[activity_id]
                for key, value in act_data.items():
                    if key != 'project_id' and key != 'activity_id':
                        setattr(act, key, value)
            else:
                act = ScheduleActivity(**act_data)
                db.session.add(act)

        db.session.commit()

        return {
            'imported': len(activities_data),
            'updated': len([a for a in activities_data if a['activity_id'] in existing_ids]),
            'created': len([a for a in activities_data if a['activity_id'] not in existing_ids])
        }

    def list_elements(self, project_id, category=None, level=None):
        query = BIMElement.query.filter_by(project_id=project_id)
        if category:
            query = query.filter_by(category=category)
        if level:
            query = query.filter_by(level=level)
        return query.all()

    def get_element(self, element_id):
        return BIMElement.query.get(element_id)

    def list_activities(self, project_id, phase=None):
        query = ScheduleActivity.query.filter_by(project_id=project_id).order_by(ScheduleActivity.start_date)
        if phase:
            query = query.filter_by(phase=phase)
        return query.all()

    def get_activity(self, activity_id):
        return ScheduleActivity.query.get(activity_id)

    def add_progress_record(self, project_id, element_id=None, activity_id=None, status=None, progress_percent=None, notes=None):
        record = ProgressRecord(
            project_id=project_id,
            element_id=element_id,
            activity_id=activity_id,
            status=status,
            progress_percent=progress_percent,
            notes=notes,
            record_date=datetime.utcnow()
        )
        db.session.add(record)

        if activity_id and progress_percent is not None:
            activity = self.get_activity(activity_id)
            if activity:
                activity.progress = progress_percent
                activity.status = self._calculate_status(progress_percent)

        if element_id and progress_percent is not None:
            element = self.get_element(element_id)
            if element:
                for mapping in element.mappings:
                    mapping.activity.progress = progress_percent
                    mapping.activity.status = self._calculate_status(progress_percent)

        db.session.commit()
        return record

    def _calculate_status(self, progress):
        if progress <= 0:
            return 'not_started'
        elif progress >= 100:
            return 'completed'
        else:
            return 'in_progress'

    def get_element_categories(self, project_id):
        from sqlalchemy import func
        result = db.session.query(
            BIMElement.category,
            func.count(BIMElement.id),
            func.sum(BIMElement.volume)
        ).filter_by(project_id=project_id).group_by(BIMElement.category).all()

        return [
            {
                'category': r[0],
                'count': r[1],
                'total_volume': r[2] or 0
            }
            for r in result
        ]

    def get_project_levels(self, project_id):
        from sqlalchemy import func, distinct
        levels = db.session.query(distinct(BIMElement.level)).filter_by(project_id=project_id).all()
        return [l[0] for l in levels if l[0]]
