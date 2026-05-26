import sys
import os
import gc
import time
import tracemalloc

sys.path.insert(0, os.path.dirname(__file__))

from app_v2 import app, db, data_manager, mapping_service
from models import Project


def test_memory_management():
    print("\n" + "="*60)
    print("测试 1: IFC 导入内存溢出修复")
    print("="*60)

    tracemalloc.start()

    with app.app_context():
        project = data_manager.create_project(
            "内存测试项目",
            "测试大量构件导入时的内存管理"
        )
        project_id = project.id

        print(f"\n创建测试项目: {project.name} (ID: {project_id})")

        print("\n开始导入模拟的大型IFC模型 (1000个构件)...")
        result = data_manager.import_ifc_elements_v2(project_id, element_count=1000)

        print(f"\n导入结果:")
        print(f"  - 总构件数: {result.get('total_elements', 0)}")
        print(f"  - 导入数: {result.get('imported', 0)}")
        print(f"  - 更新数: {result.get('updated', 0)}")
        print(f"  - 批次数: {result.get('batches_processed', 0)}")
        print(f"  - GC次数: {result.get('gc_runs', 0)}")
        print(f"  - 峰值内存: {result.get('peak_memory_mb', 0):.2f} MB")
        print(f"  - 耗时: {result.get('processing_time', 0):.3f} 秒")

        peak_memory = tracemalloc.get_traced_memory()[1] / (1024 * 1024)
        print(f"\ntracemalloc 峰值内存: {peak_memory:.2f} MB")

        tracemalloc.stop()

        elements = data_manager.list_elements(project_id)
        print(f"\n验证: 数据库中实际构件数 = {len(elements)}")

        if peak_memory < 500 and len(elements) >= 1000:
            print("✅ 内存溢出修复验证通过!")
            return True, project_id
        else:
            print("❌ 内存溢出修复验证失败!")
            return False, project_id


def test_code_matching():
    print("\n" + "="*60)
    print("测试 2: 构件编码识别与关联修复")
    print("="*60)

    with app.app_context():
        project = data_manager.create_project(
            "编码匹配测试项目",
            "测试构件编码识别和自动匹配功能"
        )
        project_id = project.id

        print(f"\n创建测试项目: {project.name} (ID: {project_id})")

        print("\n导入测试构件 (包含不同编码格式)...")
        ifc_result = data_manager.import_ifc_elements_v2(project_id, element_count=200)
        print(f"导入 {ifc_result.get('imported', 0)} 个构件")

        print("\n导入测试进度计划 (包含构件编码引用)...")
        schedule_result = data_manager.import_schedule_activities(project_id, activity_count=30)
        print(f"导入 {schedule_result.get('imported', 0)} 个活动")

        print("\n执行自动映射 (使用增强的编码匹配算法)...")
        mapping_result = mapping_service.auto_map(project_id)

        print(f"\n映射结果:")
        print(f"  - 总构件数: {mapping_result.get('total_elements', 0)}")
        print(f"  - 总活动数: {mapping_result.get('total_activities', 0)}")
        print(f"  - 已映射: {mapping_result.get('mapped_elements', 0)}")
        print(f"  - 未映射: {mapping_result.get('unmapped_elements', 0)}")
        print(f"  - 映射率: {mapping_result.get('mapping_rate', 0)*100:.1f}%")
        print(f"  - 平均置信度: {mapping_result.get('average_confidence', 0)*100:.1f}%")

        code_stats = mapping_result.get('code_match_stats', {})
        if code_stats:
            print(f"\n编码匹配统计:")
            print(f"  - 精确匹配: {code_stats.get('exact_matches', 0)}")
            print(f"  - 模糊匹配: {code_stats.get('fuzzy_matches', 0)}")
            print(f"  - 提取编码数: {code_stats.get('total_codes_extracted', 0)}")
            print(f"  - 识别编码模式: {code_stats.get('pattern_matches', {})}")

        quality = mapping_service.analyze_mapping_quality(project_id)
        print(f"\n映射质量分析:")
        print(f"  - 高置信度 (>0.8): {quality.get('high_confidence', 0)}")
        print(f"  - 中置信度 (0.5-0.8): {quality.get('medium_confidence', 0)}")
        print(f"  - 低置信度 (<0.5): {quality.get('low_confidence', 0)}")

        if mapping_result.get('mapping_rate', 0) >= 0.6:
            print("\n✅ 构件编码识别与关联修复验证通过!")
            return True, project_id
        else:
            print("\n❌ 构件编码识别与关联修复验证失败!")
            return False, project_id


