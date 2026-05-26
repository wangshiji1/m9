import os
import sys
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional, Tuple
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from models import (
    db, BIMElement, ScheduleActivity, ElementScheduleMapping,
    ConstructionConflict, ConflictReport, TimelineKeyframe
)


class BoundingBox:
    def __init__(self, min_x: float, min_y: float, min_z: float,
                 max_x: float, max_y: float, max_z: float):
        self.min_x = min_x
        self.min_y = min_y
        self.min_z = min_z
        self.max_x = max_x
        self.max_y = max_y
        self.max_z = max_z

    def intersects(self, other: 'BoundingBox') -> bool:
        return (self.min_x <= other.max_x and self.max_x >= other.min_x and
                self.min_y <= other.max_y and self.max_y >= other.min_y and
                self.min_z <= other.max_z and self.max_z >= other.min_z)

    def volume(self) -> float:
        return ((self.max_x - self.min_x) *
                (self.max_y - self.min_y) *
                (self.max_z - self.min_z))

    def intersection_volume(self, other: 'BoundingBox') -> float:
        if not self.intersects(other):
            return 0.0
        return ((min(self.max_x, other.max_x) - max(self.min_x, other.min_x)) *
                (min(self.max_y, other.max_y) - max(self.min_y, other.min_y)) *
                (min(self.max_z, other.max_z) - max(self.min_z, other.min_z)))


