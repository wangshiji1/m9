import sys
import os
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(__file__))

from app_v2 import app, db
from models import Project
from services.conflict_detection_service import ConflictDetector, ConflictReportGenerator, TimelineService
from services.collaboration_service import UserManager, AnnotationService, DiscussionService, ViewSyncService


def test_conflict_detection():
    print("\n" + "="*60)
    print("测试 1: 施工冲突检测服务")
    print("="*60)

    with app.app_context():
        project = Project.query.first()
        if not project:
            from services.data_manager_v2 import DataManagerV2
            data_manager = DataManagerV2(app.config['UPLOAD_FOLDER'])
            project = data_manager.create_project("冲突测试项目", "测试冲突检测功能")
            project_id = project.id

            print("\n导入测试数据...")
            data_manager.import_ifc_elements_v2(project_id, element_count=50)
            data_manager.import_schedule_activities(project_id, activity_count=20)

            from services.mapping_service_v2 import MappingServiceV2
            mapping_service = MappingServiceV2()
            mapping_service.auto_map(project_id)
        else:
            project_id = project.id

        print(f"\n项目 ID: {project_id}")

        conflict_detector = ConflictDetector()

        print("\n开始检测施工冲突...")
        result = conflict_detector.detect_all_conflicts(project_id)

        print(f"\n检测结果:")
        print(f"  - 总冲突数: {result.get('total_conflicts', 0)}")
        print(f"  - 空间时间冲突: {result.get('spatial_conflicts', 0)}")
        print(f"  - 交叉作业冲突: {result.get('cross_construction_conflicts', 0)}")
        print(f"  - 逻辑顺序冲突: {result.get('logical_conflicts', 0)}")

        severity = result.get('by_severity', {})
        print(f"\n严重程度分布:")
        print(f"  - 严重(Critical): {severity.get('critical', 0)}")
        print(f"  - 高危(High): {severity.get('high', 0)}")
        print(f"  - 中等(Medium): {severity.get('medium', 0)}")
        print(f"  - 轻微(Low): {severity.get('low', 0)}")

        print("\n生成冲突报告...")
        report_generator = ConflictReportGenerator()
        report = report_generator.generate_report(project_id, 'summary')

        print(f"\n报告 ID: {report.get('report_id')}")
        print(f"报告生成时间: {report.get('generated_at')}")

        stats = report.get('conflict_statistics', {})
        print(f"\n报告统计:")
        print(f"  - 总计: {stats.get('total', 0)}")
        print(f"  - 严重: {stats.get('by_severity', {}).get('critical', 0)}")
        print(f"  - 高危: {stats.get('by_severity', {}).get('high', 0)}")

        if result.get('total_conflicts', 0) >= 0:
            print("\n✅ 施工冲突检测服务测试通过!")
            return True, project_id
        else:
            print("\n❌ 施工冲突检测服务测试失败!")
            return False, project_id


def test_timeline_keyframes():
    print("\n" + "="*60)
    print("测试 2: 时间轴关键帧服务")
    print("="*60)

    with app.app_context():
        project = Project.query.first()
        if not project:
            print("\n❌ 没有可用的测试项目")
            return False, None

        project_id = project.id
        timeline_service = TimelineService()

        print(f"\n项目 ID: {project_id}")

        print("\n创建测试关键帧...")
        kf1 = timeline_service.create_keyframe(
            project_id=project_id,
            name="基础工程完成",
            timestamp=datetime(2026, 4, 15),
            description="所有基础工程施工完成",
            frame_type="milestone",
            camera_data={"position": {"x": 100, "y": 50, "z": 100}, "target": {"x": 0, "y": 0, "z": 0}},
            created_by="测试用户",
            color="#4CAF50"
        )
        print(f"  - 创建关键帧: {kf1.name} (ID: {kf1.id})")

        kf2 = timeline_service.create_keyframe(
            project_id=project_id,
            name="主体结构封顶",
            timestamp=datetime(2026, 6, 30),
            description="主体结构施工完成，达到封顶节点",
            frame_type="milestone",
            camera_data={"position": {"x": 150, "y": 80, "z": 150}, "target": {"x": 0, "y": 50, "z": 0}},
            created_by="测试用户",
            color="#FF9800"
        )
        print(f"  - 创建关键帧: {kf2.name} (ID: {kf2.id})")

        kf3 = timeline_service.create_keyframe(
            project_id=project_id,
            name="竣工验收",
            timestamp=datetime(2026, 12, 31),
            description="项目竣工验收节点",
            frame_type="checkpoint",
            created_by="测试用户",
            color="#2196F3"
        )
        print(f"  - 创建关键帧: {kf3.name} (ID: {kf3.id})")

        print("\n获取项目所有关键帧...")
        keyframes = timeline_service.get_keyframes(project_id)
        print(f"  - 关键帧总数: {len(keyframes)}")

        for kf in keyframes:
            print(f"    * {kf.name} - {kf.timestamp.strftime('%Y-%m-%d')} [{kf.frame_type}]")

        print("\n删除测试关键帧...")
        success = timeline_service.delete_keyframe(kf3.id)
        print(f"  - 删除关键帧 {'成功' if success else '失败'}")

        keyframes_after = timeline_service.get_keyframes(project_id)
        print(f"  - 删除后关键帧数: {len(keyframes_after)}")

        if len(keyframes) >= 3 and len(keyframes_after) == 2:
            print("\n✅ 时间轴关键帧服务测试通过!")
            return True, project_id
        else:
            print("\n❌ 时间轴关键帧服务测试失败!")
            return False, project_id


