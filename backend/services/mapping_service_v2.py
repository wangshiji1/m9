import re
import json
from datetime import datetime, timedelta
from difflib import SequenceMatcher
from typing import List, Dict, Any, Optional, Tuple, Set
from collections import defaultdict

from models import db, BIMElement, ScheduleActivity, ElementScheduleMapping, Project


class CodeMatcher:
    def __init__(self):
        self.code_patterns = [
            (r'([A-Z]+-\d+[A-Z]?-\d+)', 'standard'),
            (r'([A-Z]+-\d+[A-Z]?)', 'simple_dash'),
            (r'([A-Z]{1,3}\d{3,8})', 'short'),
            (r'(\d{4,}-[A-Z0-9]{2,}-?\d*)', 'long'),
            (r'([A-Z]+-\d+-\d+)', 'hierarchical'),
            (r'(\d{2,}[A-Z]+\d+)', 'mixed'),
            (r'([A-Z]{2,}\d{2,}[A-Z]*)', 'alpha_numeric'),
            (r'([A-Z]-\d{2,}-[A-Z])', 'letter_dash_letter'),
            (r'\b([A-Z]-\d{2,})\b', 'single_letter_dash'),
        ]

        self.level_patterns = [
            r'(?:B|L|F|-)?(\d{1,2})(?:F|层|楼|FL|floor)',
            r'^[BL](\d{1,2})[\-_]?',
            r'[\-_](\d{1,2})[层楼]',
            r'^(\d{1,2})[层楼]',
            r'FL\s*(\d{1,2})',
            r'[Ff]loor\s*(\d{1,2})',
        ]

        self.element_type_mappings = {
            '墙': ['wall', 'w', '墙', '墙体', '剪力墙', '砌体墙'],
            '楼板': ['slab', 's', '板', '楼板', 'floor', '楼面板', '屋面板'],
            '柱': ['column', 'c', 'col', '柱', '柱子', '结构柱', '构造柱'],
            '梁': ['beam', 'b', '梁', '主梁', '次梁', '框梁'],
            '门': ['door', 'd', '门', '防火门', '防盗门'],
            '窗': ['window', 'win', 'w', '窗', '窗户', '玻璃窗', '幕墙'],
            '楼梯': ['stair', 'st', '楼梯', '楼梯间', '扶梯'],
            '基础': ['foundation', 'foot', '基础', '承台', '桩基础', '独立基础'],
            '屋面': ['roof', 'r', '屋面', '屋顶', '防水层'],
            '砌体': ['masonry', 'brick', '砌体', '砖墙', '砌块'],
            '装饰': ['decoration', 'decor', '装饰', '装修', '抹灰'],
            '机电': ['mechanical', 'electrical', 'plumbing', 'mep', '机电', '水电', '暖通'],
            '消防': ['fire', 'firefighting', '消防', '喷淋', '消火栓'],
        }

    def extract_codes(self, text: str) -> Set[str]:
        if not text:
            return set()

        codes = set()
        text_upper = str(text).upper()

        for pattern, _ in self.code_patterns:
            matches = re.findall(pattern, text_upper)
            codes.update(matches)

        tokens = re.split(r'[\s\-_/\[\](){}]+', text_upper)
        for token in tokens:
            if len(token) >= 4 and any(c.isdigit() for c in token) and any(c.isalpha() for c in token):
                codes.add(token)

        return codes

    def normalize_code(self, code: str) -> str:
        if not code:
            return ''
        code = str(code).upper().strip()
        code = re.sub(r'[\s\-_/\[\](){}]+', '-', code)
        code = re.sub(r'-+', '-', code).strip('-')
        return code

    def extract_level(self, text: str) -> Optional[str]:
        if not text:
            return None

        text_upper = str(text).upper()

        for pattern in self.level_patterns:
            match = re.search(pattern, text_upper)
            if match:
                level_num = match.group(1)
                if text_upper.startswith('B') or 'B' in text_upper[:3] or '地下' in str(text):
                    return f'B{level_num}层'
                else:
                    return f'{level_num}层'

        return None

    def extract_element_type(self, text: str) -> Optional[str]:
        if not text:
            return None

        text_lower = str(text).lower()

        for category, keywords in self.element_type_mappings.items():
            for keyword in keywords:
                if keyword.lower() in text_lower:
                    return category

        return None

    def calculate_code_similarity(self, code1: str, code2: str) -> float:
        if not code1 or not code2:
            return 0.0

        norm1 = self.normalize_code(code1)
        norm2 = self.normalize_code(code2)

        if norm1 == norm2:
            return 1.0

        if norm1 in norm2 or norm2 in norm1:
            return 0.8

        matcher = SequenceMatcher(None, norm1, norm2)
        similarity = matcher.ratio()

        if similarity > 0.9:
            return similarity * 0.95

        return similarity * 0.7

    def match_element_to_activity(self, element: BIMElement, activity: ScheduleActivity) -> Dict[str, Any]:
        element_text = f"{element.name} {element.ifc_id} {element.category or ''} {element.level or ''}"
        if element.properties:
            for key, value in element.properties.items():
                element_text += f" {key} {value}"

        activity_text = f"{activity.name} {activity.activity_id} {activity.description or ''} {activity.phase or ''}"

        element_codes = self.extract_codes(element_text)
        activity_codes = self.extract_codes(activity_text)

        code_match_score = 0.0
        matched_codes = []

        for e_code in element_codes:
            for a_code in activity_codes:
                sim = self.calculate_code_similarity(e_code, a_code)
                if sim > code_match_score:
                    code_match_score = sim
                    matched_codes = [e_code, a_code]
                if sim >= 0.9:
                    code_match_score = max(code_match_score, sim)

        element_level = element.level or self.extract_level(element.name)
        activity_level = self.extract_level(activity_text)

        level_match = 0.0
        if element_level and activity_level:
            if element_level == activity_level:
                level_match = 1.0
            else:
                level_match = 0.0

        element_type = element.category or self.extract_element_type(element.name)
        activity_type = self.extract_element_type(activity_text)

        type_match = 0.0
        if element_type and activity_type:
            if element_type == activity_type:
                type_match = 1.0
            else:
                type_match = 0.0
        elif element_type:
            if activity.phase:
                phase_type = self.extract_element_type(activity.phase)
                if phase_type == element_type:
                    type_match = 0.6

        name_similarity = SequenceMatcher(
            None,
            str(element.name or '').lower(),
            str(activity.name or '').lower()
        ).ratio()

        phase_keywords = {
            '基础工程': ['基础', '桩', '地基', '承台'],
            '地下结构': ['B1', 'B2', '地下', '-1', '-2'],
            '主体结构': ['主体', '结构', '层', '柱', '梁', '板', '墙'],
            '砌体工程': ['砌体', '砖', '墙', '门', '窗'],
            '屋面工程': ['屋面', '屋顶', '防水', '保温'],
            '外墙装饰': ['外墙', '外装', '幕墙', '涂料'],
            '室内装修': ['室内', '内装', '抹灰', '地面', '天花'],
            '机电安装': ['机电', '水电', '暖通', '管道', '线缆'],
            '消防工程': ['消防', '喷淋', '消火栓', '报警'],
            '室外配套': ['室外', '市政', '道路', '绿化'],
            '竣工验收': ['验收', '竣工', '交付'],
        }

        phase_match = 0.0
        if activity.phase:
            for phase_name, keywords in phase_keywords.items():
                if phase_name in activity.phase:
                    if element.category in keywords:
                        phase_match = 0.7
                        break
                    for kw in keywords:
                        if kw in str(element.name or '').lower():
                            phase_match = 0.5
                            break

        weights = {
            'code': 0.35,
            'level': 0.30,
            'type': 0.20,
            'name': 0.10,
            'phase': 0.05,
        }

        total_score = (
            code_match_score * weights['code'] +
            level_match * weights['level'] +
            type_match * weights['type'] +
            name_similarity * weights['name'] +
            phase_match * weights['phase']
        )

        match_details = {
            'total_score': round(total_score, 4),
            'code_score': round(code_match_score, 4),
            'level_score': round(level_match, 4),
            'type_score': round(type_match, 4),
            'name_score': round(name_similarity, 4),
            'phase_score': round(phase_match, 4),
            'element_codes': list(element_codes),
            'activity_codes': list(activity_codes),
            'matched_codes': matched_codes,
            'element_level': element_level,
            'activity_level': activity_level,
            'element_type': element_type,
            'activity_type': activity_type,
        }

        return match_details