def test_4d_data_generation():
    print("\n" + "="*60)
    print("测试 3: 4D数据生成与时间线")
    print("="*60)

    with app.app_context():
        project = data_manager.create_project(
            "4D数据测试项目",
            "测试4D数据生成和时间线功能"
        )
        project_id = project.id

        print(f"\n创建测试项目: {project.name} (ID: {project_id})")

        print("\n初始化完整数据...")
        ifc_result = data_manager.import_ifc_elements_v2(project_id, element_count=100)
        schedule_result = data_manager.import_schedule_activities(project_id, activity_count=30)
        mapping_result = mapping_service.auto_map(project_id)

        print(f"\n构件: {ifc_result.get('imported', 0)}, "
              f"活动: {schedule_result.get('imported', 0)}, "
              f"映射: {mapping_result.get('mapped_elements', 0)}")

        print("\n生成完整时间线数据 (间隔30天)...")
        start_time = time.time()
        timeline = mapping_service.get_timeline_data(project_id, interval_days=30)
        elapsed = time.time() - start_time

        print(f"\n时间线数据:")
        print(f"  - 时间点数: {len(timeline.get('timeline', []))}")
        print(f"  - 开始日期: {timeline.get('start_date')}")
        print(f"  - 结束日期: {timeline.get('end_date')}")
        print(f"  - 生成耗时: {elapsed:.3f} 秒")

        print("\n测试单日期4D数据查询...")
        start_time = time.time()
        data4d = mapping_service.get_4d_data(project_id)
        elapsed = time.time() - start_time

        stats = data4d.get('statistics', {})
        print(f"\n4D数据统计:")
        print(f"  - 总构件: {stats.get('total', 0)}")
        print(f"  - 已完成: {stats.get('completed', 0)}")
        print(f"  - 施工中: {stats.get('in_progress', 0)}")
        print(f"  - 未施工: {stats.get('not_started', 0)}")
        print(f"  - 查询耗时: {elapsed:.3f} 秒")

        if len(timeline.get('timeline', [])) > 0 and stats.get('total', 0) > 0:
            print("\n✅ 4D数据生成验证通过!")
            return True, project_id
        else:
            print("\n❌ 4D数据生成验证失败!")
            return False, project_id


def test_api_endpoints():
    print("\n" + "="*60)
    print("测试 4: V2 API 端点")
    print("="*60)

    with app.test_client() as client:
        print("\n测试 /api/v2/health...")
        response = client.get('/api/v2/health')
        data = response.get_json()
        print(f"  状态码: {response.status_code}")
        print(f"  版本: {data.get('version')}")
        print(f"  内存使用: {data.get('memory', {}).get('process_mb', 0):.2f} MB")

        print("\n测试项目创建...")
        response = client.post('/api/projects', json={
            'name': 'API测试项目',
            'description': '通过API创建的测试项目'
        })
        project = response.get_json()
        project_id = project['id']
        print(f"  项目ID: {project_id}")

        print("\n导入少量测试数据...")
        with app.app_context():
            data_manager.import_ifc_elements_v2(project_id, element_count=50)
            data_manager.import_schedule_activities(project_id, activity_count=15)

        print("\n测试 /api/v2/projects/<id>/mapping/auto...")
        response = client.post(f'/api/v2/projects/{project_id}/mapping/auto')
        data = response.get_json()
        print(f"  映射率: {data.get('mapping_rate', 0)*100:.1f}%")
        print(f"  V2版本: {data.get('version')}")
        print(f"  编码匹配启用: {data.get('code_matching_enabled')}")

        print("\n测试 /api/v2/projects/<id>/mapping/quality...")
        response = client.get(f'/api/v2/projects/{project_id}/mapping/quality')
        quality = response.get_json()
        print(f"  高置信度映射: {quality.get('high_confidence', 0)}")
        print(f"  平均置信度: {quality.get('average_confidence', 0)*100:.1f}%")

        print("\n测试构件编码提取 API...")
        response = client.post(f'/api/v2/projects/{project_id}/elements/codes/extract',
                              json={'text': '安装 W-01-A, W-02-B 和 C-003 构件'})
        data = response.get_json()
        print(f"  输入文本: {data.get('text')}")
        print(f"  提取编码: {data.get('codes')}")
        print(f"  标准化编码: {data.get('normalized')}")

        if response.status_code == 200 and data.get('codes'):
            print("\n✅ V2 API端点验证通过!")
            return True, project_id
        else:
            print("\n❌ V2 API端点验证失败!")
            return False, project_id


