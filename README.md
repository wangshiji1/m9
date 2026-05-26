# 建筑施工进度 4D 模拟平台

一个基于 BIM 和 Three.js 的建筑施工进度 4D 模拟平台，实现 BIM 模型与施工进度计划的关联与动态可视化。

## 项目架构

```
m9/
├── backend/                    # 后端服务 (Python + Flask)
│   ├── app.py                 # 主应用，包含所有API路由
│   ├── models.py              # 数据库模型
│   ├── requirements.txt       # Python依赖
│   ├── start.bat              # 后端启动脚本
│   ├── services/
│   │   ├── data_manager.py    # 项目数据管理服务
│   │   ├── mapping_service.py # 4D数据映射服务
│   │   └── analysis_service.py # 进度分析服务
│   ├── utils/
│   │   ├── ifc_parser.py      # IFC文件解析器
│   │   └── excel_parser.py    # Excel进度计划解析器
│   ├── uploads/               # 文件上传目录
│   └── bim4d.db               # SQLite数据库(运行时生成)
└── frontend/                   # 前端应用 (Three.js + Chart.js)
    ├── index.html             # 主页面
    ├── start.bat              # 前端启动脚本
    ├── css/
    │   └── style.css          # 样式文件
    ├── js/
    │   ├── api.js             # API客户端
    │   ├── viewer.js          # Three.js 4D查看器
    │   ├── timeline.js        # 时间轴控制器
    │   ├── analysis.js        # 分析图表模块
    │   └── main.js            # 主应用入口
    └── data/                  # 前端数据目录
```

## 核心功能模块

### 1. 后端项目数据管理服务
- 支持导入 IFC 格式的 BIM 模型文件
- 支持导入 Excel 格式的施工进度计划
- 存储构件信息、进度节点、时间关联关系
- 提供完整的 CRUD API

### 2. 后端 4D 数据映射服务
- 自动关联 BIM 构件与施工进度活动
- 基于楼层、类别、名称等多维度匹配
- 支持手动调整映射关系
- 计算构件施工状态随时间变化

### 3. 前端 Three.js 4D 施工模拟模块
- 加载并渲染 BIM 模型
- 时间轴动态播放施工进度
- 构件高亮与信息查询
- 多视角切换（透视、俯视、正视、侧视）
- 按进度状态着色（已完成/施工中/未施工）
- 楼层和构件类型筛选

### 4. 进度分析模块
- 各阶段施工进度统计
- 构件完成率分析
- 按楼层、按类型的进度分布
- 挣值分析（EVA）
- 多种可视化图表
- 进度报表导出

## 技术栈

### 后端
- Python 3.8+
- Flask 3.0 - Web框架
- SQLAlchemy 2.0 - ORM
- SQLite - 数据库
- pandas + openpyxl - Excel处理
- IfcOpenShell - IFC文件解析

### 前端
- Three.js - 3D渲染引擎
- Chart.js - 图表可视化
- 原生HTML/CSS/JavaScript

## 快速开始

### 1. 启动后端服务

```bash
cd backend
start.bat
```

或手动执行：
```bash
cd backend
pip install -r requirements.txt
python app.py
```

后端服务将在 `http://localhost:5000` 启动

### 2. 启动前端服务

```bash
cd frontend
start.bat
```

或手动执行：
```bash
cd frontend
python -m http.server 8000
```

前端服务将在 `http://localhost:8000` 启动

### 3. 访问应用

在浏览器中打开 `http://localhost:8000`

## 使用说明

### 初始化示例数据

1. 点击"新建项目"创建一个新项目
2. 选择刚创建的项目
3. 点击"初始化示例数据"按钮
4. 系统将自动生成：
   - 11层建筑的BIM构件（墙、楼板、柱、梁、门、窗、楼梯）
   - 完整的施工进度计划（基础工程到竣工验收）
   - 自动建立构件与进度活动的映射关系

### 4D 模拟操作

1. 使用底部时间轴的播放/暂停/重置按钮控制模拟
2. 拖动时间轴滑块手动调整时间点
3. 调整播放速度（0.5x 到 10x）
4. 点击任意构件查看详细信息
5. 使用左侧控制面板：
   - 切换视图角度
   - 显示/隐藏网格和坐标轴
   - 按进度或按类型着色
   - 按楼层或构件类型筛选

