class TimelineControllerEnhanced extends TimelineController {
    constructor(containerId) {
        super(containerId);
        this.playbackSpeed = 1.0;
        this.isPlaying = false;
        this.playInterval = null;
        this.keyframes = [];
        this.speedOptions = [0.25, 0.5, 1, 2, 4, 8, 16];
        this.currentSpeedIndex = 2;
    }

    init() {
        super.init();
        this.createEnhancedControls();
        this.loadKeyframes();
    }

    createEnhancedControls() {
        const controls = document.querySelector('.timeline-controls');
        if (!controls) return;

        const speedControl = document.createElement('div');
        speedControl.className = 'speed-control';
        speedControl.innerHTML = `
            <span class="speed-label">速度:</span>
            <button class="speed-btn" id="speedMinus" title="减速">-</button>
            <span class="speed-value" id="speedValue">1x</span>
            <button class="speed-btn" id="speedPlus" title="加速">+</button>
            <button class="speed-btn" id="playPauseBtn" title="播放/暂停">
                <span id="playIcon">▶</span>
            </button>
            <button class="speed-btn" id="addKeyframeBtn" title="添加关键帧">
                ⭐
            </button>
        `;
        controls.insertBefore(speedControl, controls.firstChild);

        document.getElementById('speedMinus').addEventListener('click', () => this.decreaseSpeed());
        document.getElementById('speedPlus').addEventListener('click', () => this.increaseSpeed());
        document.getElementById('playPauseBtn').addEventListener('click', () => this.togglePlay());
        document.getElementById('addKeyframeBtn').addEventListener('click', () => this.showAddKeyframeDialog());

        this.createKeyframeMarkers();
    }

    createKeyframeMarkers() {
        const timelineContainer = document.querySelector('.timeline-container');
        if (!timelineContainer) return;

        const markersContainer = document.createElement('div');
        markersContainer.id = 'keyframeMarkers';
        markersContainer.className = 'keyframe-markers';
        timelineContainer.appendChild(markersContainer);
    }

    increaseSpeed() {
        if (this.currentSpeedIndex < this.speedOptions.length - 1) {
            this.currentSpeedIndex++;
            this.updateSpeed();
        }
    }

    decreaseSpeed() {
        if (this.currentSpeedIndex > 0) {
            this.currentSpeedIndex--;
            this.updateSpeed();
        }
    }

    updateSpeed() {
        this.playbackSpeed = this.speedOptions[this.currentSpeedIndex];
        const speedValue = document.getElementById('speedValue');
        if (speedValue) {
            speedValue.textContent = `${this.playbackSpeed}x`;
        }

        if (this.isPlaying) {
            this.stopPlayback();
            this.startPlayback();
        }
    }

    setSpeed(speed) {
        const index = this.speedOptions.indexOf(speed);
        if (index !== -1) {
            this.currentSpeedIndex = index;
            this.updateSpeed();
        }
    }

    togglePlay() {
        if (this.isPlaying) {
            this.stopPlayback();
        } else {
            this.startPlayback();
        }
    }

    startPlayback() {
        if (this.isPlaying) return;

        this.isPlaying = true;
        this.updatePlayIcon();

        const intervalMs = 100 / this.playbackSpeed;
        this.playInterval = setInterval(() => {
            const currentDate = this.getCurrentDate();
            const nextDate = new Date(currentDate.getTime() + 24 * 60 * 60 * 1000);

            if (nextDate > this.endDate) {
                this.stopPlayback();
                return;
            }

            this.setDate(nextDate);
        }, intervalMs);
    }

    stopPlayback() {
        this.isPlaying = false;
        this.updatePlayIcon();

        if (this.playInterval) {
            clearInterval(this.playInterval);
            this.playInterval = null;
        }
    }

    updatePlayIcon() {
        const icon = document.getElementById('playIcon');
        if (icon) {
            icon.textContent = this.isPlaying ? '⏸' : '▶';
        }
    }

    async loadKeyframes() {
        if (!window.app || !window.app.currentProjectId) return;

        try {
            const response = await fetch(
                `${window.API_BASE_URL}/api/v2/projects/${window.app.currentProjectId}/keyframes`
            );
            this.keyframes = await response.json();
            this.renderKeyframeMarkers();
        } catch (e) {
            console.error('Failed to load keyframes:', e);
        }
    }

    renderKeyframeMarkers() {
        const container = document.getElementById('keyframeMarkers');
        if (!container) return;

        container.innerHTML = '';

        const timeRange = this.endDate.getTime() - this.startDate.getTime();

        this.keyframes.forEach(kf => {
            const marker = document.createElement('div');
            const kfDate = new Date(kf.timestamp);
            const position = ((kfDate.getTime() - this.startDate.getTime()) / timeRange) * 100;

            marker.className = 'keyframe-marker';
            marker.style.left = `${position}%`;
            marker.style.backgroundColor = kf.color || '#FF9800';
            marker.title = kf.name;
            marker.dataset.keyframeId = kf.id;

            marker.addEventListener('click', () => {
                this.jumpToKeyframe(kf);
            });

            marker.addEventListener('contextmenu', (e) => {
                e.preventDefault();
                this.showKeyframeMenu(kf, marker);
            });

            container.appendChild(marker);
        });
    }

    jumpToKeyframe(keyframe) {
        const date = new Date(keyframe.timestamp);
        this.setDate(date);

        if (keyframe.camera_data && window.app && window.app.viewer) {
            window.app.viewer.setCameraState(keyframe.camera_data);
        }
    }

    showAddKeyframeDialog() {
        const name = prompt('关键帧名称:');
        if (!name) return;

        const currentDate = this.getCurrentDate();
        let cameraData = null;

        if (window.app && window.app.viewer) {
            cameraData = window.app.viewer.getCameraState();
        }

        this.addKeyframe(name, currentDate, cameraData);
    }

    async addKeyframe(name, timestamp, cameraData = null) {
        if (!window.app || !window.app.currentProjectId) return;

        try {
            const response = await fetch(
                `${window.API_BASE_URL}/api/v2/projects/${window.app.currentProjectId}/keyframes`,
                {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        name: name,
                        timestamp: timestamp.toISOString(),
                        camera_data: cameraData,
                        created_by: window.app.currentUser?.username
                    })
                }
            );

            if (response.ok) {
                await this.loadKeyframes();
            }
        } catch (e) {
            console.error('Failed to add keyframe:', e);
        }
    }

    showKeyframeMenu(keyframe, marker) {
        const action = confirm(`删除关键帧 "${keyframe.name}"?`);
        if (action) {
            this.deleteKeyframe(keyframe.id);
        }
    }

    async deleteKeyframe(keyframeId) {
        try {
            await fetch(`${window.API_BASE_URL}/api/v2/keyframes/${keyframeId}`, {
                method: 'DELETE'
            });
            await this.loadKeyframes();
        } catch (e) {
            console.error('Failed to delete keyframe:', e);
        }
    }

    destroy() {
        this.stopPlayback();
        super.destroy();
    }
}
