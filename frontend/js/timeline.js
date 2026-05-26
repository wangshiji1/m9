class TimelineController {
    constructor() {
        this.currentProjectId = null;
        this.startDate = new Date('2026-03-01');
        this.endDate = new Date('2026-12-31');
        this.currentDate = new Date('2026-03-01');
        this.isPlaying = false;
        this.playbackSpeed = 1.0;
        this.animationFrame = null;
        this.lastUpdateTime = null;
        this.timelineData = null;
        this.onDateChange = null;

        this.initUI();
    }

    initUI() {
        this.slider = document.getElementById('timelineSlider');
        this.currentDateLabel = document.getElementById('currentDate');
        this.startDateLabel = document.getElementById('startDateLabel');
        this.endDateLabel = document.getElementById('endDateLabel');
        this.progressLabel = document.getElementById('timelineProgress');
        this.timelineActivities = document.getElementById('timelineActivities');
        this.speedSelect = document.getElementById('speedSelect');

        document.getElementById('playBtn').addEventListener('click', () => this.play());
        document.getElementById('pauseBtn').addEventListener('click', () => this.pause());
        document.getElementById('resetBtn').addEventListener('click', () => this.reset());

        this.slider.addEventListener('input', (e) => {
            const value = parseFloat(e.target.value);
            this.setProgress(value);
        });

        this.speedSelect.addEventListener('change', (e) => {
            this.playbackSpeed = parseFloat(e.target.value);
        });
    }

    setProject(projectId, startDate, endDate) {
        this.currentProjectId = projectId;
        this.startDate = new Date(startDate);
        this.endDate = new Date(endDate);
        this.currentDate = new Date(this.startDate);

        this.startDateLabel.textContent = this.formatDate(this.startDate);
        this.endDateLabel.textContent = this.formatDate(this.endDate);

        this.pause();
        this.setProgress(0);
        this.loadTimelineData();
    }

    async loadTimelineData() {
        if (!this.currentProjectId) return;

        try {
            this.timelineData = await api.getTimeline(this.currentProjectId, null, null, 5);
            this.renderTimelineActivities();
        } catch (error) {
            console.error('Failed to load timeline data:', error);
        }
    }

    renderTimelineActivities() {
        if (!this.timelineData || !this.timelineData.timeline) return;

        this.timelineActivities.innerHTML = '';
        const timeline = this.timelineData.timeline;

        for (const dayData of timeline) {
            const activityEl = document.createElement('div');
            activityEl.className = 'timeline-activity';

            let status = 'not_started';
            if (dayData.completed > 0 && dayData.completed >= dayData.total * 0.9) {
                status = 'completed';
            } else if (dayData.in_progress > 0 || dayData.completed > 0) {
                status = 'in_progress';
            }

            activityEl.classList.add(status);
            this.timelineActivities.appendChild(activityEl);
        }
    }

    play() {
        if (this.isPlaying) return;
        this.isPlaying = true;
        this.lastUpdateTime = performance.now();
        this.animate();
    }

    pause() {
        this.isPlaying = false;
        if (this.animationFrame) {
            cancelAnimationFrame(this.animationFrame);
            this.animationFrame = null;
        }
    }

    reset() {
        this.pause();
        this.currentDate = new Date(this.startDate);
        this.setProgress(0);
    }

    animate() {
        if (!this.isPlaying) return;

        const now = performance.now();
        const delta = now - this.lastUpdateTime;
        this.lastUpdateTime = now;

        const totalDays = (this.endDate - this.startDate) / (1000 * 60 * 60 * 24);
        const daysPerSecond = totalDays / 30;
        const elapsedDays = (delta / 1000) * daysPerSecond * this.playbackSpeed;

        this.currentDate = new Date(this.currentDate.getTime() + elapsedDays * 24 * 60 * 60 * 1000);

        if (this.currentDate >= this.endDate) {
            this.currentDate = new Date(this.endDate);
            this.pause();
        }

        this.updateSliderFromDate();
        this.notifyDateChange();

        this.animationFrame = requestAnimationFrame(() => this.animate());
    }

    setProgress(progress) {
        const totalMs = this.endDate - this.startDate;
        const currentMs = this.startDate.getTime() + (totalMs * progress / 100);
        this.currentDate = new Date(currentMs);

        if (this.currentDate > this.endDate) {
            this.currentDate = new Date(this.endDate);
        }
        if (this.currentDate < this.startDate) {
            this.currentDate = new Date(this.startDate);
        }

        this.updateUI();
        this.notifyDateChange();
    }

    updateSliderFromDate() {
        const totalMs = this.endDate - this.startDate;
        const currentMs = this.currentDate - this.startDate;
        const progress = Math.max(0, Math.min(100, (currentMs / totalMs) * 100));

        this.slider.value = progress;
        this.updateUI();
    }

    updateUI() {
        this.currentDateLabel.textContent = this.formatDate(this.currentDate);

        const totalMs = this.endDate - this.startDate;
        const currentMs = this.currentDate - this.startDate;
        const progress = Math.max(0, Math.min(100, (currentMs / totalMs) * 100));
        this.progressLabel.textContent = `${progress.toFixed(1)}%`;
    }

    notifyDateChange() {
        if (this.onDateChange) {
            this.onDateChange(this.currentDate);
        }
    }

    formatDate(date) {
        return date.toISOString().split('T')[0];
    }

    getCurrentDate() {
        return this.currentDate;
    }

    getCurrentDateISO() {
        return this.currentDate.toISOString();
    }

    setOnDateChange(callback) {
        this.onDateChange = callback;
    }
}
