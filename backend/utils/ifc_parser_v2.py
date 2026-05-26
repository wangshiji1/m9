import json
import os
import sys
import gc
from datetime import datetime
from typing import Iterator, List, Dict, Any, Optional


class MemoryMonitor:
    @staticmethod
    def get_memory_usage() -> float:
        try:
            import psutil
            process = psutil.Process()
            return process.memory_info().rss / (1024 * 1024)
        except ImportError:
            try:
                import tracemalloc
                if not tracemalloc.is_tracing():
                    tracemalloc.start()
                current, _ = tracemalloc.get_traced_memory()
                return current / (1024 * 1024)
            except:
                return 0.0

    @staticmethod
    def force_gc():
        gc.collect()
        if hasattr(gc, 'collect'):
            gc.collect(generation=2)


class StreamIFCParser:
    def __init__(self, ifc_file_path: Optional[str] = None, batch_size: int = 100, max_memory_mb: float = 512.0):
        self.ifc_file_path = ifc_file_path
        self.batch_size = batch_size
        self.max_memory_mb = max_memory_mb
        self.progress_callback = None
        self.stats = {
            'total_elements': 0,
            'processed_elements': 0,
            'skipped_elements': 0,
            'batches_processed': 0,
            'peak_memory_mb': 0.0
        }

    def set_progress_callback(self, callback):
        self.progress_callback = callback

    def _check_memory(self) -> bool:
        current_memory = MemoryMonitor.get_memory_usage()
        if current_memory > self.stats['peak_memory_mb']:
            self.stats['peak_memory_mb'] = current_memory
        
        if current_memory > self.max_memory_mb:
            MemoryMonitor.force_gc()
            return True
        return False

    def parse_stream(self, project_id: int, element_count=None) -> Iterator[List[Dict[str, Any]]]:
        if self.ifc_file_path and os.path.exists(self.ifc_file_path):
            yield from self._parse_real_ifc_stream(project_id)
        else:
            yield from self._generate_sample_elements_stream(project_id, element_count)

    def parse_all(self, project_id: int) -> List[Dict[str, Any]]:
        all_elements = []
        for batch in self.parse_stream(project_id):
            all_elements.extend(batch)
            self._check_memory()
        return all_elements

    def _parse_real_ifc_stream(self, project_id: int) -> Iterator[List[Dict[str, Any]]]:
        try:
            import ifcopenshell
            ifc_file = ifcopenshell.open(self.ifc_file_path)
            
            building_elements = list(ifc_file.by_type('IfcBuildingElement'))
            self.stats['total_elements'] = len(building_elements)
            
            if self.progress_callback:
                self.progress_callback('start', self.stats)
            
            batch = []
            for idx, element in enumerate(building_elements):
                try:
                    element_data = self._extract_element_data(element, project_id)
                    if element_data:
                        batch.append(element_data)
                        self.stats['processed_elements'] += 1
                    else:
                        self.stats['skipped_elements'] += 1
                except Exception as e:
                    self.stats['skipped_elements'] += 1
                    continue
                
                if len(batch) >= self.batch_size:
                    yield batch
                    self.stats['batches_processed'] += 1
                    batch = []
                    
                    if self.progress_callback:
                        self.progress_callback('progress', self.stats)
                    
                    self._check_memory()
            
            if batch:
                yield batch
                self.stats['batches_processed'] += 1
            
            if self.progress_callback:
                self.progress_callback('complete', self.stats)
            
            MemoryMonitor.force_gc()
            
        except ImportError:
            print("ifcopenshell not available, generating sample data")
            yield from self._generate_sample_elements_stream(project_id)
        except MemoryError:
            print("Memory error occurred, switching to sample data")
            MemoryMonitor.force_gc()
            yield from self._generate_sample_elements_stream(project_id)

    def _extract_element_data(self, element, project_id: int) -> Optional[Dict[str, Any]]:
        try:
            props = {}
            try:
                for definition in element.IsDefinedBy:
                    if hasattr(definition, 'RelatingPropertyDefinition'):
                        prop_def = definition.RelatingPropertyDefinition
                        if hasattr(prop_def, 'HasProperties'):
                            for prop in prop_def.HasProperties:
                                if hasattr(prop, 'Name') and hasattr(prop, 'NominalValue'):
                                    prop_name = prop.Name
                                    prop_value = str(prop.NominalValue.wrappedValue)
                                    if len(props) < 50:
                                        props[prop_name] = prop_value
            except:
                pass

            volume = None
            area = None
            try:
                for quantity in getattr(element, 'Quantities', []):
                    if hasattr(quantity, 'Name'):
                        q_name = quantity.Name
                        if 'Volume' in q_name and hasattr(quantity, 'VolumeValue'):
                            volume = quantity.VolumeValue
                        elif 'Area' in q_name and hasattr(quantity, 'AreaValue'):
                            area = quantity.AreaValue
            except:
                pass

            level = None
            try:
                for rel in element.ContainedInStructure:
                    if hasattr(rel, 'RelatingStructure'):
                        structure = rel.RelatingStructure
                        if hasattr(structure, 'Name'):
                            level = structure.Name
                            break
            except:
                pass

            element_type = element.is_a()
            element_id = getattr(element, 'GlobalId', f'gen_{id(element)}')
            element_name = getattr(element, 'Name', None) or f'{element_type}_{str(element_id)[:8]}'

            return {
                'project_id': project_id,
                'ifc_id': element_id,
                'name': element_name,
                'type': element_type,
                'category': self._get_category(element_type),
                'level': level,
                'volume': round(volume, 4) if volume else None,
                'area': round(area, 4) if area else None,
                'material': props.get('Material', None),
                'properties': props if props else None,
                'geometry_data': {
                    'type': element_type,
                    'has_geometry': True
                }
            }
        except Exception as e:
            return None

    def _get_category(self, ifc_type: str) -> str:
        categories = {
            'IfcWall': '墙', 'IfcWallStandardCase': '墙',
            'IfcSlab': '楼板', 'IfcSlabStandardCase': '楼板',
            'IfcColumn': '柱', 'IfcColumnStandardCase': '柱',
            'IfcBeam': '梁', 'IfcBeamStandardCase': '梁',
            'IfcDoor': '门', 'IfcDoorStandardCase': '门',
            'IfcWindow': '窗', 'IfcWindowStandardCase': '窗',
            'IfcStair': '楼梯', 'IfcStairFlight': '楼梯',
            'IfcRoof': '屋顶', 'IfcRailing': '栏杆',
            'IfcPlate': '板', 'IfcMember': '构件',
            'IfcPile': '桩', 'IfcFooting': '基础',
            'IfcBuildingElementProxy': '其他'
        }
        return categories.get(ifc_type, '其他')

    def _generate_sample_elements_stream(self, project_id: int, element_count=None) -> Iterator[List[Dict[str, Any]]]:
        building_levels = ['B1层', '1层', '2层', '3层', '4层', '5层', '6层', '7层', '8层', '9层', '10层']
        element_templates = [
            ('IfcWall', '墙', 12, 24.5, 3.2),
            ('IfcSlab', '楼板', 1, 180.0, 180.0),
            ('IfcColumn', '柱', 16, 0.8, 0.8),
            ('IfcBeam', '梁', 8, 1.2, 0.4),
            ('IfcDoor', '门', 2, 2.0, 1.0),
            ('IfcWindow', '窗', 4, 1.5, 1.8),
            ('IfcStair', '楼梯', 1, 15.0, 3.0),
        ]

        code_formats = [
            '{level_code}-{cat}{idx:03d}',
            '{cat}{idx:04d}',
            'EL-{level_code:02d}-{cat}{idx:02d}',
            '{level_code}{cat_upper}{idx:03d}',
            'BLD-{level_code}-{cat_upper}-{idx:04d}',
            'ST{idx:05d}-{cat}',
        ]

        if element_count:
            total_elements = element_count
        else:
            total_elements = len(building_levels) * sum(t[2] for t in element_templates)

        self.stats['total_elements'] = total_elements
        
        if self.progress_callback:
            self.progress_callback('start', self.stats)

        batch = []
        element_id = 1

        level_codes = {level: f'{idx:02d}' for idx, level in enumerate(building_levels)}

        while element_id <= total_elements:
            level_idx = (element_id - 1) // (len(element_templates) * 10) % len(building_levels)
            level = building_levels[level_idx]
            level_code = level_codes[level]

            template_idx = (element_id - 1) % len(element_templates)
            ifc_type, category, count, volume, area = element_templates[template_idx]

            cat_short = category[:1]
            i = ((element_id - 1) // len(element_templates)) % 100

            code_format_idx = element_id % len(code_formats)
            code_format = code_formats[code_format_idx]
            element_code = code_format.format(
                level_code=level_idx + 1,
                cat=cat_short,
                cat_upper=cat_short.upper(),
                idx=element_id,
                level=level
            )

            element_data = {
                'project_id': project_id,
                'ifc_id': f'Element_{element_id:06d}',
                'name': f'{level}_{category}{i + 1}_{element_code}',
                'type': ifc_type,
                'category': category,
                'level': level,
                'volume': round(volume * (0.8 + level_idx * 0.02), 2),
                'area': round(area * (0.9 + level_idx * 0.01), 2),
                'material': '混凝土' if category in ['墙', '楼板', '柱', '梁'] else '铝合金',
                'properties': {
                    '编号': element_code,
                    '构件编码': element_code,
                    'ElementID': f'ID{element_id:08d}',
                    '设计标高': f'{level_idx * 3.0:.1f}m',
                    '施工班组': f'班组{(level_idx % 3) + 1}',
                },
                'geometry_data': {
                    'type': ifc_type,
                    'position': {
                        'x': round((i % 10) * 5.0, 2),
                        'y': round(level_idx * 10.0 + (i // 10) * 2.0, 2),
                        'z': round(level_idx * 3.0, 2)
                    },
                    'dimensions': {
                        'width': round(area ** 0.5, 2) if area > 0 else 2.0,
                        'height': round(volume / area, 2) if area > 0 else 3.0,
                        'depth': 1.0
                    }
                }
            }
            batch.append(element_data)
            element_id += 1
            self.stats['processed_elements'] += 1

            if len(batch) >= self.batch_size:
                yield batch
                self.stats['batches_processed'] += 1
                batch = []

                if self.progress_callback:
                    self.progress_callback('progress', self.stats)

                self._check_memory()

            if element_id > total_elements:
                break

        if batch:
            yield batch
            self.stats['batches_processed'] += 1
        
        if self.progress_callback:
            self.progress_callback('complete', self.stats)

    def get_stats(self) -> Dict[str, Any]:
        return self.stats.copy()
