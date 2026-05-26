from datetime import datetime, timedelta
from models import db, BIMElement, ScheduleActivity, ElementScheduleMapping, Project


class MappingService:
    def __init__(self):
        self.level_keywords = ['B1', 'B2', '-1', '-2', '1层', '2层', '3层', '4层', '5层', '6层', '7层', '8层', '9层', '10层', '地下', '一层', '二层', '三层']
        self.category_keywords = {
            '墙': ['wall', '墙', '墙体'],
            '楼板': ['slab', '板', '楼板', 'floor'],
            '柱': ['column', '柱', '柱子'],
            '梁': ['beam', '梁'],
            '门': ['door', '门'],
            '窗': ['window', '窗'],
            '楼梯': ['stair', '楼梯'],
            '基础': ['foundation', '基础', 'footing'],
            '屋面': ['roof', '屋面', '屋顶'],
            '砌体': ['masonry', '砌体', '砖'],
            '装饰': ['decoration', '装饰', '装修'],
            '机电': ['mechanical', 'electrical', 'plumbing', '机电', '水电'],
            '消防': ['fire', '消防'],
        }

    def auto_map(self, project_id):
        project = Project.query.get(project_id)
        if not project:
            return {'error': 'Project not found'}

        elements = BIMElement.query.filter_by(project_id=project_id).all()
        activities = ScheduleActivity.query.filter_by(project_id=project_id).all()

        ElementScheduleMapping.query.filter_by(project_id=project_id).delete()
        db.session.commit()

        mappings = []

        for element in elements:
            best_match = None
            best_score = 0

            for activity in activities:
                score = self._calculate_match_score(element, activity)
                if score > best_score:
                    best_score = score
                    best_match = activity

            if best_match and best_score >= 0.3:
                mapping = ElementScheduleMapping(
                    project_id=project_id,
                    element_id=element.id,
                    activity_id=best_match.id,
                    mapping_type='automatic',
                    confidence=best_score
                )
                mappings.append(mapping)
                db.session.add(mapping)

        db.session.commit()

        return {
            'total_elements': len(elements),
            'total_activities': len(activities),
            'mapped_elements': len(mappings),
            'unmapped_elements': len(elements) - len(mappings),
            'average_confidence': sum(m.confidence for m in mappings) / len(mappings) if mappings else 0
        }

    def _calculate_match_score(self, element, activity):
        score = 0.0
        weight = {
            'level': 0.4,
            'category': 0.4,
            'name': 0.2
        }

        if element.level and activity.name:
            level_match = self._match_level(element.level, activity.name)
            score += level_match * weight['level']

        if element.category and activity.name:
            category_match = self._match_category(element.category, activity.name, activity.phase)
            score += category_match * weight['category']

        if element.name and activity.name:
            name_match = self._match_name(element.name, activity.name)
            score += name_match * weight['name']

        return score

    def _match_level(self, element_level, activity_name):
        if not element_level or not activity_name:
            return 0.0

        element_level = str(element_level).lower()
        activity_name = str(activity_name).lower()

        for keyword in self.level_keywords:
            keyword_lower = keyword.lower()
            if keyword_lower in element_level and keyword_lower in activity_name:
                return 1.0

        level_nums = []
        for s in element_level:
            if s.isdigit():
                level_nums.append(s)
        if level_nums:
            level_num = ''.join(level_nums)
            if level_num in activity_name:
                return 0.7

        return 0.0

    def _match_category(self, element_category, activity_name, activity_phase):
        if not element_category:
            return 0.0

        element_category = str(element_category).lower()
        activity_name = str(activity_name).lower()
        activity_phase = str(activity_phase or '').lower()

        for category, keywords in self.category_keywords.items():
            if category.lower() in element_category:
                for keyword in keywords:
                    if keyword in activity_name or keyword in activity_phase:
                        return 1.0

        phase_category_map = {
            '基础工程': ['基础', '桩', '地基'],
            '主体结构': ['柱', '梁', '墙', '板', '楼板'],
            '砌体工程': ['墙', '门', '窗'],
            '屋面工程': ['屋面', '屋顶'],
            '外墙装饰': ['墙', '窗'],
            '室内装修': ['门', '墙', '楼板'],
            '机电安装': ['机电'],
            '消防工程': ['消防'],
        }

        for phase, categories in phase_category_map.items():
            if phase in activity_phase and element_category in categories:
                return 0.6

        return 0.0

    def _match_name(self, element_name, activity_name):
        if not element_name or not activity_name:
            return 0.0

        element_name = str(element_name).lower()
        activity_name = str(activity_name).lower()

        common_chars = set(element_name) & set(activity_name)
        if len(common_chars) > 0:
            return min(0.3, len(common_chars) / max(len(element_name), len(activity_name)))

        return 0.0

    def manual_map(self, project_id, element_id, activity_id, confidence=1.0):
        existing = ElementScheduleMapping.query.filter_by(
            project_id=project_id,
            element_id=element_id,
            activity_id=activity_id
        ).first()

        if existing:
            existing.confidence = confidence
            existing.mapping_type = 'manual'
            mapping = existing
        else:
            mapping = ElementScheduleMapping(
                project_id=project_id,
                element_id=element_id,
                activity_id=activity_id,
                mapping_type='manual',
                confidence=confidence
            )
            db.session.add(mapping)

        db.session.commit()
        return mapping

    def delete_mapping(self, mapping_id):
        mapping = ElementScheduleMapping.query.get(mapping_id)
        if mapping:
            db.session.delete(mapping)
            db.session.commit()
            return True
        return False

    def get_element_mappings(self, element_id):
        return ElementScheduleMapping.query.filter_by(element_id=element_id).all()

    def get_activity_mappings(self, activity_id):
        return ElementScheduleMapping.query.filter_by(activity_id=activity_id).all()

    def get_project_mappings(self, project_id):
        return ElementScheduleMapping.query.filter_by(project_id=project_id).all()

    def get_4d_data(self, project_id, target_date=None):
        project = Project.query.get(project_id)
        if not project:
            return {'error': 'Project not found'}

        if target_date is None:
            target_date = datetime.utcnow()

        mappings = ElementScheduleMapping.query.filter_by(project_id=project_id).all()

        elements_4d = []

        for mapping in mappings:
            element = mapping.element
            activity = mapping.activity

            if not element or not activity:
                continue

            status = self._calculate_element_status(element, activity, target_date)
            progress = self._calculate_element_progress(activity, target_date)

            elements_4d.append({
                'element_id': element.id,
                'ifc_id': element.ifc_id,
                'name': element.name,
                'category': element.category,
                'level': element.level,
                'activity_id': activity.id,
                'activity_name': activity.name,
                'phase': activity.phase,
                'start_date': activity.start_date.isoformat() if activity.start_date else None,
                'end_date': activity.end_date.isoformat() if activity.end_date else None,
                'status': status,
                'progress': progress,
                'confidence': mapping.confidence
            })

        return {
            'project_id': project_id,
            'target_date': target_date.isoformat(),
            'elements': elements_4d,
            'statistics': {
                'total': len(elements_4d),
                'not_started': sum(1 for e in elements_4d if e['status'] == 'not_started'),
                'in_progress': sum(1 for e in elements_4d if e['status'] == 'in_progress'),
                'completed': sum(1 for e in elements_4d if e['status'] == 'completed')
            }
        }

    def _calculate_element_status(self, element, activity, target_date):
        if not activity.start_date or not activity.end_date:
            return 'not_started'

        if activity.progress >= 100:
            return 'completed'
        if activity.progress > 0:
            return 'in_progress'

        if target_date < activity.start_date:
            return 'not_started'
        elif target_date > activity.end_date:
            return 'completed'
        else:
            return 'in_progress'

    def _calculate_element_progress(self, activity, target_date):
        if activity.progress is not None and activity.progress > 0:
            return activity.progress

        if not activity.start_date or not activity.end_date:
            return 0.0

        total_duration = (activity.end_date - activity.start_date).total_seconds()
        if total_duration <= 0:
            return 100.0

        elapsed = (target_date - activity.start_date).total_seconds()
        progress = (elapsed / total_duration) * 100
        return max(0.0, min(100.0, progress))

    def get_timeline_data(self, project_id, start_date=None, end_date=None, interval_days=1):
        project = Project.query.get(project_id)
        if not project:
            return {'error': 'Project not found'}

        activities = ScheduleActivity.query.filter_by(project_id=project_id).order_by(ScheduleActivity.start_date).all()

        if not activities:
            return {'timeline': [], 'statistics': {}}

        if not start_date:
            start_date = min(a.start_date for a in activities if a.start_date)
        if not end_date:
            end_date = max(a.end_date for a in activities if a.end_date)

        if isinstance(start_date, str):
            start_date = datetime.fromisoformat(start_date)
        if isinstance(end_date, str):
            end_date = datetime.fromisoformat(end_date)

        timeline = []
        current_date = start_date

        mappings = ElementScheduleMapping.query.filter_by(project_id=project_id).all()

        while current_date <= end_date:
            day_data = self._get_day_snapshot(project_id, current_date, mappings)
            timeline.append(day_data)
            current_date += timedelta(days=interval_days)

        return {
            'project_id': project_id,
            'start_date': start_date.isoformat(),
            'end_date': end_date.isoformat(),
            'interval_days': interval_days,
            'timeline': timeline
        }

    def _get_day_snapshot(self, project_id, target_date, mappings):
        completed = 0
        in_progress = 0
        not_started = 0

        for mapping in mappings:
            activity = mapping.activity
            if not activity:
                continue

            status = self._calculate_element_status(mapping.element, activity, target_date)
            if status == 'completed':
                completed += 1
            elif status == 'in_progress':
                in_progress += 1
            else:
                not_started += 1

        total = completed + in_progress + not_started
        progress_percent = ((completed + in_progress * 0.5) / total * 100) if total > 0 else 0

        return {
            'date': target_date.isoformat(),
            'completed': completed,
            'in_progress': in_progress,
            'not_started': not_started,
            'total': total,
            'progress_percent': round(progress_percent, 2)
        }
