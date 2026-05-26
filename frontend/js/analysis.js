class AnalysisModule {
    constructor() {
        this.currentProjectId = null;
        this.currentChartType = 'progress';
        this.chart = null;
        this.init();
    }

    init() {
        document.querySelectorAll('.chart-btn').forEach(btn => {
            btn.addEventListener('click', (e) => {
                document.querySelectorAll('.chart-btn').forEach(b => b.classList.remove('active'));
                e.target.classList.add('active');
                this.currentChartType = e.target.dataset.chart;
                this.loadChart();
            });
        });

        document.querySelectorAll('.export-buttons button').forEach(btn => {
            btn.addEventListener('click', (e) => {
                const reportType = e.target.dataset.report;
                this.exportReport(reportType);
            });
        });
    }

    setProject(projectId) {
        this.currentProjectId = projectId;
        this.loadSummary();
        this.loadChart();
        this.loadEVA();
    }

    async loadSummary() {
        if (!this.currentProjectId) return;

        try {
            const summary = await api.getAnalysisSummary(this.currentProjectId);
            this.renderSummary(summary);
        } catch (error) {
            console.error('Failed to load summary:', error);
        }
    }

    renderSummary(summary) {
        const container = document.getElementById('projectSummary');

        const cards = [
            { label: '总构件数', value: summary.bim_stats?.total_elements || 0 },
            { label: '总体积 (m³)', value: summary.bim_stats?.total_volume?.toFixed(0) || 0 },
            { label: '总活动数', value: summary.schedule_stats?.total_activities || 0 },
            { label: '已完成', value: summary.schedule_stats?.completed || 0 },
            { label: '进行中', value: summary.schedule_stats?.in_progress || 0 },
            { label: '总进度', value: (summary.schedule_stats?.overall_progress || 0).toFixed(1) + '%' },
            { label: '映射率', value: (summary.bim_stats?.mapping_rate || 0).toFixed(1) + '%' },
            { label: '总工期', value: (summary.time_range?.total_days || 0) + ' 天' },
        ];

        container.innerHTML = cards.map(card => `
            <div class="summary-card">
                <div class="card-label">${card.label}</div>
                <div class="card-value">${card.value}</div>
            </div>
        `).join('');
    }

    async loadChart() {
        if (!this.currentProjectId) return;

        try {
            const chartData = await api.getChart(this.currentProjectId, this.currentChartType);
            this.renderChart(chartData);
            this.updateChartTitle();
        } catch (error) {
            console.error('Failed to load chart:', error);
        }
    }

    updateChartTitle() {
        const titles = {
            progress: '总体进度分布',
            phase: '各阶段进度',
            level: '各楼层进度',
            category: '构件类型分布',
            timeline: '进度时间线',
        };
        document.getElementById('chartTitle').textContent = titles[this.currentChartType] || '图表';
    }

    renderChart(chartData) {
        const ctx = document.getElementById('analysisChart').getContext('2d');

        if (this.chart) {
            this.chart.destroy();
        }

        const config = {
            type: chartData.type || 'bar',
            data: chartData,
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        position: 'bottom',
                        labels: {
                            font: { size: 11 },
                            padding: 10,
                        }
                    }
                },
                animation: {
                    duration: 800,
                }
            }
        };

        if (config.type === 'pie' || config.type === 'doughnut') {
            config.options.plugins.legend.position = 'right';
        }

        if (config.type === 'horizontalBar') {
            config.type = 'bar';
            config.options.indexAxis = 'y';
        }

        this.chart = new Chart(ctx, config);
    }

    async loadEVA() {
        if (!this.currentProjectId) return;

        try {
            const eva = await api.getEVA(this.currentProjectId);
            this.renderEVA(eva);
        } catch (error) {
            console.error('Failed to load EVA:', error);
        }
    }

    renderEVA(eva) {
        const container = document.getElementById('evaData');

        const items = [
            { label: '总预算 (BAC)', value: eva.total_budget?.toFixed(0) || 0, status: 'neutral' },
            { label: '计划值 (PV)', value: eva.planned_value?.toFixed(0) || 0, status: 'neutral' },
            { label: '挣值 (EV)', value: eva.earned_value?.toFixed(0) || 0, status: 'neutral' },
            { label: '实际成本 (AC)', value: eva.actual_cost?.toFixed(0) || 0, status: 'neutral' },
            {
                label: '成本偏差 (CV)',
                value: (eva.cost_variance || 0).toFixed(2),
                status: eva.cost_variance > 0 ? 'good' : (eva.cost_variance < 0 ? 'bad' : 'warning')
            },
            {
                label: '进度偏差 (SV)',
                value: (eva.schedule_variance || 0).toFixed(2),
                status: eva.schedule_variance > 0 ? 'good' : (eva.schedule_variance < 0 ? 'bad' : 'warning')
            },
            {
                label: '成本绩效指数 (CPI)',
                value: (eva.cost_performance_index || 0).toFixed(2),
                status: eva.cost_performance_index >= 1 ? 'good' : (eva.cost_performance_index >= 0.9 ? 'warning' : 'bad')
            },
            {
                label: '进度绩效指数 (SPI)',
                value: (eva.schedule_performance_index || 0).toFixed(2),
                status: eva.schedule_performance_index >= 1 ? 'good' : (eva.schedule_performance_index >= 0.9 ? 'warning' : 'bad')
            },
        ];

        container.innerHTML = items.map(item => `
            <div class="eva-item ${item.status}">
                <div class="eva-label">${item.label}</div>
                <div class="eva-value">${item.value}</div>
            </div>
        `).join('');
    }

    async exportReport(reportType) {
        if (!this.currentProjectId) {
            alert('请先选择一个项目');
            return;
        }

        try {
            const report = await api.getReport(this.currentProjectId, reportType);
            this.downloadReport(report, reportType);
        } catch (error) {
            console.error('Failed to export report:', error);
            alert('导出报告失败: ' + error.message);
        }
    }

    downloadReport(report, reportType) {
        const filename = `progress_report_${reportType}_${Date.now()}.json`;
        const dataStr = JSON.stringify(report, null, 2);
        const blob = new Blob([dataStr], { type: 'application/json' });
        const url = URL.createObjectURL(blob);

        const link = document.createElement('a');
        link.href = url;
        link.download = filename;
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
        URL.revokeObjectURL(url);

        alert('报告已导出: ' + filename);
    }

    async loadProgressByPhase() {
        if (!this.currentProjectId) return [];
        return await api.getAnalysisPhase(this.currentProjectId);
    }

    async loadProgressByLevel() {
        if (!this.currentProjectId) return [];
        return await api.getAnalysisLevel(this.currentProjectId);
    }

    async loadProgressByCategory() {
        if (!this.currentProjectId) return [];
        return await api.getAnalysisCategory(this.currentProjectId);
    }

    refresh() {
        this.loadSummary();
        this.loadChart();
        this.loadEVA();
    }
}
