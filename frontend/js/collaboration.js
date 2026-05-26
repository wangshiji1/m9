class ConflictDetectionModule {
    constructor() {
        this.conflicts = [];
        this.isPanelOpen = false;
    }

    init() {
        this.createPanel();
        this.createConflictToggle();
    }

    createConflictToggle() {
        const toolbar = document.querySelector('.toolbar-right');
        if (!toolbar) return;

        const btn = document.createElement('button');
        btn.className = 'toolbar-btn';
        btn.id = 'conflictToggleBtn';
        btn.innerHTML = '⚠️ 冲突检测';
        btn.title = '施工冲突检测';
        btn.addEventListener('click', () => this.togglePanel());
        toolbar.appendChild(btn);
    }

    createPanel() {
        const panel = document.createElement('div');
        panel.className = 'conflict-panel';
        panel.id = 'conflictPanel';
        panel.style.display = 'none';

        panel.innerHTML = `
            <div class="panel-header">
                <h3>施工冲突检测</h3>
                <button class="close-btn" onclick="window.conflictModule.togglePanel()">&times;</button>
            </div>
            <div class="panel-content">
                <div class="conflict-actions">
                    <button class="btn-primary" id="detectConflictsBtn">检测冲突</button>
                    <button class="btn-secondary" id="generateReportBtn">生成报告</button>
                </div>
                <div class="conflict-stats" id="conflictStats">
                    <div class="stat-item">
                        <span class="stat-label">总计:</span>
                        <span class="stat-value" id="conflictTotal">0</span>
                    </div>
                    <div class="stat-item critical">
                        <span class="stat-label">严重:</span>
                        <span class="stat-value" id="conflictCritical">0</span>
                    </div>
                    <div class="stat-item high">
                        <span class="stat-label">高危:</span>
                        <span class="stat-value" id="conflictHigh">0</span>
                    </div>
                    <div class="stat-item medium">
                        <span class="stat-label">中等:</span>
                        <span class="stat-value" id="conflictMedium">0</span>
                    </div>
                    <div class="stat-item low">
                        <span class="stat-label">轻微:</span>
                        <span class="stat-value" id="conflictLow">0</span>
                    </div>
                </div>
                <div class="conflict-list" id="conflictList">
                    <div class="empty-state">点击"检测冲突"开始检测</div>
                </div>
            </div>
        `;

        document.body.appendChild(panel);

        document.getElementById('detectConflictsBtn').addEventListener('click', () => this.detectConflicts());
        document.getElementById('generateReportBtn').addEventListener('click', () => this.generateReport());

        window.conflictModule = this;
    }

    togglePanel() {
        this.isPanelOpen = !this.isPanelOpen;
        const panel = document.getElementById('conflictPanel');
        if (panel) {
            panel.style.display = this.isPanelOpen ? 'block' : 'none';
        }
    }

    async detectConflicts() {
        if (!window.app || !window.app.currentProjectId) {
            alert('请先选择项目');
            return;
        }

        const btn = document.getElementById('detectConflictsBtn');
        btn.disabled = true;
        btn.textContent = '检测中...';

        try {
            const response = await fetch(
                `${window.API_BASE_URL}/api/v2/projects/${window.app.currentProjectId}/conflicts/detect`,
                { method: 'POST' }
            );
            const result = await response.json();

            if (result.success) {
                await this.loadConflicts();
                this.highlightConflicts();
            }
        } catch (e) {
            console.error('Conflict detection failed:', e);
            alert('冲突检测失败');
        } finally {
            btn.disabled = false;
            btn.textContent = '检测冲突';
        }
    }

    async loadConflicts() {
        if (!window.app || !window.app.currentProjectId) return;

        try {
            const response = await fetch(
                `${window.API_BASE_URL}/api/v2/projects/${window.app.currentProjectId}/conflicts`
            );
            this.conflicts = await response.json();
            this.renderConflictList();
            this.updateStats();
        } catch (e) {
            console.error('Failed to load conflicts:', e);
        }
    }

    updateStats() {
        const counts = { critical: 0, high: 0, medium: 0, low: 0 };

        this.conflicts.forEach(c => {
            if (counts[c.severity] !== undefined) {
                counts[c.severity]++;
            }
        });

        document.getElementById('conflictTotal').textContent = this.conflicts.length;
        document.getElementById('conflictCritical').textContent = counts.critical;
        document.getElementById('conflictHigh').textContent = counts.high;
        document.getElementById('conflictMedium').textContent = counts.medium;
        document.getElementById('conflictLow').textContent = counts.low;
    }

    renderConflictList() {
        const list = document.getElementById('conflictList');
        if (!list) return;

        if (this.conflicts.length === 0) {
            list.innerHTML = '<div class="empty-state">未检测到冲突 ✓</div>';
            return;
        }

        const severityColors = {
            critical: '#F44336',
            high: '#FF5722',
            medium: '#FFC107',
            low: '#4CAF50'
        };

        const typeNames = {
            spatial_temporal: '空间时间冲突',
            cross_construction: '交叉作业冲突',
            logical_sequence: '逻辑顺序冲突'
        };

        list.innerHTML = this.conflicts.map(c => `
            <div class="conflict-item severity-${c.severity}" data-conflict-id="${c.id}">
                <div class="conflict-header">
                    <span class="conflict-severity" style="background: ${severityColors[c.severity] || '#999'}">
                        ${c.severity.toUpperCase()}
                    </span>
                    <span class="conflict-type">${typeNames[c.type] || c.type}</span>
                    <span class="conflict-status status-${c.status}">${c.status}</span>
                </div>
                <div class="conflict-description">${c.description}</div>
                <div class="conflict-time">
                    ${c.time_start ? `时间: ${new Date(c.time_start).toLocaleDateString()} - ${new Date(c.time_end).toLocaleDateString()}` : ''}
                </div>
                <div class="conflict-actions">
                    <button class="btn-small" onclick="window.conflictModule.focusConflict(${c.id})">定位</button>
                    <button class="btn-small" onclick="window.conflictModule.resolveConflict(${c.id})">标记解决</button>
                </div>
            </div>
        `).join('');
    }

    highlightConflicts() {
        if (!window.app || !window.app.viewer) return;

        const elementIds = new Set();
        this.conflicts.forEach(c => {
            if (c.element1_id) elementIds.add(c.element1_id);
            if (c.element2_id) elementIds.add(c.element2_id);
        });

        window.app.viewer.highlightConflicts(Array.from(elementIds));
    }

    focusConflict(conflictId) {
        const conflict = this.conflicts.find(c => c.id === conflictId);
        if (!conflict || !window.app || !window.app.viewer) return;

        const elementId = conflict.element1_id || conflict.element2_id;
        if (elementId) {
            window.app.viewer.focusOnElement(elementId);
        }

        if (conflict.time_start && window.app.timeline) {
            window.app.timeline.setDate(new Date(conflict.time_start));
        }
    }

    async resolveConflict(conflictId) {
        if (!window.app || !window.app.currentProjectId) return;

        try {
            await fetch(`${window.API_BASE_URL}/api/v2/conflicts/${conflictId}`, {
                method: 'PUT',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ status: 'resolved', resolved: true })
            });
            await this.loadConflicts();
        } catch (e) {
            console.error('Failed to resolve conflict:', e);
        }
    }

    async generateReport() {
        if (!window.app || !window.app.currentProjectId) return;

        try {
            const response = await fetch(
                `${window.API_BASE_URL}/api/v2/projects/${window.app.currentProjectId}/conflicts/report`,
                { method: 'POST' }
            );
            const report = await response.json();
            console.log('Conflict report:', report);
            alert(`报告已生成!\n总计: ${report.conflict_statistics?.total || 0} 个冲突`);
        } catch (e) {
            console.error('Failed to generate report:', e);
            alert('生成报告失败');
        }
    }
}