class ConflictDetector:
    def __init__(self):
        self.spatial_tolerance = 0.1
        self.time_tolerance_days = 0

    def get_element_bounding_box(self, element: BIMElement) -> Optional[BoundingBox]:
        if not element.geometry_data:
            return None

        try:
            geom = element.geometry_data
            pos = geom.get('position', {})
            dim = geom.get('dimensions', {})

            x = pos.get('x', 0)
            y = pos.get('y', 0)
            z = pos.get('z', 0)
            w = dim.get('width', 2.0)
            h = dim.get('height', 3.0)
            d = dim.get('depth', 1.0)

            return BoundingBox(
                min_x=x - w/2 - self.spatial_tolerance,
                min_y=y - d/2 - self.spatial_tolerance,
                min_z=z - self.spatial_tolerance,
                max_x=x + w/2 + self.spatial_tolerance,
                max_y=y + d/2 + self.spatial_tolerance,
                max_z=z + h + self.spatial_tolerance
            )
        except:
            return None

    def check_time_overlap(self, act1: ScheduleActivity, act2: ScheduleActivity) -> Tuple[bool, Optional[datetime], Optional[datetime]]:
        if not act1.start_date or not act1.end_date or not act2.start_date or not act2.end_date:
            return False, None, None

        tol = timedelta(days=self.time_tolerance_days)
        s1 = act1.start_date - tol
        e1 = act1.end_date + tol
        s2 = act2.start_date - tol
        e2 = act2.end_date + tol

        if s1 > e2 or s2 > e1:
            return False, None, None

        overlap_start = max(s1, s2)
        overlap_end = min(e1, e2)
        return True, overlap_start, overlap_end

    def detect_spatial_conflicts(self, project_id: int) -> List[Dict[str, Any]]:
        conflicts = []

        mappings = ElementScheduleMapping.query.filter_by(project_id=project_id).all()
        element_activities = {}

        for m in mappings:
            if m.element_id not in element_activities:
                element_activities[m.element_id] = []
            element_activities[m.element_id].append(m.activity)

        elements = BIMElement.query.filter_by(project_id=project_id).all()
        element_boxes = {}

        for element in elements:
            bbox = self.get_element_bounding_box(element)
            if bbox:
                element_boxes[element.id] = (element, bbox)

        element_ids = list(element_boxes.keys())
        for i in range(len(element_ids)):
            for j in range(i + 1, len(element_ids)):
                e1_id = element_ids[i]
                e2_id = element_ids[j]

                e1, b1 = element_boxes[e1_id]
                e2, b2 = element_boxes[e2_id]

                if b1.intersects(b2):
                    acts1 = element_activities.get(e1_id, [])
                    acts2 = element_activities.get(e2_id, [])

                    for a1 in acts1:
                        for a2 in acts2:
                            time_overlap, t_start, t_end = self.check_time_overlap(a1, a2)
                            if time_overlap:
                                intersect_vol = b1.intersection_volume(b2)
                                severity = self._calculate_severity(intersect_vol, b1.volume(), b2.volume())

                                conflicts.append({
                                    'conflict_type': 'spatial_temporal',
                                    'severity': severity,
                                    'description': f'{e1.name or e1.ifc_id} 与 {e2.name or e2.ifc_id} 在施工期间存在空间碰撞',
                                    'element1_id': e1_id,
                                    'element2_id': e2_id,
                                    'activity1_id': a1.id,
                                    'activity2_id': a2.id,
                                    'conflict_time_start': t_start,
                                    'conflict_time_end': t_end,
                                    'location_data': {
                                        'element1_position': e1.geometry_data.get('position', {}) if e1.geometry_data else {},
                                        'element2_position': e2.geometry_data.get('position', {}) if e2.geometry_data else {},
                                        'intersection_volume': intersect_vol
                                    }
                                })

        return conflicts

    def detect_cross_construction_conflicts(self, project_id: int) -> List[Dict[str, Any]]:
        conflicts = []

        activities = ScheduleActivity.query.filter_by(project_id=project_id).order_by(ScheduleActivity.start_date).all()
        level_activities = defaultdict(list)

        for activity in activities:
            mappings = ElementScheduleMapping.query.filter_by(
                project_id=project_id, activity_id=activity.id
            ).all()

            levels = set()
            for m in mappings:
                if m.element and m.element.level:
                    levels.add(m.element.level)

            for level in levels:
                level_activities[level].append(activity)

        for level, acts in level_activities.items():
            for i in range(len(acts)):
                for j in range(i + 1, len(acts)):
                    a1 = acts[i]
                    a2 = acts[j]

                    time_overlap, t_start, t_end = self.check_time_overlap(a1, a2)
                    if time_overlap:
                        types = {a1.phase, a2.phase}
                        if len(types) > 1 and None not in types:
                            conflicts.append({
                                'conflict_type': 'cross_construction',
                                'severity': 'high',
                                'description': f'{level} 同时进行 {a1.phase} 和 {a2.phase} 施工，存在交叉作业风险',
                                'element1_id': None,
                                'element2_id': None,
                                'activity1_id': a1.id,
                                'activity2_id': a2.id,
                                'conflict_time_start': t_start,
                                'conflict_time_end': t_end,
                                'location_data': {
                                    'level': level,
                                    'phases': list(types)
                                }
                            })

        return conflicts

    def detect_logical_conflicts(self, project_id: int) -> List[Dict[str, Any]]:
        conflicts = []

        mappings = ElementScheduleMapping.query.filter_by(project_id=project_id).all()
        element_activities = defaultdict(list)

        for m in mappings:
            if m.element_id and m.activity:
                element_activities[m.element_id].append((m.activity, m))

        for element_id, acts in element_activities.items():
            if len(acts) > 1:
                sorted_acts = sorted(acts, key=lambda x: x[0].start_date or datetime.min)

                for i in range(len(sorted_acts) - 1):
                    curr_act, _ = sorted_acts[i]
                    next_act, _ = sorted_acts[i + 1]

                    if curr_act.end_date and next_act.start_date:
                        if curr_act.end_date > next_act.start_date:
                            element = BIMElement.query.get(element_id)
                            conflicts.append({
                                'conflict_type': 'logical_sequence',
                                'severity': 'medium',
                                'description': f'构件 {element.name or element.ifc_id} 的 {curr_act.name} 和 {next_act.name} 施工顺序冲突',
                                'element1_id': element_id,
                                'element2_id': None,
                                'activity1_id': curr_act.id,
                                'activity2_id': next_act.id,
                                'conflict_time_start': next_act.start_date,
                                'conflict_time_end': curr_act.end_date,
                                'location_data': {
                                    'element_id': element_id,
                                    'level': element.level if element else None
                                }
                            })

        return conflicts

    def _calculate_severity(self, intersect_vol: float, vol1: float, vol2: float) -> str:
        if vol1 == 0 or vol2 == 0:
            return 'low'

        overlap_ratio = intersect_vol / min(vol1, vol2)

        if overlap_ratio >= 0.5:
            return 'critical'
        elif overlap_ratio >= 0.25:
            return 'high'
        elif overlap_ratio >= 0.1:
            return 'medium'
        else:
            return 'low'

    def detect_all_conflicts(self, project_id: int) -> Dict[str, Any]:
        ConstructionConflict.query.filter_by(project_id=project_id).delete()
        db.session.commit()

        spatial_conflicts = self.detect_spatial_conflicts(project_id)
        cross_conflicts = self.detect_cross_construction_conflicts(project_id)
        logical_conflicts = self.detect_logical_conflicts(project_id)

        all_conflicts = spatial_conflicts + cross_conflicts + logical_conflicts

        conflict_objs = []
        for conf in all_conflicts:
            conflict = ConstructionConflict(
                project_id=project_id,
                conflict_type=conf['conflict_type'],
                severity=conf['severity'],
                status='detected',
                description=conf['description'],
                element1_id=conf['element1_id'],
                element2_id=conf['element2_id'],
                activity1_id=conf['activity1_id'],
                activity2_id=conf['activity2_id'],
                conflict_time_start=conf['conflict_time_start'],
                conflict_time_end=conf['conflict_time_end'],
                location_data=conf['location_data']
            )
            conflict_objs.append(conflict)

        db.session.bulk_save_objects(conflict_objs)
        db.session.commit()

        severity_counts = defaultdict(int)
        type_counts = defaultdict(int)

        for conf in all_conflicts:
            severity_counts[conf['severity']] += 1
            type_counts[conf['conflict_type']] += 1

        return {
            'total_conflicts': len(all_conflicts),
            'by_severity': dict(severity_counts),
            'by_type': dict(type_counts),
            'spatial_conflicts': len(spatial_conflicts),
            'cross_construction_conflicts': len(cross_conflicts),
            'logical_conflicts': len(logical_conflicts)
        }