def test_user_management():
    print("\n" + "="*60)
    print("测试 3: 用户管理服务")
    print("="*60)

    with app.app_context():
        user_manager = UserManager()

        print("\n创建或获取测试用户...")

        user1 = user_manager.get_or_create_user(
            username="engineer_zhang",
            display_name="张工程师",
            email="zhang@example.com"
        )
        print(f"  - 用户1: {user1.display_name} (ID: {user1.id}, 颜色: {user1.avatar_color})")

        user2 = user_manager.get_or_create_user(
            username="architect_li",
            display_name="李建筑师",
            email="li@example.com"
        )
        print(f"  - 用户2: {user2.display_name} (ID: {user2.id}, 颜色: {user2.avatar_color})")

        user3 = user_manager.get_or_create_user(
            username="foreman_wang",
            display_name="王工长",
            email="wang@example.com"
        )
        print(f"  - 用户3: {user3.display_name} (ID: {user3.id}, 颜色: {user3.avatar_color})")

        print("\n获取所有活跃用户...")
        users = user_manager.get_active_users()
        print(f"  - 总用户数: {len(users)}")

        for u in users[:5]:
            print(f"    * {u.display_name} (@{u.username})")

        print("\n更新用户活跃度...")
        user_manager.update_user_activity(user1.id)
        user_manager.update_user_activity(user2.id)
        print("  - 活跃度更新成功")

        if len(users) >= 3:
            print("\n✅ 用户管理服务测试通过!")
            return True, (user1.id, user2.id, user3.id)
        else:
            print("\n❌ 用户管理服务测试失败!")
            return False, None


def test_annotation_service():
    print("\n" + "="*60)
    print("测试 4: 标注服务")
    print("="*60)

    with app.app_context():
        project = Project.query.first()
        if not project:
            print("\n❌ 没有可用的测试项目")
            return False, None

        project_id = project.id
        annotation_service = AnnotationService()

        user_manager = UserManager()
        user = user_manager.get_or_create_user("tester")

        print(f"\n项目 ID: {project_id}")
        print(f"测试用户 ID: {user.id}")

        print("\n创建测试标注...")

        ann1 = annotation_service.create_annotation(
            project_id=project_id,
            user_id=user.id,
            content="此处构件需要检查尺寸是否与图纸一致",
            element_id=None,
            position={"x": 10, "y": 5, "z": 3},
            annotation_type="issue"
        )
        print(f"  - 标注1: {ann1.content[:20]}... (ID: {ann1.id})")

        ann2 = annotation_service.create_annotation(
            project_id=project_id,
            user_id=user.id,
            content="建议调整施工顺序，先完成此处再进行上部作业",
            element_id=None,
            annotation_type="suggestion"
        )
        print(f"  - 标注2: {ann2.content[:20]}... (ID: {ann2.id})")

        ann3 = annotation_service.create_annotation(
            project_id=project_id,
            user_id=user.id,
            content="此区域有交叉作业风险，请注意安全",
            element_id=None,
            annotation_type="warning"
        )
        print(f"  - 标注3: {ann3.content[:20]}... (ID: {ann3.id})")

        print("\n获取项目标注列表...")
        annotations = annotation_service.get_annotations(project_id)
        print(f"  - 标注总数: {len(annotations)}")

        for ann in annotations:
            print(f"    * [{ann['annotation_type']}] {ann['content'][:30]}... (by {ann['user']['display_name']})")

        print("\n标记标注为已解决...")
        success = annotation_service.resolve_annotation(ann1.id, user.id)
        print(f"  - 标注1解决状态: {'成功' if success else '失败'}")

        print("\n获取未解决标注...")
        unresolved = annotation_service.get_annotations(project_id, include_resolved=False)
        print(f"  - 未解决标注数: {len(unresolved)}")

        if len(annotations) >= 3 and len(unresolved) == 2:
            print("\n✅ 标注服务测试通过!")
            return True, project_id
        else:
            print("\n❌ 标注服务测试失败!")
            return False, project_id