class CollaborationModule {
    constructor() {
        this.currentUser = null;
        this.annotations = [];
        this.messages = [];
        this.onlineUsers = [];
        this.isPanelOpen = false;
        this.isFollowing = false;
        this.followUserId = null;
        this.viewSyncInterval = null;
    }

    init() {
        this.ensureUser();
        this.createPanel();
        this.createToggle();
        this.startViewSync();
    }

    async ensureUser() {
        let userId = localStorage.getItem('bim4d_user_id');
        let username = localStorage.getItem('bim4d_username');

        if (!username) {
            username = `用户_${Math.floor(Math.random() * 10000)}`;
            localStorage.setItem('bim4d_username', username);
        }

        try {
            const response = await fetch(`${window.API_BASE_URL}/api/v2/users`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ username })
            });
            this.currentUser = await response.json();
            localStorage.setItem('bim4d_user_id', this.currentUser.id);

            if (window.app) {
                window.app.currentUser = this.currentUser;
            }
        } catch (e) {
            console.error('Failed to get user:', e);
        }
    }

    createToggle() {
        const toolbar = document.querySelector('.toolbar-right');
        if (!toolbar) return;

        const btn = document.createElement('button');
        btn.className = 'toolbar-btn';
        btn.id = 'collabToggleBtn';
        btn.innerHTML = '👥 协作';
        btn.title = '多人协作';
        btn.addEventListener('click', () => this.togglePanel());
        toolbar.appendChild(btn);
    }

    createPanel() {
        const panel = document.createElement('div');
        panel.className = 'collab-panel';
        panel.id = 'collabPanel';
        panel.style.display = 'none';

        panel.innerHTML = `
            <div class="panel-header">
                <h3>多人协作</h3>
                <button class="close-btn" onclick="window.collabModule.togglePanel()">&times;</button>
            </div>
            <div class="panel-content">
                <div class="user-info">
                    <span class="user-avatar" style="background: ${this.currentUser?.avatar_color || '#2196F3'}">
                        ${this.currentUser?.display_name?.charAt(0) || 'U'}
                    </span>
                    <span class="user-name">${this.currentUser?.display_name || '用户'}</span>
                </div>

                <div class="panel-tabs">
                    <button class="tab-btn active" data-tab="users">在线用户</button>
                    <button class="tab-btn" data-tab="annotations">标注</button>
                    <button class="tab-btn" data-tab="chat">讨论</button>
                </div>

                <div class="tab-content active" id="tab-users">
                    <div class="user-list" id="userList">加载中...</div>
                </div>

                <div class="tab-content" id="tab-annotations">
                    <div class="annotation-input">
                        <textarea id="annotationInput" placeholder="添加标注..."></textarea>
                        <button class="btn-primary" id="addAnnotationBtn">添加</button>
                    </div>
                    <div class="annotation-list" id="annotationList">
                        <div class="empty-state">暂无标注</div>
                    </div>
                </div>

                <div class="tab-content" id="tab-chat">
                    <div class="chat-messages" id="chatMessages">
                        <div class="empty-state">开始讨论...</div>
                    </div>
                    <div class="chat-input">
                        <input type="text" id="chatInput" placeholder="输入消息...">
                        <button class="btn-primary" id="sendChatBtn">发送</button>
                    </div>
                </div>
            </div>
        `;

        document.body.appendChild(panel);

        panel.querySelectorAll('.tab-btn').forEach(btn => {
            btn.addEventListener('click', (e) => {
                this.switchTab(e.target.dataset.tab);
            });
        });

        document.getElementById('addAnnotationBtn').addEventListener('click', () => this.addAnnotation());
        document.getElementById('sendChatBtn').addEventListener('click', () => this.sendMessage());
        document.getElementById('chatInput').addEventListener('keypress', (e) => {
            if (e.key === 'Enter') this.sendMessage();
        });

        window.collabModule = this;

        this.loadData();
    }

    togglePanel() {
        this.isPanelOpen = !this.isPanelOpen;
        const panel = document.getElementById('collabPanel');
        if (panel) {
            panel.style.display = this.isPanelOpen ? 'block' : 'none';
        }
        if (this.isPanelOpen) {
            this.loadData();
        }
    }

    switchTab(tabName) {
        document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
        document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));

        document.querySelector(`[data-tab="${tabName}"]`).classList.add('active');
        document.getElementById(`tab-${tabName}`).classList.add('active');
    }

    async loadData() {
        if (!window.app || !window.app.currentProjectId) return;

        await Promise.all([
            this.loadUsers(),
            this.loadAnnotations(),
            this.loadMessages()
        ]);
    }

    async loadUsers() {
        if (!window.app || !window.app.currentProjectId) return;

        try {
            const response = await fetch(
                `${window.API_BASE_URL}/api/v2/projects/${window.app.currentProjectId}/views`
            );
            this.onlineUsers = await response.json();
            this.renderUsers();
        } catch (e) {
            console.error('Failed to load users:', e);
        }
    }

    renderUsers() {
        const list = document.getElementById('userList');
        if (!list) return;

        if (this.onlineUsers.length === 0) {
            list.innerHTML = '<div class="empty-state">暂无其他用户在线</div>';
            return;
        }

        list.innerHTML = this.onlineUsers.map(u => `
            <div class="user-item">
                <span class="user-avatar" style="background: ${u.avatar_color}">
                    ${u.display_name?.charAt(0) || 'U'}
                </span>
                <span class="user-name">${u.display_name || u.username}</span>
                ${u.user_id !== this.currentUser?.id ? `
                    <button class="btn-small" onclick="window.collabModule.toggleFollow(${u.user_id})">
                        ${this.followUserId === u.user_id ? '取消跟随' : '跟随视角'}
                    </button>
                ` : '<span class="you-badge">你</span>'}
            </div>
        `).join('');
    }

    async toggleFollow(userId) {
        if (!window.app || !window.app.currentProjectId) return;

        this.isFollowing = this.followUserId !== userId;
        this.followUserId = this.isFollowing ? userId : null;

        try {
            await fetch(
                `${window.API_BASE_URL}/api/v2/projects/${window.app.currentProjectId}/follow`,
                {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        user_id: this.currentUser.id,
                        follow_user_id: this.followUserId
                    })
                }
            );
            this.loadUsers();
        } catch (e) {
            console.error('Failed to toggle follow:', e);
        }
    }

    async loadAnnotations() {
        if (!window.app || !window.app.currentProjectId) return;

        try {
            const response = await fetch(
                `${window.API_BASE_URL}/api/v2/projects/${window.app.currentProjectId}/annotations`
            );
            this.annotations = await response.json();
            this.renderAnnotations();
        } catch (e) {
            console.error('Failed to load annotations:', e);
        }
    }

    renderAnnotations() {
        const list = document.getElementById('annotationList');
        if (!list) return;

        if (this.annotations.length === 0) {
            list.innerHTML = '<div class="empty-state">暂无标注</div>';
            return;
        }

        list.innerHTML = this.annotations.map(a => `
            <div class="annotation-item ${a.resolved ? 'resolved' : ''}">
                <div class="annotation-header">
                    <span class="user-avatar" style="background: ${a.user?.avatar_color || '#999'}">
                        ${a.user?.display_name?.charAt(0) || 'U'}
                    </span>
                    <span class="user-name">${a.user?.display_name || a.user?.username}</span>
                    <span class="annotation-time">${new Date(a.created_at).toLocaleString()}</span>
                </div>
                <div class="annotation-content">${a.content}</div>
                <div class="annotation-actions">
                    ${!a.resolved ? `
                        <button class="btn-small" onclick="window.collabModule.resolveAnnotation(${a.id})">标记解决</button>
                    ` : '<span class="resolved-badge">已解决</span>'}
                    ${a.user?.id === this.currentUser?.id ? `
                        <button class="btn-small danger" onclick="window.collabModule.deleteAnnotation(${a.id})">删除</button>
                    ` : ''}
                </div>
            </div>
        `).join('');
    }

    async addAnnotation() {
        if (!window.app || !window.app.currentProjectId || !this.currentUser) return;

        const input = document.getElementById('annotationInput');
        const content = input.value.trim();

        if (!content) return;

        try {
            await fetch(
                `${window.API_BASE_URL}/api/v2/projects/${window.app.currentProjectId}/annotations`,
                {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        user_id: this.currentUser.id,
                        content: content,
                        element_id: window.app.viewer?.selectedElementId
                    })
                }
            );

            input.value = '';
            await this.loadAnnotations();
        } catch (e) {
            console.error('Failed to add annotation:', e);
        }
    }

    async resolveAnnotation(annotationId) {
        if (!this.currentUser) return;

        try {
            await fetch(`${window.API_BASE_URL}/api/v2/annotations/${annotationId}/resolve`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ user_id: this.currentUser.id })
            });
            await this.loadAnnotations();
        } catch (e) {
            console.error('Failed to resolve annotation:', e);
        }
    }

    async deleteAnnotation(annotationId) {
        if (!this.currentUser) return;

        if (!confirm('确定删除此标注?')) return;

        try {
            await fetch(`${window.API_BASE_URL}/api/v2/annotations/${annotationId}`, {
                method: 'DELETE',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ user_id: this.currentUser.id })
            });
            await this.loadAnnotations();
        } catch (e) {
            console.error('Failed to delete annotation:', e);
        }
    }

    async loadMessages() {
        if (!window.app || !window.app.currentProjectId) return;

        try {
            const response = await fetch(
                `${window.API_BASE_URL}/api/v2/projects/${window.app.currentProjectId}/messages`
            );
            this.messages = await response.json();
            this.renderMessages();
        } catch (e) {
            console.error('Failed to load messages:', e);
        }
    }

    renderMessages() {
        const container = document.getElementById('chatMessages');
        if (!container) return;

        if (this.messages.length === 0) {
            container.innerHTML = '<div class="empty-state">开始讨论...</div>';
            return;
        }

        container.innerHTML = this.messages.map(m => `
            <div class="chat-message ${m.user?.id === this.currentUser?.id ? 'own' : ''}">
                <span class="user-avatar" style="background: ${m.user?.avatar_color || '#999'}">
                    ${m.user?.display_name?.charAt(0) || 'U'}
                </span>
                <div class="message-content">
                    <div class="message-header">
                        <span class="user-name">${m.user?.display_name || m.user?.username}</span>
                        <span class="message-time">${new Date(m.created_at).toLocaleString()}</span>
                    </div>
                    <div class="message-text">${m.content}</div>
                </div>
            </div>
        `).join('');

        container.scrollTop = container.scrollHeight;
    }

    async sendMessage() {
        if (!window.app || !window.app.currentProjectId || !this.currentUser) return;

        const input = document.getElementById('chatInput');
        const content = input.value.trim();

        if (!content) return;

        try {
            await fetch(
                `${window.API_BASE_URL}/api/v2/projects/${window.app.currentProjectId}/messages`,
                {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        user_id: this.currentUser.id,
                        content: content
                    })
                }
            );

            input.value = '';
            await this.loadMessages();
        } catch (e) {
            console.error('Failed to send message:', e);
        }
    }

    startViewSync() {
        this.viewSyncInterval = setInterval(() => {
            this.syncView();
            this.checkFollowView();
        }, 2000);
    }

    async syncView() {
        if (!window.app || !window.app.currentProjectId || !this.currentUser) return;
        if (!window.app.viewer || this.isFollowing) return;

        const cameraData = window.app.viewer.getCameraState();
        if (!cameraData) return;

        try {
            await fetch(
                `${window.API_BASE_URL}/api/v2/projects/${window.app.currentProjectId}/views`,
                {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        user_id: this.currentUser.id,
                        camera_data: cameraData
                    })
                }
            );
        } catch (e) {
            // Silently ignore
        }
    }

    async checkFollowView() {
        if (!this.isFollowing || !this.followUserId) return;
        if (!window.app || !window.app.currentProjectId || !window.app.viewer) return;

        try {
            const response = await fetch(
                `${window.API_BASE_URL}/api/v2/projects/${window.app.currentProjectId}/views`
            );
            const views = await response.json();

            const targetView = views.find(v => v.user_id === this.followUserId);
            if (targetView && targetView.camera_data) {
                window.app.viewer.setCameraState(targetView.camera_data);
            }
        } catch (e) {
            // Silently ignore
        }
    }

    destroy() {
        if (this.viewSyncInterval) {
            clearInterval(this.viewSyncInterval);
        }
    }
}
