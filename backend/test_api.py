import urllib.request
import json

try:
    print("=" * 60)
    print("  建筑施工进度4D模拟平台 - API测试")
    print("=" * 60)
    print()

    with urllib.request.urlopen('http://localhost:5000/api/health') as resp:
        data = json.loads(resp.read().decode())
        print(f'✓ 健康检查: {data}')

    req = urllib.request.Request(
        'http://localhost:5000/api/projects',
        data=json.dumps({'name': '测试项目-办公楼', 'description': '10层办公楼4D模拟项目'}).encode(),
        headers={'Content-Type': 'application/json'},
        method='POST'
    )
    with urllib.request.urlopen(req) as resp:
        project = json.loads(resp.read().decode())
        project_id = project['id']
        print(f'✓ 创建项目: ID={project_id}, 名称={project["name"]}')

    req = urllib.request.Request(
        f'http://localhost:5000/api/projects/{project_id}/init-sample',
        data=b'{}',
        headers={'Content-Type': 'application/json'},
        method='POST'
    )
    with urllib.request.urlopen(req) as resp:
        result = json.loads(resp.read().decode())
        print(f'✓ 初始化示例数据: 构件={result["ifc_import"]["imported"]}, 活动={result["schedule_import"]["imported"]}, 映射={result["mapping"]["mapped_elements"]}')

    with urllib.request.urlopen(f'http://localhost:5000/api/projects/{project_id}/4d') as resp:
        data4d = json.loads(resp.read().decode())
        print(f'✓ 获取4D数据: 总构件={data4d["statistics"]["total"]}, 已完成={data4d["statistics"]["completed"]}, 施工中={data4d["statistics"]["in_progress"]}')

    with urllib.request.urlopen(f'http://localhost:5000/api/projects/{project_id}/analysis/summary') as resp:
        summary = json.loads(resp.read().decode())
        print(f'✓ 分析摘要: 总进度={summary["schedule_stats"]["overall_progress"]:.1f}%, 映射率={summary["bim_stats"]["mapping_rate"]:.1f}%')

    with urllib.request.urlopen(f'http://localhost:5000/api/projects/{project_id}/analysis/chart/progress') as resp:
        chart = json.loads(resp.read().decode())
        print(f'✓ 图表数据: 类型={chart["type"]}, 数据集={len(chart["datasets"])}个')

    with urllib.request.urlopen(f'http://localhost:5000/api/projects/{project_id}/analysis/eva') as resp:
        eva = json.loads(resp.read().decode())
        print(f'✓ 挣值分析: CPI={eva["cost_performance_index"]:.2f}, SPI={eva["schedule_performance_index"]:.2f}')

    with urllib.request.urlopen(f'http://localhost:5000/api/projects/{project_id}/mapping') as resp:
        mappings = json.loads(resp.read().decode())
        print(f'✓ 映射列表: {len(mappings)}条映射关系')

    with urllib.request.urlopen(f'http://localhost:5000/api/projects/{project_id}/timeline') as resp:
        timeline = json.loads(resp.read().decode())
        print(f'✓ 时间轴数据: {len(timeline["timeline"])}个时间点')

    with urllib.request.urlopen(f'http://localhost:5000/api/projects/{project_id}/analysis/phase') as resp:
        phases = json.loads(resp.read().decode())
        print(f'✓ 阶段分析: {len(phases)}个施工阶段')

    with urllib.request.urlopen(f'http://localhost:5000/api/projects/{project_id}/analysis/level') as resp:
        levels = json.loads(resp.read().decode())
        print(f'✓ 楼层分析: {len(levels)}个楼层')

    with urllib.request.urlopen(f'http://localhost:5000/api/projects/{project_id}/analysis/category') as resp:
        categories = json.loads(resp.read().decode())
        print(f'✓ 构件分类: {len(categories)}种构件类型')

    print()
    print("=" * 60)
    print('✅ 所有API测试通过！')
    print(f'   测试项目ID: {project_id}')
    print("=" * 60)

except Exception as e:
    print(f'✗ 错误: {type(e).__name__}: {e}')
    import traceback
    traceback.print_exc()