### 进度分析

1. 切换到"进度分析"标签页
2. 查看项目概览指标
3. 切换不同图表类型：
   - 总体进度（环形图）
   - 按阶段（柱状图）
   - 按楼层（横向柱状图）
   - 按构件（饼图）
   - 时间线（折线图）
4. 查看挣值分析指标
5. 导出进度报告（JSON格式）

### 数据管理

1. 切换到"进度计划"标签页
2. 上传 IFC 文件或 Excel 进度计划
3. 查看施工活动列表
4. 切换到"数据映射"标签页
5. 执行自动映射或手动创建映射关系

## API 接口文档

### 项目管理
- `GET /api/projects` - 获取项目列表
- `POST /api/projects` - 创建项目
- `GET /api/projects/<id>` - 获取项目详情
- `PUT /api/projects/<id>` - 更新项目
- `DELETE /api/projects/<id>` - 删除项目

### 文件上传
- `POST /api/projects/<id>/upload/ifc` - 上传IFC文件
- `POST /api/projects/<id>/upload/schedule` - 上传进度计划

### BIM 构件
- `GET /api/projects/<id>/elements` - 获取构件列表
- `GET /api/projects/<id>/elements/<eid>` - 获取构件详情
- `GET /api/projects/<id>/elements/categories` - 获取构件分类
- `GET /api/projects/<id>/levels` - 获取楼层列表

### 进度活动
- `GET /api/projects/<id>/activities` - 获取活动列表
- `GET /api/projects/<id>/activities/<aid>` - 获取活动详情

### 数据映射
- `POST /api/projects/<id>/mapping/auto` - 执行自动映射
- `POST /api/projects/<id>/mapping` - 创建手动映射
- `GET /api/projects/<id>/mapping` - 获取映射列表
- `DELETE /api/mapping/<id>` - 删除映射

### 4D 数据
- `GET /api/projects/<id>/4d` - 获取指定日期的4D数据
- `GET /api/projects/<id>/timeline` - 获取时间轴数据

### 进度更新
- `POST /api/projects/<id>/progress` - 添加进度记录

### 分析接口
- `GET /api/projects/<id>/analysis/summary` - 项目概览
- `GET /api/projects/<id>/analysis/phase` - 按阶段分析
- `GET /api/projects/<id>/analysis/level` - 按楼层分析
- `GET /api/projects/<id>/analysis/category` - 按类别分析
- `GET /api/projects/<id>/analysis/eva` - 挣值分析
- `GET /api/projects/<id>/analysis/report` - 导出报告
- `GET /api/projects/<id>/analysis/chart/<type>` - 获取图表数据

## 数据库模型

### Project（项目）
- id, name, description, created_at
- ifc_file_path, schedule_file_path

### BIMElement（BIM构件）
- id, project_id, ifc_id, name, type, category, level
- volume, area, material
- properties (JSON), geometry_data (JSON)

### ScheduleActivity（进度活动）
- id, project_id, activity_id, name, description
- start_date, end_date, duration, progress, status
- predecessors (JSON), phase, responsible_party

### ElementScheduleMapping（构件-活动映射）
- id, project_id, element_id, activity_id
- mapping_type, confidence, created_at

### ProgressRecord（进度记录）
- id, project_id, record_date, element_id, activity_id
- status, progress_percent, notes

## 颜色编码

| 状态 | 颜色 | 说明 |
|------|------|------|
| 已完成 | 🟢 #4CAF50 | 绿色 |
| 施工中 | 🟡 #FFC107 | 黄色 |
| 未施工 | ⚪ #9E9E9E | 灰色 |
| 选中 | 🔵 #2196F3 | 蓝色 |

## 注意事项

1. 确保后端服务在使用前端之前已经启动
2. IfcOpenShell 依赖可能需要单独安装（可选）
3. 系统已内置示例数据生成功能，无需真实文件即可体验完整功能
4. 实际项目中建议使用 PostgreSQL 替代 SQLite
5. 大体积 IFC 文件建议使用 web-ifc-three 在前端直接解析

## 开发计划

- [ ] 支持 IFC 文件在前端直接解析和渲染
- [ ] 添加碰撞检测功能
- [ ] 支持多人协作
- [ ] 添加通知提醒功能
- [ ] 移动端适配
- [ ] 集成更多BIM格式支持