class ConflictReportGenerator:
    def generate_report(self, project_id: int, report_type: str = 'full') -> Dict[str, Any]:
        conflicts = ConstructionConflict.query.filter_by(project_id=project_id).all()

        severity_counts = {
            'critical': 0, 'high': 0, 'medium': 0, 'low': 0
        }
        type_counts = defaultdict(int)
        status_counts = defaultdict(int)

        for c in conflicts:
            severity_counts[c.severity] = severity_counts.get(c.severity, 0) + 1
            type_counts[c.conflict_type] += 1
            status_counts[c.status] += 1

        elements = BIMElement.query.filter_by(project_id=project_id).count()
        activities = ScheduleActivity.query.filter_by(project_id=project_id).count()

        report_data = {
            'summary': {
                'project_id': project_id,
                'generated_at': datetime.utcnow().isoformat(),
                'report_type': report_type,
                'total_elements': elements,
                'total_activities': activities
            },
            'conflict_statistics': {
                'total': len(conflicts),
                'by_severity': severity_counts,
                'by_type': dict(type_counts),
                'by_status': dict(status_counts)
            },
            'conflicts': []
        }

        if report_type == 'full':
            for c in conflicts:
                report_data['conflicts'].append({
                    'id': c.id,
                    'type': c.conflict_type,
                    'severity': c.severity,
                    'status': c.status,
                    'description': c.description,
                    'element1': c.element1.name if c.element1 else None,
                    'element2': c.element2.name if c.element2 else None,
                    'activity1': c.activity1.name if c.activity1 else None,
                    'activity2': c.activity2.name if c.activity2 else None,
                    'time_start': c.conflict_time_start.isoformat() if c.conflict_time_start else None,
                    'time_end': c.conflict_time_end.isoformat() if c.conflict_time_end else None,
                    'location': c.location_data,
                    'detected_at': c.detected_at.isoformat()
                })
        else:
            for severity in ['critical', 'high', 'medium', 'low']:
                sev_conflicts = [c for c in conflicts if c.severity == severity]
                report_data[f'{severity}_conflict_count'] = len(sev_conflicts)

        report = ConflictReport(
            project_id=project_id,
            report_type=report_type,
            total_conflicts=len(conflicts),
            critical_conflicts=severity_counts['critical'],
            high_conflicts=severity_counts['high'],
            medium_conflicts=severity_counts['medium'],
            low_conflicts=severity_counts['low'],
            report_data=report_data
        )
        db.session.add(report)
        db.session.commit()

        return {
            'report_id': report.id,
            'generated_at': report.generated_at.isoformat(),
            **report_data
        }


class TimelineService:
    def create_keyframe(self, project_id: int, name: str, timestamp: datetime,
                        description: str = '', frame_type: str = 'milestone',
                        camera_data: Dict = None, created_by: str = None,
                        color: str = '#FF9800') -> TimelineKeyframe:
        keyframe = TimelineKeyframe(
            project_id=project_id,
            name=name,
            description=description,
            timestamp=timestamp,
            frame_type=frame_type,
            camera_data=camera_data,
            created_by=created_by,
            color=color
        )
        db.session.add(keyframe)
        db.session.commit()
        return keyframe

    def get_keyframes(self, project_id: int) -> List[TimelineKeyframe]:
        return TimelineKeyframe.query.filter_by(
            project_id=project_id
        ).order_by(TimelineKeyframe.timestamp).all()

    def delete_keyframe(self, keyframe_id: int) -> bool:
        keyframe = TimelineKeyframe.query.get(keyframe_id)
        if keyframe:
            db.session.delete(keyframe)
            db.session.commit()
            return True
        return False
