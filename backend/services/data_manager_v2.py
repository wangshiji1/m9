import os
import gc
from werkzeug.utils import secure_filename
from datetime import datetime
from typing import List, Dict, Any, Optional, Tuple

from models import db, Project, BIMElement, ScheduleActivity, ElementScheduleMapping, ProgressRecord
from utils.ifc_parser_v2 import StreamIFCParser, MemoryMonitor
from utils.excel_parser import ExcelScheduleParser


class DataManagerV2:
    def __init__(self, upload_folder='uploads'):
        self.upload_folder = upload_folder
        os.makedirs(upload_folder, exist_ok=True)
        self.batch_size = 100
        self.max_memory_mb = 512.0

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

        return self.import_ifc_elements_v2(project_id, filepath)

    def import_ifc_elements_v2(self, project_id, ifc_file_path=None, element_count=None):
        project = self.get_project(project_id)
        if not project:
            return {'error': 'Project not found'}

        stats = {
            'imported': 0,
            'updated': 0,
            'created': 0,
            'skipped': 0,
            'batches': 0,
            'total_elements': 0,
            'batches_processed': 0,
            'gc_runs': 0,
            'peak_memory_mb': 0.0,
            'processing_time': 0.0,
            'import_time_ms': 0
        }

        start_time = datetime.utcnow()
        gc_count = 0

        try:
            parser = StreamIFCParser(
                ifc_file_path or project.ifc_file_path,
                batch_size=self.batch_size,
                max_memory_mb=self.max_memory_mb
            )

            existing_ids = self._get_existing_element_ids(project_id)
            batch_num = 0

            for batch_data in parser.parse_stream(project_id, element_count=element_count):
                batch_num += 1
                batch_result = self._process_element_batch(project_id, batch_data, existing_ids)
                stats['imported'] += batch_result['processed']
                stats['updated'] += batch_result['updated']
                stats['created'] += batch_result['created']
                stats['skipped'] += batch_result['skipped']
                stats['batches'] += 1
                stats['batches_processed'] = batch_num

                current_memory = MemoryMonitor.get_memory_usage()
                if current_memory > stats['peak_memory_mb']:
                    stats['peak_memory_mb'] = current_memory

                if current_memory > self.max_memory_mb:
                    db.session.flush()
                    MemoryMonitor.force_gc()
                    gc_count += 1
                    stats['gc_runs'] = gc_count

            parser_stats = parser.get_stats()
            stats['skipped'] += parser_stats.get('skipped_elements', 0)
            stats['peak_memory_mb'] = max(stats['peak_memory_mb'], parser_stats.get('peak_memory_mb', 0))
            stats['total_elements'] = parser_stats.get('total_elements', stats['imported'])

            db.session.commit()

        except MemoryError:
            db.session.rollback()
            MemoryMonitor.force_gc()
            return {'error': 'Memory overflow during import', 'stats': stats}
        except Exception as e:
            db.session.rollback()
            raise e

        end_time = datetime.utcnow()
        stats['import_time_ms'] = int((end_time - start_time).total_seconds() * 1000)
        stats['processing_time'] = (end_time - start_time).total_seconds()

        return stats

    def _get_existing_element_ids(self, project_id: int) -> Dict[str, BIMElement]:
        elements = BIMElement.query.filter_by(project_id=project_id).all()
        return {e.ifc_id: e for e in elements}

    def _process_element_batch(self, project_id: int, batch_data: List[Dict], existing_ids: Dict[str, BIMElement]) -> Dict[str, int]:
        result = {
            'processed': 0,
            'updated': 0,
            'created': 0,
            'skipped': 0
        }

        new_elements = []

        for elem_data in batch_data:
            ifc_id = elem_data.get('ifc_id')
            if not ifc_id:
                result['skipped'] += 1
                continue

            if ifc_id in existing_ids:
                elem = existing_ids[ifc_id]
                for key, value in elem_data.items():
                    if key not in ('project_id', 'ifc_id'):
                        setattr(elem, key, value)
                result['updated'] += 1
            else:
                new_elements.append(BIMElement(**elem_data))
                result['created'] += 1

            result['processed'] += 1

        if new_elements:
            db.session.bulk_save_objects(new_elements)

        return result

    def upload_schedule_file(self, project_id, file):
        project = self.get_project(project_id)
        if not project:
            return None

        filename = secure_filename(f"project_{project_id}_{file.filename}")
        filepath = os.path.join(self.upload_folder, filename)
        file.save(filepath)

        project.schedule_file_path = filepath
        db.session.commit()

        return self.import_schedule_activities_v2(project_id, filepath)

    def import_schedule_activities_v2(self, project_id, excel_file_path=None, activity_count=None):
        project = self.get_project(project_id)
        if not project:
            return {'error': 'Project not found'}

        parser = ExcelScheduleParser(excel_file_path or project.schedule_file_path)
        activities_data = parser.parse(project_id, activity_count=activity_count)

        stats = {
            'imported': 0,
            'updated': 0,
            'created': 0
        }

        try:
            existing_ids = {a.activity_id: a for a in ScheduleActivity.query.filter_by(project_id=project_id).all()}
            new_activities = []

            for act_data in activities_data:
                activity_id = act_data.get('activity_id')
                if not activity_id:
                    continue

                if activity_id in existing_ids:
                    act = existing_ids[activity_id]
                    for key, value in act_data.items():
                        if key not in ('project_id', 'activity_id'):
                            setattr(act, key, value)
                    stats['updated'] += 1
                else:
                    new_activities.append(ScheduleActivity(**act_data))
                    stats['created'] += 1
                stats['imported'] += 1

            if new_activities:
                db.session.bulk_save_objects(new_activities)

            db.session.commit()

        except Exception as e:
            db.session.rollback()
            raise e

        stats['imported'] = len(activities_data)
        return stats

    def import_ifc_elements(self, project_id, ifc_file_path=None):
        return self.import_ifc_elements_v2(project_id, ifc_file_path)

    def import_schedule_activities(self, project_id, excel_file_path=None, activity_count=None):
        return self.import_schedule_activities_v2(project_id, excel_file_path, activity_count)

    def list_elements(self, project_id, category=None, level=None, page=None, per_page=None):
        query = BIMElement.query.filter_by(project_id=project_id)
        if category:
            query = query.filter_by(category=category)
        if level:
            query = query.filter_by(level=level)

        if page and per_page:
            return query.offset((page - 1) * per_page).limit(per_page).all()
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

    def get_elements_paginated(self, project_id, page=1, per_page=50, category=None, level=None, status=None):
        from sqlalchemy import case

        query = BIMElement.query.filter_by(project_id=project_id)

        if category:
            query = query.filter_by(category=category)
        if level:
            query = query.filter_by(level=level)

        total = query.count()
        elements = query.offset((page - 1) * per_page).limit(per_page).all()

        return {
            'total': total,
            'page': page,
            'per_page': per_page,
            'total_pages': (total + per_page - 1) // per_page,
            'elements': elements
        }