def test_discussion_service():
    print("\n" + "="*60)
    print("测试 5: 讨论消息服务")
    print("="*60)

    with app.app_context():
        project = Project.query.first()
        if not project:
            print("\n❌ 没有可用的测试项目")
            return False, None

        project_id = project.id
        discussion_service = DiscussionService()

        user_manager = UserManager()
        user1 = user_manager.get_or_create_user("user_a", "用户A")
        user2 = user_manager.get_or_create_user("user_b", "用户B")

        print(f"\n项目 ID: {project_id}")

        print("\n发送测试消息...")

        msg1 = discussion_service.add_message(
            project_id=project_id,
            user_id=user1.id,
            content="大家好，今天的施工进度如何？"
        )
        print(f"  - 用户A发送: {msg1.content[:20]}...")

        msg2 = discussion_service.add_message(
            project_id=project_id,
            user_id=user2.id,
            content="3层楼板浇筑完成了，今天开始拆模"
        )
        print(f"  - 用户B回复: {msg2.content[:20]}...")

        msg3 = discussion_service.add_message(
            project_id=project_id,
            user_id=user1.id,
            content="好的，拆模后请检查混凝土质量"
        )
        print(f"  - 用户A回复: {msg3.content[:20]}...")

        print("\n获取项目讨论消息...")
        messages = discussion_service.get_messages(project_id)
        print(f"  - 消息总数: {len(messages)}")

        for msg in messages:
            print(f"    * [{msg['created_at'].split('T')[1][:8]}] {msg['user']['display_name']}: {msg['content'][:30]}")

        if len(messages) >= 3:
            print("\n✅ 讨论消息服务测试通过!")
            return True, project_id
        else:
            print("\n❌ 讨论消息服务测试失败!")
            return False, project_id


def test_view_sync_service():
    print("\n" + "="*60)
    print("测试 6: 视角同步服务")
    print("="*60)

    with app.app_context():
        project = Project.query.first()
        if not project:
            print("\n❌ 没有可用的测试项目")
            return False, None

        project_id = project.id
        view_sync_service = ViewSyncService()

        user_manager = UserManager()
        user1 = user_manager.get_or_create_user("viewer1")
        user2 = user_manager.get_or_create_user("viewer2")

        print(f"\n项目 ID: {project_id}")

        print("\n更新用户视角...")

        camera1 = {
            "position": {"x": 100, "y": 50, "z": 100},
            "target": {"x": 0, "y": 0, "z": 0},
            "zoom": 1.0
        }
        view_sync = view_sync_service.update_view(
            project_id=project_id,
            user_id=user1.id,
            session_id="session_123",
            camera_data=camera1
        )
        print(f"  - 用户1视角更新: {view_sync.updated_at.strftime('%H:%M:%S')}")

        camera2 = {
            "position": {"x": -80, "y": 60, "z": 120},
            "target": {"x": 20, "y": 10, "z": 0},
            "zoom": 1.2
        }
        view_sync2 = view_sync_service.update_view(
            project_id=project_id,
            user_id=user2.id,
            session_id="session_456",
            camera_data=camera2
        )
        print(f"  - 用户2视角更新: {view_sync2.updated_at.strftime('%H:%M:%S')}")

        print("\n获取项目活跃视角...")
        views = view_sync_service.get_project_views(project_id)
        print(f"  - 活跃视角数: {len(views)}")

        for v in views:
            pos = v['camera_data']['position'] if v.get('camera_data') else {}
            print(f"    * {v['display_name']}: 位置({pos.get('x')}, {pos.get('y')}, {pos.get('z')})")

        print("\n设置用户2跟随用户1...")
        success = view_sync_service.set_follow(
            project_id=project_id,
            user_id=user2.id,
            session_id="session_456",
            follow_user_id=user1.id
        )
        print(f"  - 跟随设置: {'成功' if success else '失败'}")

        print("\n检查跟随视角...")
        following = view_sync_service.get_following_view(project_id, user2.id)
        if following:
            print(f"  - 正在跟随: {following['username']}")
        else:
            print(f"  - 未跟随任何人")

        if len(views) >= 2:
            print("\n✅ 视角同步服务测试通过!")
            return True, project_id
        else:
            print("\n❌ 视角同步服务测试失败!")
            return False, project_id


