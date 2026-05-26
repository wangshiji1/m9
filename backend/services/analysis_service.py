from datetime import datetime, timedelta
from sqlalchemy import func, and_
from models import db, Project, BIMElement, ScheduleActivity, ElementScheduleMapping, ProgressRecord
from .mapping_service import MappingService


class AnalysisService:
    def __init__(self):
        self.mapping_service = MappingService()

    def get_project_summary(self, project_id):
        project = Project.query.get(project_id)
        if not project:
            return {'error': 'Project not found'}

        elements = BIMElement.query.filter_by(project_id=project_id).all()
        activities = ScheduleActivity.query.filter_by(project_id=project_id).all()
        mappings = ElementScheduleMapping.query.filter_by(project_id=project_id).all()

        total_volume = sum(e.volume or 0 for e in elements)
        total_area = sum(e.area or 0 for e in elements)

        completed_activities = sum(1 for a in activities if a.status == 'completed')
        in_progress_activities = sum(1 for a in activities if a.status == 'in_progress')
        not_started_activities = sum(1 for a in activities if a.status == 'not_started')

        mapped_elements = len(set(m.element_id for m in mappings))
        mapping_rate = (mapped_elements / len(elements) * 100) if elements else 0

        overall_progress = self._calculate_overall_progress(activities)

        return {
            'project': {
                'id': project.id,
                'name': project.name,
                'description': project.description,
                'created_at': project.created_at.isoformat()
            },
            'bim_stats': {
                'total_elements': len(elements),
                'total_volume': round(total_volume, 2),
                'total_area': round(total_area, 2),
                'mapped_elements': mapped_elements,
                'mapping_rate': round(mapping_rate, 2)
            },
            'schedule_stats': {
                'total_activities': len(activities),
                'completed': completed_activities,
                'in_progress': in_progress_activities,
                'not_started': not_started_activities,
                'overall_progress': round(overall_progress, 2)
            },
            'time_range': self._get_time_range(activities)
        }

    def _calculate_overall_progress(self, activities):
        if not activities:
            return 0.0

        total_duration = sum(a.duration or 0 for a in activities)
        if total_duration <= 0:
            return 0.0

        weighted_progress = sum((a.duration or 0) * (a.progress or 0) for a in activities)
        return weighted_progress / total_duration

    def _get_time_range(self, activities):
        if not activities:
            return None

        start_dates = [a.start_date for a in activities if a.start_date]
        end_dates = [a.end_date for a in activities if a.end_date]

        if not start_dates or not end_dates:
            return None

        return {
            'start': min(start_dates).isoformat(),
            'end': max(end_dates).isoformat(),
            'total_days': (max(end_dates) - min(start_dates)).days
        }

    def get_progress_by_phase(self, project_id):
        activities = ScheduleActivity.query.filter_by(project_id=project_id).all()

        if not activities:
            return []

        phases = {}
        for activity in activities:
            phase = activity.phase or '未分类'
            if phase not in phases:
                phases[phase] = {
                    'activities': [],
                    'total_duration': 0,
                    'weighted_progress': 0
                }
            phases[phase]['activities'].append(activity)
            duration = activity.duration or 0
            phases[phase]['total_duration'] += duration
            phases[phase]['weighted_progress'] += duration * (activity.progress or 0)

        result = []
        for phase_name, data in phases.items():
            progress = (data['weighted_progress'] / data['total_duration']) if data['total_duration'] > 0 else 0
            result.append({
                'phase': phase_name,
                'activity_count': len(data['activities']),
                'total_duration': data['total_duration'],
                'progress': round(progress, 2),
                'status': self._get_phase_status(progress)
            })

        return sorted(result, key=lambda x: x['total_duration'], reverse=True)

    def _get_phase_status(self, progress):
        if progress >= 100:
            return 'completed'
        elif progress > 0:
            return 'in_progress'
        else:
            return 'not_started'

    def get_progress_by_level(self, project_id):
        mappings = ElementScheduleMapping.query.filter_by(project_id=project_id).all()

        if not mappings:
            return []

        levels = {}
        for mapping in mappings:
            element = mapping.element
            activity = mapping.activity
            if not element or not element.level:
                continue

            level = element.level
            if level not in levels:
                levels[level] = {
                    'total_elements': 0,
                    'completed_elements': 0,
                    'in_progress_elements': 0,
                    'not_started_elements': 0,
                    'total_volume': 0,
                    'completed_volume': 0,
                    'activities': set()
                }

            levels[level]['total_elements'] += 1
            levels[level]['total_volume'] += element.volume or 0
            levels[level]['activities'].add(activity.id if activity else None)

            status = activity.status if activity else 'not_started'
            if status == 'completed':
                levels[level]['completed_elements'] += 1
                levels[level]['completed_volume'] += element.volume or 0
            elif status == 'in_progress':
                levels[level]['in_progress_elements'] += 1
            else:
                levels[level]['not_started_elements'] += 1

        result = []
        for level_name, data in levels.items():
            element_progress = (data['completed_elements'] / data['total_elements'] * 100) if data['total_elements'] > 0 else 0
            volume_progress = (data['completed_volume'] / data['total_volume'] * 100) if data['total_volume'] > 0 else 0

            result.append({
                'level': level_name,
                'total_elements': data['total_elements'],
                'completed_elements': data['completed_elements'],
                'in_progress_elements': data['in_progress_elements'],
                'not_started_elements': data['not_started_elements'],
                'total_volume': round(data['total_volume'], 2),
                'completed_volume': round(data['completed_volume'], 2),
                'element_progress': round(element_progress, 2),
                'volume_progress': round(volume_progress, 2),
                'activity_count': len([a for a in data['activities'] if a])
            })

        return sorted(result, key=lambda x: x['level'])

    def get_progress_by_category(self, project_id):
        mappings = ElementScheduleMapping.query.filter_by(project_id=project_id).all()

        if not mappings:
            return []

        categories = {}
        for mapping in mappings:
            element = mapping.element
            activity = mapping.activity
            if not element or not element.category:
                continue

            category = element.category
            if category not in categories:
                categories[category] = {
                    'total_elements': 0,
                    'completed_elements': 0,
                    'in_progress_elements': 0,
                    'not_started_elements': 0,
                    'total_volume': 0,
                    'completed_volume': 0,
                    'total_area': 0,
                }

            categories[category]['total_elements'] += 1
            categories[category]['total_volume'] += element.volume or 0
            categories[category]['total_area'] += element.area or 0

            status = activity.status if activity else 'not_started'
            if status == 'completed':
                categories[category]['completed_elements'] += 1
                categories[category]['completed_volume'] += element.volume or 0
            elif status == 'in_progress':
                categories[category]['in_progress_elements'] += 1
            else:
                categories[category]['not_started_elements'] += 1

        result = []
        for category_name, data in categories.items():
            element_progress = (data['completed_elements'] / data['total_elements'] * 100) if data['total_elements'] > 0 else 0
            volume_progress = (data['completed_volume'] / data['total_volume'] * 100) if data['total_volume'] > 0 else 0

            result.append({
                'category': category_name,
                'total_elements': data['total_elements'],
                'completed_elements': data['completed_elements'],
                'in_progress_elements': data['in_progress_elements'],
                'not_started_elements': data['not_started_elements'],
                'total_volume': round(data['total_volume'], 2),
                'completed_volume': round(data['completed_volume'], 2),
                'total_area': round(data['total_area'], 2),
                'element_progress': round(element_progress, 2),
                'volume_progress': round(volume_progress, 2)
            })

        return sorted(result, key=lambda x: x['total_volume'], reverse=True)

    def get_earned_value_analysis(self, project_id):
        activities = ScheduleActivity.query.filter_by(project_id=project_id).all()

        if not activities:
            return {'error': 'No activities found'}

        today = datetime.utcnow()

        total_budget = sum(a.duration or 0 for a in activities)
        planned_value = 0
        earned_value = 0
        actual_cost = 0

        for activity in activities:
            if not activity.start_date or not activity.end_date:
                continue

            activity_budget = activity.duration or 0
            activity_progress = activity.progress or 0

            if activity.start_date <= today:
                if activity.end_date <= today:
                    planned_value += activity_budget
                else:
                    total_duration = (activity.end_date - activity.start_date).total_seconds()
                    elapsed = (today - activity.start_date).total_seconds()
                    planned_value += activity_budget * (elapsed / total_duration if total_duration > 0 else 0)

            earned_value += activity_budget * (activity_progress / 100)
            actual_cost += activity_budget * (activity_progress / 100)

        cv = earned_value - actual_cost
        sv = earned_value - planned_value
        cpi = earned_value / actual_cost if actual_cost > 0 else 1
        spi = earned_value / planned_value if planned_value > 0 else 1

        return {
            'analysis_date': today.isoformat(),
            'total_budget': round(total_budget, 2),
            'planned_value': round(planned_value, 2),
            'earned_value': round(earned_value, 2),
            'actual_cost': round(actual_cost, 2),
            'cost_variance': round(cv, 2),
            'schedule_variance': round(sv, 2),
            'cost_performance_index': round(cpi, 4),
            'schedule_performance_index': round(spi, 4),
            'status': {
                'cost': 'under_budget' if cv > 0 else ('on_budget' if cv == 0 else 'over_budget'),
                'schedule': 'ahead' if sv > 0 else ('on_schedule' if sv == 0 else 'behind')
            }
        }

    def generate_progress_report(self, project_id, report_type='summary'):
        summary = self.get_project_summary(project_id)
        if 'error' in summary:
            return summary

        if report_type == 'summary':
            return self._generate_summary_report(summary, project_id)
        elif report_type == 'detailed':
            return self._generate_detailed_report(summary, project_id)
        elif report_type == 'export':
            return self._generate_export_report(summary, project_id)
        else:
            return {'error': 'Invalid report type'}

    def _generate_summary_report(self, summary, project_id):
        phase_progress = self.get_progress_by_phase(project_id)
        level_progress = self.get_progress_by_level(project_id)

        report = {
            'report_type': 'summary',
            'generated_at': datetime.utcnow().isoformat(),
            'project_info': summary['project'],
            'overall_progress': summary['schedule_stats']['overall_progress'],
            'key_metrics': {
                'bim_elements': summary['bim_stats']['total_elements'],
                'activities': summary['schedule_stats']['total_activities'],
                'mapping_rate': summary['bim_stats']['mapping_rate'],
                'completed_activities': summary['schedule_stats']['completed'],
                'in_progress_activities': summary['schedule_stats']['in_progress'],
            },
            'phase_progress': phase_progress[:5],
            'level_progress': level_progress[:5],
        }

        return report

    def _generate_detailed_report(self, summary, project_id):
        phase_progress = self.get_progress_by_phase(project_id)
        level_progress = self.get_progress_by_level(project_id)
        category_progress = self.get_progress_by_category(project_id)
        eva = self.get_earned_value_analysis(project_id)

        report = {
            'report_type': 'detailed',
            'generated_at': datetime.utcnow().isoformat(),
            'project_info': summary['project'],
            'summary': summary,
            'phase_breakdown': phase_progress,
            'level_breakdown': level_progress,
            'category_breakdown': category_progress,
            'earned_value_analysis': eva,
        }

        return report

    def _generate_export_report(self, summary, project_id):
        timeline_data = self.mapping_service.get_timeline_data(project_id)

        return {
            'report_type': 'export',
            'generated_at': datetime.utcnow().isoformat(),
            'project_info': summary['project'],
            'summary': summary,
            'phase_progress': self.get_progress_by_phase(project_id),
            'level_progress': self.get_progress_by_level(project_id),
            'category_progress': self.get_progress_by_category(project_id),
            'earned_value_analysis': self.get_earned_value_analysis(project_id),
            'timeline_data': timeline_data
        }

    def get_progress_chart_data(self, project_id, chart_type='progress'):
        if chart_type == 'progress':
            return self._get_progress_chart(project_id)
        elif chart_type == 'phase':
            return self._get_phase_chart(project_id)
        elif chart_type == 'level':
            return self._get_level_chart(project_id)
        elif chart_type == 'category':
            return self._get_category_chart(project_id)
        elif chart_type == 'timeline':
            return self._get_timeline_chart(project_id)
        else:
            return {'error': 'Invalid chart type'}

    def _get_progress_chart(self, project_id):
        summary = self.get_project_summary(project_id)
        if 'error' in summary:
            return summary

        stats = summary['schedule_stats']
        return {
            'type': 'doughnut',
            'labels': ['已完成', '进行中', '未开始'],
            'datasets': [{
                'data': [stats['completed'], stats['in_progress'], stats['not_started']],
                'backgroundColor': ['#4CAF50', '#FFC107', '#9E9E9E']
            }]
        }

    def _get_phase_chart(self, project_id):
        phases = self.get_progress_by_phase(project_id)
        return {
            'type': 'bar',
            'labels': [p['phase'] for p in phases],
            'datasets': [{
                'label': '进度 (%)',
                'data': [p['progress'] for p in phases],
                'backgroundColor': '#2196F3'
            }]
        }

    def _get_level_chart(self, project_id):
        levels = self.get_progress_by_level(project_id)
        return {
            'type': 'horizontalBar',
            'labels': [l['level'] for l in levels],
            'datasets': [
                {
                    'label': '已完成',
                    'data': [l['completed_elements'] for l in levels],
                    'backgroundColor': '#4CAF50'
                },
                {
                    'label': '进行中',
                    'data': [l['in_progress_elements'] for l in levels],
                    'backgroundColor': '#FFC107'
                },
                {
                    'label': '未开始',
                    'data': [l['not_started_elements'] for l in levels],
                    'backgroundColor': '#9E9E9E'
                }
            ]
        }

    def _get_category_chart(self, project_id):
        categories = self.get_progress_by_category(project_id)
        return {
            'type': 'pie',
            'labels': [c['category'] for c in categories],
            'datasets': [{
                'data': [c['total_volume'] for c in categories],
                'backgroundColor': [
                    '#FF6384', '#36A2EB', '#FFCE56', '#4BC0C0',
                    '#9966FF', '#FF9F40', '#8AC249', '#EA7CCC'
                ]
            }]
        }

    def _get_timeline_chart(self, project_id):
        timeline = self.mapping_service.get_timeline_data(project_id, interval_days=5)

        if 'timeline' not in timeline:
            return {'error': 'No timeline data'}

        dates = [t['date'].split('T')[0] for t in timeline['timeline']]
        progress = [t['progress_percent'] for t in timeline['timeline']]

        return {
            'type': 'line',
            'labels': dates,
            'datasets': [{
                'label': '总体进度 (%)',
                'data': progress,
                'borderColor': '#2196F3',
                'backgroundColor': 'rgba(33, 150, 243, 0.1)',
                'fill': True
            }]
        }
