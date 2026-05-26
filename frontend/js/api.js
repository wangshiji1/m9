const API_BASE = 'http://localhost:5000/api';

const api = {
    async request(endpoint, options = {}) {
        const url = `${API_BASE}${endpoint}`;
        const defaultOptions = {
            headers: {
                'Content-Type': 'application/json',
            },
        };

        try {
            const response = await fetch(url, { ...defaultOptions, ...options });
            const data = await response.json();
            if (!response.ok) {
                throw new Error(data.error || 'Request failed');
            }
            return data;
        } catch (error) {
            console.error(`API Error [${endpoint}]:`, error);
            throw error;
        }
    },

    health() {
        return this.request('/health');
    },

    getProjects() {
        return this.request('/projects');
    },

    createProject(name, description) {
        return this.request('/projects', {
            method: 'POST',
            body: JSON.stringify({ name, description }),
        });
    },

    getProject(projectId) {
        return this.request(`/projects/${projectId}`);
    },

    updateProject(projectId, data) {
        return this.request(`/projects/${projectId}`, {
            method: 'PUT',
            body: JSON.stringify(data),
        });
    },

    deleteProject(projectId) {
        return this.request(`/projects/${projectId}`, {
            method: 'DELETE',
        });
    },

    uploadIfc(projectId, file) {
        const formData = new FormData();
        formData.append('file', file);
        return this.request(`/projects/${projectId}/upload/ifc`, {
            method: 'POST',
            body: formData,
            headers: {},
        });
    },

    uploadSchedule(projectId, file) {
        const formData = new FormData();
        formData.append('file', file);
        return this.request(`/projects/${projectId}/upload/schedule`, {
            method: 'POST',
            body: formData,
            headers: {},
        });
    },

    getElements(projectId, category, level) {
        const params = new URLSearchParams();
        if (category) params.append('category', category);
        if (level) params.append('level', level);
        return this.request(`/projects/${projectId}/elements?${params.toString()}`);
    },

    getElement(projectId, elementId) {
        return this.request(`/projects/${projectId}/elements/${elementId}`);
    },

    getElementCategories(projectId) {
        return this.request(`/projects/${projectId}/elements/categories`);
    },

    getProjectLevels(projectId) {
        return this.request(`/projects/${projectId}/levels`);
    },

    getActivities(projectId, phase) {
        const params = new URLSearchParams();
        if (phase) params.append('phase', phase);
        return this.request(`/projects/${projectId}/activities?${params.toString()}`);
    },

    getActivity(projectId, activityId) {
        return this.request(`/projects/${projectId}/activities/${activityId}`);
    },

    autoMap(projectId) {
        return this.request(`/projects/${projectId}/mapping/auto`, {
            method: 'POST',
        });
    },

    manualMap(projectId, elementId, activityId, confidence = 1.0) {
        return this.request(`/projects/${projectId}/mapping`, {
            method: 'POST',
            body: JSON.stringify({ element_id: elementId, activity_id: activityId, confidence }),
        });
    },

    getMappings(projectId) {
        return this.request(`/projects/${projectId}/mapping`);
    },

    deleteMapping(mappingId) {
        return this.request(`/mapping/${mappingId}`, {
            method: 'DELETE',
        });
    },

    get4DData(projectId, date = null) {
        const params = new URLSearchParams();
        if (date) params.append('date', date);
        return this.request(`/projects/${projectId}/4d?${params.toString()}`);
    },

    getTimeline(projectId, startDate, endDate, interval = 1) {
        const params = new URLSearchParams();
        if (startDate) params.append('start_date', startDate);
        if (endDate) params.append('end_date', endDate);
        params.append('interval', interval);
        return this.request(`/projects/${projectId}/timeline?${params.toString()}`);
    },

    addProgress(projectId, data) {
        return this.request(`/projects/${projectId}/progress`, {
            method: 'POST',
            body: JSON.stringify(data),
        });
    },

    getAnalysisSummary(projectId) {
        return this.request(`/projects/${projectId}/analysis/summary`);
    },

    getAnalysisPhase(projectId) {
        return this.request(`/projects/${projectId}/analysis/phase`);
    },

    getAnalysisLevel(projectId) {
        return this.request(`/projects/${projectId}/analysis/level`);
    },

    getAnalysisCategory(projectId) {
        return this.request(`/projects/${projectId}/analysis/category`);
    },

    getEVA(projectId) {
        return this.request(`/projects/${projectId}/analysis/eva`);
    },

    getReport(projectId, type = 'summary') {
        return this.request(`/projects/${projectId}/analysis/report?type=${type}`);
    },

    getChart(projectId, type) {
        return this.request(`/projects/${projectId}/analysis/chart/${type}`);
    },

    initSampleData(projectId) {
        return this.request(`/projects/${projectId}/init-sample`, {
            method: 'POST',
        });
    },
};
