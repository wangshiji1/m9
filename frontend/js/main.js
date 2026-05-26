class BIM4DApp {
    constructor() {
        this.currentProjectId = null;
        this.currentUser = null;
        this.viewer = null;
        this.timeline = null;
        this.analysis = null;
        this.conflictModule = null;
        this.collabModule = null;
        this.elementsData = [];
        this.activitiesData = [];

        this.init();
    }

    init() {
        this.useV2Viewer = typeof BIMViewerV2 !== 'undefined';
        this.useEnhancedTimeline = typeof TimelineControllerEnhanced !== 'undefined';

        if (this.useV2Viewer) {
            console.log('Using BIMViewerV2 (Performance Optimized)');
            this.viewer = new BIMViewerV2('viewer', {
                instanceThreshold: 50,
                maxInstancedPerGroup: 1000,
                useInstancing: true,
                showStats: true
            });
        } else {
            console.log('Using BIMViewer (Basic)');
            this.viewer = new BIMViewer('viewer');
        }

        if (this.useEnhancedTimeline) {
            console.log('Using TimelineControllerEnhanced');
            this.timeline = new TimelineControllerEnhanced();
        } else {
            this.timeline = new TimelineController();
        }

        this.analysis = new AnalysisModule();

        this.setupEventListeners();
        this.loadProjects();
        this.setupTimelineCallback();
        this.setupPerfMonitorCallback();

        this.checkBackendHealth();

        setTimeout(() => {
            this.initCollaborationFeatures();
        }, 500);
    }

    initCollaborationFeatures() {
        if (typeof ConflictDetectionModule !== 'undefined') {
            this.conflictModule = new ConflictDetectionModule();
            this.conflictModule.init();
        }

        if (typeof CollaborationModule !== 'undefined') {
            this.collabModule = new CollaborationModule();
            this.collabModule.init();
        }
    }

    async checkBackendHealth() {
        try {
            await api.health();
            console.log('Backend connection successful');
        } catch (error) {
            console.warn('Backend not available, please start the backend server');
        }
    }

    setupEventListeners() {
        document.getElementById('createProjectBtn').addEventListener('click', () => this.showCreateProjectModal());
        document.getElementById('initSampleBtn').addEventListener('click', () => this.initSampleData());

        document.getElementById('projectSelect').addEventListener('change', (e) => {
            const projectId = parseInt(e.target.value);
            if (projectId) {
                this.loadProject(projectId);
            }
        });

        document.querySelectorAll('.tab-btn').forEach(btn => {
            btn.addEventListener('click', (e) => this.switchTab(e.target.dataset.tab));
        });

        document.querySelectorAll('.view-controls button').forEach(btn => {
            btn.addEventListener('click', (e) => this.viewer.setView(e.target.dataset.view));
        });

        document.getElementById('showGrid').addEventListener('change', (e) => {
            this.viewer.setShowGrid(e.target.checked);
        });

        document.getElementById('showAxes').addEventListener('change', (e) => {
            this.viewer.setShowAxes(e.target.checked);
        });

        document.getElementById('colorByStatus').addEventListener('change', (e) => {
            this.viewer.setColorByStatus(e.target.checked);
        });

        document.getElementById('filterLevel').addEventListener('change', (e) => {
            this.viewer.setFilterLevel(e.target.value);
        });

        document.getElementById('filterCategory').addEventListener('change', (e) => {
            this.viewer.setFilterCategory(e.target.value);
        });

        document.getElementById('uploadIfcBtn').addEventListener('click', () => this.uploadIfc());
        document.getElementById('uploadScheduleBtn').addEventListener('click', () => this.uploadSchedule());

        document.getElementById('autoMapBtn').addEventListener('click', () => this.runAutoMapping());
        document.getElementById('manualMapBtn').addEventListener('click', () => this.createManualMapping());

        document.querySelector('.modal .close').addEventListener('click', () => this.hideModal());
        document.getElementById('modal').addEventListener('click', (e) => {
            if (e.target.id === 'modal') this.hideModal();
        });
    }

    setupTimelineCallback() {
        this.timeline.setOnDateChange(async (date) => {
            if (this.currentProjectId) {
                try {
                    const data4d = await api.get4DData(this.currentProjectId, date.toISOString());
                    this.viewer.update4DData(data4d);
                } catch (error) {
                    console.error('Failed to update 4D data:', error);
                }
            }
        });
    }

    setupPerfMonitorCallback() {
        if (this.useV2Viewer && this.viewer.perfMonitor) {
            this.viewer.perfMonitor.setStatsCallback((stats) => {
                this.updatePerfStats(stats);
            });
        }
    }

    updatePerfStats(stats) {
        const fpsEl = document.getElementById('statFps');
        const qualityEl = document.getElementById('statQuality');
        const instancedEl = document.getElementById('statInstanced');

        if (fpsEl) {
            const fps = Math.round(stats.fps);
            fpsEl.textContent = fps;
            if (fps >= 50) fpsEl.className = 'stat-value completed';
            else if (fps >= 25) fpsEl.className = 'stat-value in-progress';
            else fpsEl.className = 'stat-value not-started';
        }

        if (qualityEl) {
            const qualityNames = { 0: '极低', 1: '低', 2: '中', 3: '高' };
            qualityEl.textContent = qualityNames[stats.qualityLevel] || '中';
        }

        if (instancedEl && stats.instancedMeshes !== undefined) {
            instancedEl.textContent = stats.instancedMeshes;
        }
    }

    async loadProjects() {
        try {
            const projects = await api.getProjects();
            const select = document.getElementById('projectSelect');
            select.innerHTML = '<option value="">-- 选择项目 --</option>';

            projects.forEach(project => {
                const option = document.createElement('option');
                option.value = project.id;
                option.textContent = project.name;
                select.appendChild(option);
            });

            if (projects.length > 0) {
                select.value = projects[0].id;
                this.loadProject(projects[0].id);
            }
        } catch (error) {
            console.error('Failed to load projects:', error);
        }
    }

    async loadProject(projectId) {
        this.currentProjectId = projectId;
        this.analysis.setProject(projectId);

        try {
            const [elements, activities, summary] = await Promise.all([
                api.getElements(projectId),
                api.getActivities(projectId),
                api.getAnalysisSummary(projectId)
            ]);

            this.elementsData = elements;
            this.activitiesData = activities;

            if (elements.length > 0) {
                this.viewer.loadElements(elements);
            }

            if (activities.length > 0 && summary.time_range) {
                this.timeline.setProject(projectId, summary.time_range.start, summary.time_range.end);
            }

            this.updateFilters();
            this.renderActivityList();
            this.updateMappingSelects();
            this.loadMappings();

            if (elements.length > 0 && activities.length > 0) {
                const data4d = await api.get4DData(projectId, this.timeline.getCurrentDateISO());
                this.viewer.update4DData(data4d);
            }
        } catch (error) {
            console.error('Failed to load project:', error);
        }
    }

    updateFilters() {
        const levelSelect = document.getElementById('filterLevel');
        const categorySelect = document.getElementById('filterCategory');

        const levels = [...new Set(this.elementsData.map(e => e.level).filter(Boolean))];
        const categories = [...new Set(this.elementsData.map(e => e.category).filter(Boolean))];

        levelSelect.innerHTML = '<option value="">所有楼层</option>';
        categorySelect.innerHTML = '<option value="">所有类型</option>';

        levels.forEach(level => {
            const option = document.createElement('option');
            option.value = level;
            option.textContent = level;
            levelSelect.appendChild(option);
        });

        categories.forEach(category => {
            const option = document.createElement('option');
            option.value = category;
            option.textContent = category;
            categorySelect.appendChild(option);
        });
    }

    renderActivityList() {
        const container = document.getElementById('activityList');

        container.innerHTML = this.activitiesData.map(activity => {
            const progress = activity.progress || 0;
            const statusMap = {
                'not_started': '未开始',
                'in_progress': '进行中',
                'completed': '已完成'
            };

            return `
                <div class="activity-item ${activity.status}" data-activity-id="${activity.id}">
                    <div class="activity-name">${activity.name}</div>
                    <div class="activity-date">
                        ${activity.start_date ? activity.start_date.split('T')[0] : ''} - 
                        ${activity.end_date ? activity.end_date.split('T')[0] : ''}
                    </div>
                    <div class="activity-date" style="color: #666;">
                        ${statusMap[activity.status] || activity.status} | ${activity.phase || ''}
                    </div>
                    <div class="activity-progress">
                        <div class="progress-bar" style="width: ${progress}%"></div>
                    </div>
                </div>
            `;
        }).join('');
    }

    updateMappingSelects() {
        const elementSelect = document.getElementById('mappingElement');
        const activitySelect = document.getElementById('mappingActivity');

        elementSelect.innerHTML = '<option value="">-- 选择构件 --</option>';
        activitySelect.innerHTML = '<option value="">-- 选择活动 --</option>';

        this.elementsData.forEach(element => {
            const option = document.createElement('option');
            option.value = element.id;
            option.textContent = `${element.name} (${element.category}, ${element.level})`;
            elementSelect.appendChild(option);
        });

        this.activitiesData.forEach(activity => {
            const option = document.createElement('option');
            option.value = activity.id;
            option.textContent = `${activity.name} (${activity.phase || '未分类'})`;
            activitySelect.appendChild(option);
        });
    }

    async loadMappings() {
        if (!this.currentProjectId) return;

        try {
            const mappings = await api.getMappings(this.currentProjectId);
            this.renderMappingList(mappings);
        } catch (error) {
            console.error('Failed to load mappings:', error);
        }
    }

    renderMappingList(mappings) {
        const container = document.getElementById('mappingList');

        if (mappings.length === 0) {
            container.innerHTML = '<div style="color: #888; text-align: center; padding: 20px;">暂无映射关系</div>';
            return;
        }

        container.innerHTML = mappings.map(mapping => `
            <div class="mapping-item">
                <div class="mapping-info">
                    <div>${mapping.element_name || '未知构件'}</div>
                    <div style="color: #888; font-size: 10px;">→ ${mapping.activity_name || '未知活动'}</div>
                    <div style="color: #666; font-size: 10px;">
                        ${mapping.mapping_type === 'manual' ? '手动' : '自动'} | 置信度: ${(mapping.confidence * 100).toFixed(0)}%
                    </div>
                </div>
                <div class="mapping-actions">
                    <button onclick="app.deleteMapping(${mapping.id})">删除</button>
                </div>
            </div>
        `).join('');
    }

    async deleteMapping(mappingId) {
        try {
            await api.deleteMapping(mappingId);
            this.loadMappings();
        } catch (error) {
            alert('删除失败: ' + error.message);
        }
    }

    async runAutoMapping() {
        if (!this.currentProjectId) {
            alert('请先选择项目');
            return;
        }

        try {
            const result = await api.autoMap(this.currentProjectId);
            const resultDiv = document.getElementById('mappingResult');
            resultDiv.innerHTML = `
                <strong>自动映射完成!</strong><br>
                总构件数: ${result.total_elements}<br>
                总活动数: ${result.total_activities}<br>
                已映射: ${result.mapped_elements}<br>
                未映射: ${result.unmapped_elements}<br>
                平均置信度: ${(result.average_confidence * 100).toFixed(1)}%
            `;
            resultDiv.style.display = 'block';

            this.loadMappings();

            const data4d = await api.get4DData(this.currentProjectId, this.timeline.getCurrentDateISO());
            this.viewer.update4DData(data4d);

            this.analysis.refresh();
        } catch (error) {
            alert('自动映射失败: ' + error.message);
        }
    }

    async createManualMapping() {
        if (!this.currentProjectId) {
            alert('请先选择项目');
            return;
        }

        const elementId = parseInt(document.getElementById('mappingElement').value);
        const activityId = parseInt(document.getElementById('mappingActivity').value);

        if (!elementId || !activityId) {
            alert('请选择构件和活动');
            return;
        }

        try {
            await api.manualMap(this.currentProjectId, elementId, activityId, 1.0);
            this.loadMappings();

            const data4d = await api.get4DData(this.currentProjectId, this.timeline.getCurrentDateISO());
            this.viewer.update4DData(data4d);

            this.analysis.refresh();
        } catch (error) {
            alert('创建映射失败: ' + error.message);
        }
    }

    showCreateProjectModal() {
        const modal = document.getElementById('modal');
        const body = document.getElementById('modalBody');

        body.innerHTML = `
            <input type="text" id="projectName" placeholder="项目名称" required>
            <textarea id="projectDesc" placeholder="项目描述 (可选)"></textarea>
            <button onclick="app.createProject()">创建项目</button>
        `;

        modal.classList.remove('hidden');
    }

    hideModal() {
        document.getElementById('modal').classList.add('hidden');
    }

    async createProject() {
        const name = document.getElementById('projectName').value.trim();
        const description = document.getElementById('projectDesc').value.trim();

        if (!name) {
            alert('请输入项目名称');
            return;
        }

        try {
            const project = await api.createProject(name, description);
            this.hideModal();
            this.loadProjects();
        } catch (error) {
            alert('创建项目失败: ' + error.message);
        }
    }

    async initSampleData() {
        if (!this.currentProjectId) {
            alert('请先选择或创建一个项目');
            return;
        }

        if (!confirm('确定要初始化示例数据吗？这将生成模拟的BIM构件和施工进度计划。')) {
            return;
        }

        try {
            const result = await api.initSampleData(this.currentProjectId);
            alert(`示例数据初始化完成!\n\n构件: ${result.ifc_import.imported}个\n活动: ${result.schedule_import.imported}个\n映射: ${result.mapping.mapped_elements}个`);
            this.loadProject(this.currentProjectId);
            this.analysis.refresh();
        } catch (error) {
            alert('初始化失败: ' + error.message);
        }
    }

    async uploadIfc() {
        if (!this.currentProjectId) {
            alert('请先选择项目');
            return;
        }

        const fileInput = document.getElementById('ifcFile');
        const file = fileInput.files[0];

        if (!file) {
            alert('请选择IFC文件');
            return;
        }

        try {
            const result = await api.uploadIfc(this.currentProjectId, file);
            alert(`IFC文件上传成功!\n导入了 ${result.imported} 个构件`);
            this.loadProject(this.currentProjectId);
        } catch (error) {
            alert('上传失败: ' + error.message);
        }
    }

    async uploadSchedule() {
        if (!this.currentProjectId) {
            alert('请先选择项目');
            return;
        }

        const fileInput = document.getElementById('scheduleFile');
        const file = fileInput.files[0];

        if (!file) {
            alert('请选择进度计划文件');
            return;
        }

        try {
            const result = await api.uploadSchedule(this.currentProjectId, file);
            alert(`进度计划上传成功!\n导入了 ${result.imported} 个活动`);
            this.loadProject(this.currentProjectId);
        } catch (error) {
            alert('上传失败: ' + error.message);
        }
    }

    switchTab(tabName) {
        document.querySelectorAll('.tab-btn').forEach(btn => btn.classList.remove('active'));
        document.querySelectorAll('.tab-content').forEach(content => content.classList.remove('active'));

        document.querySelector(`[data-tab="${tabName}"]`).classList.add('active');
        document.getElementById(`${tabName}-tab`).classList.add('active');

        if (tabName === 'analysis') {
            this.analysis.refresh();
        }
    }
}

let app;
document.addEventListener('DOMContentLoaded', () => {
    app = new BIM4DApp();
});
