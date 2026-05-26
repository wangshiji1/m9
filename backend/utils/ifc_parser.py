import json
import os
from datetime import datetime


class IFCParser:
    def __init__(self, ifc_file_path=None):
        self.ifc_file_path = ifc_file_path
        self.elements = []

    def parse(self, project_id):
        if self.ifc_file_path and os.path.exists(self.ifc_file_path):
            return self._parse_real_ifc(project_id)
        else:
            return self._generate_sample_elements(project_id)

    def _parse_real_ifc(self, project_id):
        try:
            import ifcopenshell
            ifc_file = ifcopenshell.open(self.ifc_file_path)

            elements = []
            for element in ifc_file.by_type('IfcBuildingElement'):
                element_data = self._extract_element_data(element, project_id)
                if element_data:
                    elements.append(element_data)

            return elements
        except ImportError:
            print("ifcopenshell not available, generating sample data")
            return self._generate_sample_elements(project_id)
        except Exception as e:
            print(f"Error parsing IFC file: {e}")
            return self._generate_sample_elements(project_id)

    def _extract_element_data(self, element, project_id):
        try:
            props = {}
            for definition in element.IsDefinedBy:
                if hasattr(definition, 'RelatingPropertyDefinition'):
                    prop_def = definition.RelatingPropertyDefinition
                    if hasattr(prop_def, 'HasProperties'):
                        for prop in prop_def.HasProperties:
                            if hasattr(prop, 'Name') and hasattr(prop, 'NominalValue'):
                                props[prop.Name] = str(prop.NominalValue.wrappedValue)

            volume = None
            area = None
            for quantity in element.Quantities:
                if hasattr(quantity, 'Name'):
                    if 'Volume' in quantity.Name and hasattr(quantity, 'VolumeValue'):
                        volume = quantity.VolumeValue
                    if 'Area' in quantity.Name and hasattr(quantity, 'AreaValue'):
                        area = quantity.AreaValue

            level = None
            for rel in element.ContainedInStructure:
                if hasattr(rel, 'RelatingStructure'):
                    structure = rel.RelatingStructure
                    if hasattr(structure, 'Name'):
                        level = structure.Name

            geometry_data = {
                'type': element.is_a(),
                'has_geometry': True
            }

            return {
                'project_id': project_id,
                'ifc_id': element.GlobalId,
                'name': element.Name or f'{element.is_a()}_{element.GlobalId[:8]}',
                'type': element.is_a(),
                'category': self._get_category(element.is_a()),
                'level': level,
                'volume': volume,
                'area': area,
                'material': props.get('Material', None),
                'properties': props,
                'geometry_data': geometry_data
            }
        except Exception as e:
            print(f"Error extracting element data: {e}")
            return None

    def _get_category(self, ifc_type):
        categories = {
            'IfcWall': '墙',
            'IfcSlab': '楼板',
            'IfcColumn': '柱',
            'IfcBeam': '梁',
            'IfcDoor': '门',
            'IfcWindow': '窗',
            'IfcStair': '楼梯',
            'IfcRoof': '屋顶',
            'IfcRailing': '栏杆',
            'IfcPlate': '板',
            'IfcMember': '构件',
            'IfcPile': '桩',
            'IfcFooting': '基础',
        }
        return categories.get(ifc_type, '其他')

    def _generate_sample_elements(self, project_id):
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

        elements = []
        element_id = 1

        for level_idx, level in enumerate(building_levels):
            for ifc_type, category, count, volume, area in element_templates:
                for i in range(count):
                    element_data = {
                        'project_id': project_id,
                        'ifc_id': f'Element_{element_id:06d}',
                        'name': f'{level}_{category}{i + 1}',
                        'type': ifc_type,
                        'category': category,
                        'level': level,
                        'volume': round(volume * (0.8 + level_idx * 0.02), 2),
                        'area': round(area * (0.9 + level_idx * 0.01), 2),
                        'material': '混凝土' if category in ['墙', '楼板', '柱', '梁'] else '铝合金',
                        'properties': {
                            '编号': f'{level}-{category[:1]}{i + 1:03d}',
                            '设计标高': f'{level_idx * 3.0:.1f}m',
                            '施工班组': f'班组{(level_idx % 3) + 1}',
                        },
                        'geometry_data': {
                            'type': ifc_type,
                            'position': {
                                'x': round(i * 5.0, 2),
                                'y': round(level_idx * 10.0, 2),
                                'z': round(level_idx * 3.0, 2)
                            },
                            'dimensions': {
                                'width': round(area ** 0.5, 2),
                                'height': round(volume / area, 2),
                                'depth': 1.0
                            }
                        }
                    }
                    elements.append(element_data)
                    element_id += 1

        return elements