class MappingServiceV2:
    def __init__(self):
        self.code_matcher = CodeMatcher()
        self.min_match_threshold = 0.3

    def auto_map(self, project_id: int) -> Dict[str, Any]:
        project = Project.query.get(project_id)
        if not project:
            return {'error': 'Project not found'}

        elements = BIMElement.query.filter_by(project_id=project_id).all()
        activities = ScheduleActivity.query.filter_by(project_id=project_id).all()

        if not elements or not activities:
            return {
                'error': 'Missing data',
                'total_elements': len(elements),
                'total_activities': len(activities)
            }

        ElementScheduleMapping.query.filter_by(project_id=project_id).delete()
        db.session.commit()

        activity_by_phase = defaultdict(list)
        for activity in activities:
            phase = activity.phase or '未分类'
            activity_by_phase[phase].append(activity)

        mappings = []
        batch_size = 50

        for idx, element in enumerate(elements):
            best_match = None
            best_score = self.min_match_threshold

            candidate_activities = activities
            element_type = element.category
            if element_type:
                phase_candidates = []
                for phase, acts in activity_by_phase.items():
                    phase_type = self.code_matcher.extract_element_type(phase)
                    if phase_type == element_type or element_type in phase:
                        phase_candidates.extend(acts)
                if phase_candidates:
                    candidate_activities = phase_candidates

            element_level = element.level
            if element_level:
                level_candidates = []
                for activity in candidate_activities:
                    activity_text = f"{activity.name} {activity.activity_id}"
                    act_level = self.code_matcher.extract_level(activity_text)
                    if act_level == element_level or not act_level:
                        level_candidates.append(activity)
                if level_candidates:
                    candidate_activities = level_candidates

            for activity in candidate_activities:
                match_result = self.code_matcher.match_element_to_activity(element, activity)
                if match_result['total_score'] > best_score:
                    best_score = match_result['total_score']
                    best_match = (activity, match_result)

            if best_match:
                activity, details = best_match
                mapping = ElementScheduleMapping(
                    project_id=project_id,
                    element_id=element.id,
                    activity_id=activity.id,
                    mapping_type='automatic_v2',
                    confidence=best_score
                )
                mappings.append(mapping)

            if len(mappings) >= batch_size:
                db.session.bulk_save_objects(mappings)
                db.session.flush()
                mappings = []

        if mappings:
            db.session.bulk_save_objects(mappings)

        db.session.commit()

        final_mappings = ElementScheduleMapping.query.filter_by(project_id=project_id).all()

        mapping_rate = len(final_mappings) / len(elements) if elements else 0

        return {
            'total_elements': len(elements),
            'total_activities': len(activities),
            'mapped_elements': len(final_mappings),
            'unmapped_elements': len(elements) - len(final_mappings),
            'mapping_rate': mapping_rate,
            'average_confidence': sum(m.confidence for m in final_mappings) / len(final_mappings) if final_mappings else 0,
            'mapping_version': 'v2',
            'threshold': self.min_match_threshold
        }

    def manual_map(self, project_id: int, element_id: int, activity_id: int, confidence: float = 1.0) -> ElementScheduleMapping:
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

    def delete_mapping(self, mapping_id: int) -> bool:
        mapping = ElementScheduleMapping.query.get(mapping_id)
        if mapping:
            db.session.delete(mapping)
            db.session.commit()
            return True
        return False

    def get_element_mappings(self, element_id: int) -> List[ElementScheduleMapping]:
        return ElementScheduleMapping.query.filter_by(element_id=element_id).all()

    def get_activity_mappings(self, activity_id: int) -> List[ElementScheduleMapping]:
        return ElementScheduleMapping.query.filter_by(activity_id=activity_id).all()

    def get_project_mappings(self, project_id: int) -> List[ElementScheduleMapping]:
        return ElementScheduleMapping.query.filter_by(project_id=project_id).all()

    def suggest_mappings(self, project_id: int, element_id: int, limit: int = 5) -> List[Dict[str, Any]]:
        element = BIMElement.query.get(element_id)
        if not element:
            return []

        activities = ScheduleActivity.query.filter_by(project_id=project_id).all()
        suggestions = []

        for activity in activities:
            match_result = self.code_matcher.match_element_to_activity(element, activity)
            if match_result['total_score'] >= self.min_match_threshold * 0.8:
                suggestions.append({
                    'activity_id': activity.id,
                    'activity_name': activity.name,
                    'score': match_result['total_score'],
                    'details': match_result
                })

        suggestions.sort(key=lambda x: x['score'], reverse=True)
        return suggestions[:limit]

    def analyze_mapping_quality(self, project_id: int) -> Dict[str, Any]:
        mappings = ElementScheduleMapping.query.filter_by(project_id=project_id).all()

        if not mappings:
            return {'error': 'No mappings found'}

        quality_distribution = {
            'excellent': 0,
            'good': 0,
            'fair': 0,
            'poor': 0,
        }

        for m in mappings:
            if m.confidence >= 0.8:
                quality_distribution['excellent'] += 1
            elif m.confidence >= 0.6:
                quality_distribution['good'] += 1
            elif m.confidence >= 0.4:
                quality_distribution['fair'] += 1
            else:
                quality_distribution['poor'] += 1

        by_type = defaultdict(lambda: {'total': 0, 'mapped': 0})
        elements = BIMElement.query.filter_by(project_id=project_id).all()
        for element in elements:
            cat = element.category or '其他'
            by_type[cat]['total'] += 1

        for m in mappings:
            if m.element and m.element.category:
                by_type[m.element.category]['mapped'] += 1

        by_level = defaultdict(lambda: {'total': 0, 'mapped': 0})
        for element in elements:
            level = element.level or '未知'
            by_level[level]['total'] += 1

        for m in mappings:
            if m.element and m.element.level:
                by_level[m.element.level]['mapped'] += 1

        high_conf = sum(1 for m in mappings if m.confidence >= 0.8)
        medium_conf = sum(1 for m in mappings if 0.5 <= m.confidence < 0.8)
        low_conf = sum(1 for m in mappings if m.confidence < 0.5)

        return {
            'total_mappings': len(mappings),
            'average_confidence': sum(m.confidence for m in mappings) / len(mappings),
            'quality_distribution': quality_distribution,
            'by_type': dict(by_type),
            'by_level': dict(by_level),
            'mapping_coverage': len(mappings) / len(elements) if elements else 0,
            'high_confidence': high_conf,
            'medium_confidence': medium_conf,
            'low_confidence': low_conf
        }

    def get_4d_data(self, project_id: int, target_date: Optional[datetime] = None) -> Dict[str, Any]:
        project = Project.query.get(project_id)
        if not project:
            return {'error': 'Project not found'}

        if target_date is None:
            target_date = datetime.utcnow()

        mappings = ElementScheduleMapping.query.filter_by(project_id=project_id).all()

        elements_4d = []
        batch_size = 100

        for idx, mapping in enumerate(mappings):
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
                'progress': round(progress, 2),
                'confidence': mapping.confidence,
                'mapping_type': mapping.mapping_type
            })

        statistics = {
            'total': len(elements_4d),
            'not_started': sum(1 for e in elements_4d if e['status'] == 'not_started'),
            'in_progress': sum(1 for e in elements_4d if e['status'] == 'in_progress'),
            'completed': sum(1 for e in elements_4d if e['status'] == 'completed')
        }

        return {
            'project_id': project_id,
            'target_date': target_date.isoformat(),
            'elements': elements_4d,
            'statistics': statistics,
            'mapping_version': 'v2'
        }

    def _calculate_element_status(self, element, activity, target_date: datetime) -> str:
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

    def _calculate_element_progress(self, activity, target_date: datetime) -> float:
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

    def get_timeline_data(self, project_id: int, start_date: Optional[datetime] = None,
                         end_date: Optional[datetime] = None, interval_days: int = 1) -> Dict[str, Any]:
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

        mappings = ElementScheduleMapping.query.filter_by(project_id=project_id).all()
        element_activities = [(m.element, m.activity) for m in mappings if m.element and m.activity]

        timeline = []
        current_date = start_date

        while current_date <= end_date:
            completed = 0
            in_progress = 0
            not_started = 0

            for element, activity in element_activities:
                status = self._calculate_element_status(element, activity, current_date)
                if status == 'completed':
                    completed += 1
                elif status == 'in_progress':
                    in_progress += 1
                else:
                    not_started += 1

            total = completed + in_progress + not_started
            progress_percent = ((completed + in_progress * 0.5) / total * 100) if total > 0 else 0

            timeline.append({
                'date': current_date.isoformat(),
                'completed': completed,
                'in_progress': in_progress,
                'not_started': not_started,
                'total': total,
                'progress_percent': round(progress_percent, 2)
            })

            current_date += timedelta(days=interval_days)

        return {
            'project_id': project_id,
            'start_date': start_date.isoformat(),
            'end_date': end_date.isoformat(),
            'interval_days': interval_days,
            'timeline': timeline,
            'mapping_version': 'v2'
        }
