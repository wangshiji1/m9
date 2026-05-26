import pandas as pd
from datetime import datetime, timedelta
import os


class ExcelScheduleParser:
    def __init__(self, excel_file_path=None):
        self.excel_file_path = excel_file_path

    def parse(self, project_id, activity_count=None):
        if self.excel_file_path and os.path.exists(self.excel_file_path):
            return self._parse_real_excel(project_id)
        else:
            return self._generate_sample_schedule(project_id, activity_count)

    def _parse_real_excel(self, project_id):
        try:
            df = pd.read_excel(self.excel_file_path)
            activities = []

            for idx, row in df.iterrows():
                activity = {
                    'project_id': project_id,
                    'activity_id': f'ACT_{idx + 1:04d}',
                    'name': str(row.get('任务名称', f'任务{idx + 1}')),
                    'description': str(row.get('描述', '')),
                    'start_date': self._parse_date(row.get('开始日期')),
                    'end_date': self._parse_date(row.get('完成日期')),
                    'duration': float(row.get('工期', 0)),
                    'progress': float(row.get('完成百分比', 0)),
                    'status': self._determine_status(row.get('状态', '')),
                    'predecessors': self._parse_predecessors(row.get('前置任务', '')),
                    'phase': str(row.get('阶段', '')),
                    'responsible_party': str(row.get('负责方', ''))
                }
                activities.append(activity)

            return activities
        except Exception as e:
            print(f"Error parsing Excel file: {e}")
            return self._generate_sample_schedule(project_id)

    def _parse_date(self, date_value):
        if isinstance(date_value, datetime):
            return date_value
        if isinstance(date_value, str):
            try:
                return pd.to_datetime(date_value).to_pydatetime()
            except:
                return None
        return None

    def _parse_predecessors(self, predecessors_str):
        if not predecessors_str or pd.isna(predecessors_str):
            return []
        if isinstance(predecessors_str, (int, float)):
            return [f'ACT_{int(predecessors_str):04d}']
        parts = str(predecessors_str).split(',')
        return [p.strip() for p in parts if p.strip()]

    def _determine_status(self, status_str):
        status_map = {
            '已完成': 'completed',
            '进行中': 'in_progress',
            '未开始': 'not_started',
            '延误': 'delayed'
        }
        return status_map.get(str(status_str), 'not_started')

    def _generate_sample_schedule(self, project_id, activity_count=None):
        phases = [
            ('基础工程', 15, '地基基础公司'),
            ('地下结构', 20, '结构一班组'),
            ('主体结构', 60, '结构二班组'),
            ('砌体工程', 25, '砌筑班组'),
            ('屋面工程', 15, '防水班组'),
            ('外墙装饰', 30, '装饰一班组'),
            ('室内装修', 45, '装饰二班组'),
            ('机电安装', 35, '机电班组'),
            ('消防工程', 20, '消防班组'),
            ('室外配套', 20, '市政班组'),
            ('竣工验收', 10, '项目部')
        ]

        building_levels = ['B1层', '1层', '2层', '3层', '4层', '5层', '6层', '7层', '8层', '9层', '10层']
        categories = ['墙', '楼板', '柱', '梁', '门', '窗', '楼梯']

        code_formats = [
            '{level_code}-{cat}{idx:03d}',
            '{cat}{idx:04d}',
            'EL-{level_code:02d}-{cat}{idx:02d}',
            '{level_code}{cat_upper}{idx:03d}',
            'BLD-{level_code}-{cat_upper}-{idx:04d}',
            'ST{idx:05d}-{cat}',
        ]

        activities = []
        activity_id = 1
        current_date = datetime(2026, 3, 1)

        default_activities = []
        for phase_name, phase_duration, responsible in phases:
            if phase_name == '主体结构':
                for level_idx, level in enumerate(building_levels):
                    level_code = level_idx + 1
                    for cat_idx, cat in enumerate(categories):
                        cat_short = cat[:1]
                        cat_upper = cat_short.upper()

                        code_format_idx = (activity_id + cat_idx) % len(code_formats)
                        code_format = code_formats[code_format_idx]
                        element_code = code_format.format(
                            level_code=level_code,
                            cat=cat_short,
                            cat_upper=cat_upper,
                            idx=activity_id * 7 + cat_idx,
                        )

                        activity = {
                            'project_id': project_id,
                            'activity_id': f'ACT_{activity_id:04d}',
                            'name': f'{level}-{cat}安装 [{element_code}]',
                            'description': f'{level}{cat}施工，构件编码: {element_code}, ID{activity_id * 7 + cat_idx:08d}',
                            'start_date': current_date,
                            'end_date': current_date + timedelta(days=1),
                            'duration': 1.0,
                            'progress': 0.0,
                            'status': 'not_started',
                            'predecessors': [f'ACT_{activity_id - 1:04d}'] if activity_id > 1 else [],
                            'phase': phase_name,
                            'responsible_party': responsible
                        }
                        default_activities.append(activity)
                        current_date += timedelta(days=1)
                        activity_id += 1
            else:
                activity = {
                    'project_id': project_id,
                    'activity_id': f'ACT_{activity_id:04d}',
                    'name': phase_name,
                    'description': f'{phase_name}施工',
                    'start_date': current_date,
                    'end_date': current_date + timedelta(days=phase_duration),
                    'duration': float(phase_duration),
                    'progress': 0.0,
                    'status': 'not_started',
                    'predecessors': [f'ACT_{activity_id - 1:04d}'] if activity_id > 1 else [],
                    'phase': phase_name,
                    'responsible_party': responsible
                }
                default_activities.append(activity)
                current_date += timedelta(days=phase_duration)
                activity_id += 1

        if activity_count and activity_count <= len(default_activities):
            activities = default_activities[:activity_count]
        else:
            activities = default_activities

        return activities