def test_streaming_elements():
    print("\n" + "="*60)
    print("测试 5: 流式数据传输")
    print("="*60)

    with app.app_context():
        with app.test_client() as client:
            project = data_manager.create_project(
                "流式传输测试项目",
                "测试大数据量流式传输"
            )
            project_id = project.id

            print(f"\n创建测试项目并导入 500 个构件...")
            data_manager.import_ifc_elements_v2(project_id, element_count=500)

            print("\n测试流式获取构件数据 (每批100个)...")
            import json
            response = client.get(f'/api/v2/projects/{project_id}/elements/stream?batch_size=100')

            batches = []
            for line in response.data.decode('utf-8').strip().split('\n'):
                if line:
                    batch = json.loads(line)
                    batches.append(batch)
                    print(f"  批次 {batch['batch']}/{batch['total_batches']}: {len(batch['elements'])} 个构件")

            total_elements = sum(len(b['elements']) for b in batches)
            print(f"\n总计接收: {total_elements} 个构件, {len(batches)} 个批次")

            if total_elements >= 500 and len(batches) >= 5:
                print("\n✅ 流式数据传输验证通过!")
                return True, project_id
            else:
                print("\n❌ 流式数据传输验证失败!")
                return False, project_id


def cleanup_projects(project_ids):
    print("\n" + "="*60)
    print("清理测试数据")
    print("="*60)

    with app.app_context():
        for pid in project_ids:
            try:
                data_manager.delete_project(pid)
                print(f"  删除项目 {pid}: ✓")
            except Exception as e:
                print(f"  删除项目 {pid}: ✗ ({e})")

        gc.collect()
        print("\n垃圾回收完成")


def main():
    print("\n" + "="*60)
    print("建筑施工进度4D模拟平台 - 缺陷修复验证测试")
    print("="*60)
    print(f"测试时间: {time.strftime('%Y-%m-%d %H:%M:%S')}")

    with app.app_context():
        db.create_all()

    results = []
    test_projects = []

    tests = [
        ("IFC导入内存溢出修复", test_memory_management),
        ("构件编码识别与关联修复", test_code_matching),
        ("4D数据生成", test_4d_data_generation),
        ("V2 API端点", test_api_endpoints),
        ("流式数据传输", test_streaming_elements),
    ]

    for test_name, test_func in tests:
        try:
            success, project_id = test_func()
            results.append((test_name, success))
            if project_id:
                test_projects.append(project_id)
        except Exception as e:
            print(f"\n❌ 测试 '{test_name}' 异常: {e}")
            import traceback
            traceback.print_exc()
            results.append((test_name, False))

    cleanup_projects(test_projects)

    print("\n" + "="*60)
    print("测试总结")
    print("="*60)

    passed = sum(1 for _, s in results if s)
    total = len(results)

    for name, success in results:
        status = "✅ 通过" if success else "❌ 失败"
        print(f"  {name}: {status}")

    print(f"\n总计: {passed}/{total} 测试通过")

    if passed == total:
        print("\n🎉 所有缺陷修复验证通过!")
        return 0
    else:
        print(f"\n⚠️  {total - passed} 个测试失败，请检查相关修复")
        return 1


if __name__ == '__main__':
    exit(main())