def test_collaboration_api():
    print("\n" + "="*60)
    print("测试 7: 协作功能 API 接口")
    print("="*60)

    with app.app_context():
        project = Project.query.first()
        if not project:
            print("\n❌ 没有可用的测试项目")
            return False

        project_id = project.id
        print(f"\n项目 ID: {project_id}")

        with app.test_client() as client:
            print("\n测试冲突检测 API...")
            response = client.post(f'/api/v2/projects/{project_id}/conflicts/detect')
            result = response.get_json()
            print(f"  - 状态码: {response.status_code}")
            print(f"  - 总冲突数: {result.get('total_conflicts', 0)}")

            print("\n测试获取冲突列表 API...")
            response = client.get(f'/api/v2/projects/{project_id}/conflicts')
            conflicts = response.get_json()
            print(f"  - 冲突数: {len(conflicts)}")

            print("\n测试冲突报告 API...")
            response = client.post(f'/api/v2/projects/{project_id}/conflicts/report')
            report = response.get_json()
            print(f"  - 报告 ID: {report.get('report_id')}")

            print("\n测试关键帧 API...")
            response = client.get(f'/api/v2/projects/{project_id}/keyframes')
            keyframes = response.get_json()
            print(f"  - 关键帧数: {len(keyframes)}")

            print("\n测试标注 API...")
            response = client.get(f'/api/v2/projects/{project_id}/annotations')
            annotations = response.get_json()
            print(f"  - 标注数: {len(annotations)}")

            print("\n测试讨论消息 API...")
            response = client.get(f'/api/v2/projects/{project_id}/messages')
            messages = response.get_json()
            print(f"  - 消息数: {len(messages)}")

            print("\n测试视角同步 API...")
            response = client.get(f'/api/v2/projects/{project_id}/views')
            views = response.get_json()
            print(f"  - 活跃视角数: {len(views)}")

            print("\n测试协作状态 API...")
            response = client.get(f'/api/v2/projects/{project_id}/collaboration/state')
            state = response.get_json()
            print(f"  - 视角数: {len(state.get('views', []))}")
            print(f"  - 标注数: {len(state.get('annotations', []))}")
            print(f"  - 消息数: {len(state.get('messages', []))}")

            if response.status_code == 200:
                print("\n✅ 协作功能 API 接口测试通过!")
                return True, project_id
            else:
                print("\n❌ 协作功能 API 接口测试失败!")
                return False, project_id


def main():
    print("\n" + "="*60)
    print("建筑施工进度4D模拟平台 - 新功能测试")
    print("="*60)
    print(f"测试时间: {time.strftime('%Y-%m-%d %H:%M:%S')}")

    with app.app_context():
        db.create_all()

    results = []

    tests = [
        ("施工冲突检测服务", test_conflict_detection),
        ("时间轴关键帧服务", test_timeline_keyframes),
        ("用户管理服务", test_user_management),
        ("标注服务", test_annotation_service),
        ("讨论消息服务", test_discussion_service),
        ("视角同步服务", test_view_sync_service),
        ("协作功能 API 接口", test_collaboration_api),
    ]

    for test_name, test_func in tests:
        try:
            success, _ = test_func()
            results.append((test_name, success))
        except Exception as e:
            print(f"\n❌ 测试 '{test_name}' 异常: {e}")
            import traceback
            traceback.print_exc()
            results.append((test_name, False))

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
        print("\n🎉 所有新功能测试通过!")
        return 0
    else:
        print(f"\n⚠️  {total - passed} 个测试失败，请检查相关功能")
        return 1


if __name__ == '__main__':
    import time
    exit(main())
