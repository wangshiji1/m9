class BIMViewer {
    constructor(containerId) {
        this.container = document.getElementById(containerId);
        this.scene = null;
        this.camera = null;
        this.renderer = null;
        this.controls = null;
        this.elements = new Map();
        this.element4DData = new Map();
        this.selectedElement = null;
        this.raycaster = new THREE.Raycaster();
        this.mouse = new THREE.Vector2();
        this.gridHelper = null;
        this.axesHelper = null;
        this.showGrid = true;
        this.showAxes = false;
        this.colorByStatus = true;
        this.filterLevel = '';
        this.filterCategory = '';

        this.statusColors = {
            completed: 0x4CAF50,
            in_progress: 0xFFC107,
            not_started: 0x9E9E9E,
            selected: 0x2196F3,
        };

        this.categoryColors = {
            '墙': 0x8D6E63,
            '楼板': 0x78909C,
            '柱': 0x455A64,
            '梁': 0x607D8B,
            '门': 0x8D6E63,
            '窗': 0x4FC3F7,
            '楼梯': 0x90A4AE,
        };

        this.init();
    }

    init() {
        const width = this.container.clientWidth;
        const height = this.container.clientHeight;

        this.scene = new THREE.Scene();
        this.scene.background = new THREE.Color(0xe3f2fd);
        this.scene.fog = new THREE.Fog(0xe3f2fd, 50, 200);

        this.camera = new THREE.PerspectiveCamera(60, width / height, 0.1, 1000);
        this.camera.position.set(40, 40, 40);

        this.renderer = new THREE.WebGLRenderer({ antialias: true });
        this.renderer.setSize(width, height);
        this.renderer.setPixelRatio(window.devicePixelRatio);
        this.renderer.shadowMap.enabled = true;
        this.renderer.shadowMap.type = THREE.PCFSoftShadowMap;
        this.container.appendChild(this.renderer.domElement);

        if (THREE.OrbitControls) {
            this.controls = new THREE.OrbitControls(this.camera, this.renderer.domElement);
            this.controls.enableDamping = true;
            this.controls.dampingFactor = 0.05;
            this.controls.screenSpacePanning = true;
            this.controls.minDistance = 5;
            this.controls.maxDistance = 200;
        } else {
            console.warn('OrbitControls not available, using fallback controls');
            this.controls = this.createSimpleControls();
        }

        this.setupLights();
        this.setupHelpers();
        this.setupEventListeners();

        this.animate();
    }

    setupLights() {
        const ambientLight = new THREE.AmbientLight(0xffffff, 0.6);
        this.scene.add(ambientLight);

        const directionalLight = new THREE.DirectionalLight(0xffffff, 0.8);
        directionalLight.position.set(50, 100, 50);
        directionalLight.castShadow = true;
        directionalLight.shadow.mapSize.width = 2048;
        directionalLight.shadow.mapSize.height = 2048;
        directionalLight.shadow.camera.near = 0.5;
        directionalLight.shadow.camera.far = 500;
        directionalLight.shadow.camera.left = -100;
        directionalLight.shadow.camera.right = 100;
        directionalLight.shadow.camera.top = 100;
        directionalLight.shadow.camera.bottom = -100;
        this.scene.add(directionalLight);

        const hemisphereLight = new THREE.HemisphereLight(0x87CEEB, 0x548B54, 0.4);
        this.scene.add(hemisphereLight);
    }

    setupHelpers() {
        this.gridHelper = new THREE.GridHelper(200, 50, 0xaaaaaa, 0xcccccc);
        this.gridHelper.position.y = -0.1;
        this.scene.add(this.gridHelper);

        this.axesHelper = new THREE.AxesHelper(20);
        this.axesHelper.visible = false;
        this.scene.add(this.axesHelper);
    }

    setupEventListeners() {
        window.addEventListener('resize', () => this.onWindowResize());
        this.renderer.domElement.addEventListener('click', (e) => this.onMouseClick(e));
        this.renderer.domElement.addEventListener('mousemove', (e) => this.onMouseMove(e));
    }

    onWindowResize() {
        const width = this.container.clientWidth;
        const height = this.container.clientHeight;

        this.camera.aspect = width / height;
        this.camera.updateProjectionMatrix();
        this.renderer.setSize(width, height);
    }

    onMouseClick(event) {
        const rect = this.renderer.domElement.getBoundingClientRect();
        this.mouse.x = ((event.clientX - rect.left) / rect.width) * 2 - 1;
        this.mouse.y = -((event.clientY - rect.top) / rect.height) * 2 + 1;

        this.raycaster.setFromCamera(this.mouse, this.camera);
        const meshes = Array.from(this.elements.values()).map(e => e.mesh);
        const intersects = this.raycaster.intersectObjects(meshes, true);

        if (intersects.length > 0) {
            let mesh = intersects[0].object;
            while (mesh.parent && !mesh.userData.elementId) {
                mesh = mesh.parent;
            }
            if (mesh.userData.elementId) {
                this.selectElement(mesh.userData.elementId);
            }
        } else {
            this.deselectElement();
        }
    }

    onMouseMove(event) {
        const rect = this.renderer.domElement.getBoundingClientRect();
        this.mouse.x = ((event.clientX - rect.left) / rect.width) * 2 - 1;
        this.mouse.y = -((event.clientY - rect.top) / rect.height) * 2 + 1;
    }

    selectElement(elementId) {
        if (this.selectedElement) {
            this.updateElementColor(this.selectedElement);
        }

        this.selectedElement = elementId;
        const elementData = this.elements.get(elementId);
        if (elementData) {
            elementData.mesh.traverse((child) => {
                if (child.isMesh) {
                    child.material = child.material.clone();
                    child.material.emissive = new THREE.Color(0x2196F3);
                    child.material.emissiveIntensity = 0.3;
                }
            });
            this.showElementInfo(elementId);
        }
    }

    deselectElement() {
        if (this.selectedElement) {
            this.updateElementColor(this.selectedElement);
        }
        this.selectedElement = null;
        document.getElementById('elementInfo').classList.add('hidden');
    }

    showElementInfo(elementId) {
        const elementData = this.elements.get(elementId);
        const data4d = this.element4DData.get(elementId);
        const infoPanel = document.getElementById('elementInfo');
        const infoContent = document.getElementById('elementInfoContent');

        if (!elementData) return;

        const element = elementData.data;
        let html = `
            <div class="info-row">
                <span class="info-label">名称:</span>
                <span class="info-value">${element.name || '-'}</span>
            </div>
            <div class="info-row">
                <span class="info-label">类型:</span>
                <span class="info-value">${element.category || '-'}</span>
            </div>
            <div class="info-row">
                <span class="info-label">楼层:</span>
                <span class="info-value">${element.level || '-'}</span>
            </div>
            <div class="info-row">
                <span class="info-label">体积:</span>
                <span class="info-value">${element.volume ? element.volume.toFixed(2) + ' m³' : '-'}</span>
            </div>
            <div class="info-row">
                <span class="info-label">面积:</span>
                <span class="info-value">${element.area ? element.area.toFixed(2) + ' m²' : '-'}</span>
            </div>
            <div class="info-row">
                <span class="info-label">材质:</span>
                <span class="info-value">${element.material || '-'}</span>
            </div>
        `;

        if (data4d) {
            const statusMap = {
                'not_started': '未施工',
                'in_progress': '施工中',
                'completed': '已完成'
            };
            html += `
                <div class="info-row">
                    <span class="info-label">关联活动:</span>
                    <span class="info-value">${data4d.activity_name || '-'}</span>
                </div>
                <div class="info-row">
                    <span class="info-label">施工阶段:</span>
                    <span class="info-value">${data4d.phase || '-'}</span>
                </div>
                <div class="info-row">
                    <span class="info-label">状态:</span>
                    <span class="info-value">${statusMap[data4d.status] || data4d.status}</span>
                </div>
                <div class="info-row">
                    <span class="info-label">进度:</span>
                    <span class="info-value">${data4d.progress ? data4d.progress.toFixed(1) + '%' : '-'}</span>
                </div>
                <div class="info-row">
                    <span class="info-label">开始日期:</span>
                    <span class="info-value">${data4d.start_date ? data4d.start_date.split('T')[0] : '-'}</span>
                </div>
                <div class="info-row">
                    <span class="info-label">完成日期:</span>
                    <span class="info-value">${data4d.end_date ? data4d.end_date.split('T')[0] : '-'}</span>
                </div>
            `;
        }

        if (element.properties) {
            html += '<div style="margin-top: 8px; padding-top: 8px; border-top: 1px solid #eee;"><strong>属性:</strong></div>';
            for (const [key, value] of Object.entries(element.properties)) {
                html += `
                    <div class="info-row">
                        <span class="info-label">${key}:</span>
                        <span class="info-value">${value}</span>
                    </div>
                `;
            }
        }

        infoContent.innerHTML = html;
        infoPanel.classList.remove('hidden');
    }

    loadElements(elementsData) {
        this.clearElements();

        for (const element of elementsData) {
            this.createElementMesh(element);
        }

        this.fitView();
    }

    createElementMesh(element) {
        const geometry = this.createElementGeometry(element);
        const material = this.createElementMaterial(element);
        const mesh = new THREE.Mesh(geometry, material);

        if (element.geometry_data && element.geometry_data.position) {
            mesh.position.set(
                element.geometry_data.position.x || 0,
                element.geometry_data.position.z || 0,
                element.geometry_data.position.y || 0
            );
        }

        mesh.castShadow = true;
        mesh.receiveShadow = true;
        mesh.userData.elementId = element.id;

        this.scene.add(mesh);
        this.elements.set(element.id, { mesh, data: element });

        return mesh;
    }

    createElementGeometry(element) {
        let geometry;
        const geomData = element.geometry_data || {};
        const dims = geomData.dimensions || {};

        const width = dims.width || 3;
        const height = dims.height || 3;
        const depth = dims.depth || 0.3;

        switch (element.category) {
            case '墙':
                geometry = new THREE.BoxGeometry(width, height, depth);
                break;
            case '楼板':
                geometry = new THREE.BoxGeometry(30, 0.2, 20);
                break;
            case '柱':
                geometry = new THREE.BoxGeometry(0.8, height, 0.8);
                break;
            case '梁':
                geometry = new THREE.BoxGeometry(width, 0.6, 0.4);
                break;
            case '门':
                geometry = new THREE.BoxGeometry(1.2, 2.4, 0.1);
                break;
            case '窗':
                geometry = new THREE.BoxGeometry(1.5, 1.8, 0.1);
                break;
            case '楼梯':
                geometry = new THREE.BoxGeometry(3, 3, 1.5);
                break;
            default:
                geometry = new THREE.BoxGeometry(2, 2, 2);
        }

        return geometry;
    }

    createElementMaterial(element) {
        let color = this.categoryColors[element.category] || 0x78909C;

        const material = new THREE.MeshPhongMaterial({
            color: color,
            side: THREE.DoubleSide,
            transparent: false,
            opacity: 1.0,
            shininess: 30,
        });

        return material;
    }

    update4DData(data4d) {
        this.element4DData.clear();
        for (const elem4d of data4d.elements) {
            this.element4DData.set(elem4d.element_id, elem4d);
        }

        this.updateAllElementColors();
        this.updateStats(data4d.statistics);
    }

    updateAllElementColors() {
        for (const [elementId] of this.elements) {
            if (elementId !== this.selectedElement) {
                this.updateElementColor(elementId);
            }
        }
    }

    updateElementColor(elementId) {
        const elementData = this.elements.get(elementId);
        if (!elementData) return;

        const data4d = this.element4DData.get(elementId);
        let color;

        if (this.colorByStatus && data4d) {
            color = this.statusColors[data4d.status] || this.statusColors.not_started;
        } else {
            const element = elementData.data;
            color = this.categoryColors[element.category] || 0x78909C;
        }

        let opacity = 1.0;
        let visible = true;

        if (this.filterLevel && elementData.data.level !== this.filterLevel) {
            opacity = 0.1;
        }
        if (this.filterCategory && elementData.data.category !== this.filterCategory) {
            opacity = 0.1;
        }

        elementData.mesh.traverse((child) => {
            if (child.isMesh) {
                child.material = child.material.clone();
                child.material.color.setHex(color);
                child.material.opacity = opacity;
                child.material.transparent = opacity < 1.0;
                child.material.emissive = new THREE.Color(0x000000);
                child.material.emissiveIntensity = 0;
            }
        });
    }

    updateStats(stats) {
        document.getElementById('statTotal').textContent = stats.total || 0;
        document.getElementById('statCompleted').textContent = stats.completed || 0;
        document.getElementById('statInProgress').textContent = stats.in_progress || 0;
        document.getElementById('statNotStarted').textContent = stats.not_started || 0;
    }

    setView(viewType) {
        const bbox = this.getBoundingBox();
        const center = new THREE.Vector3();
        bbox.getCenter(center);
        const size = new THREE.Vector3();
        bbox.getSize(size);
        const maxDim = Math.max(size.x, size.y, size.z) * 1.5;

        if (this.controls && this.controls.target) {
            this.controls.target.copy(center);
        }

        switch (viewType) {
            case 'perspective':
                this.camera.position.set(
                    center.x + maxDim * 0.8,
                    center.y + maxDim * 0.6,
                    center.z + maxDim * 0.8
                );
                break;
            case 'top':
                this.camera.position.set(center.x, center.y + maxDim, center.z);
                break;
            case 'front':
                this.camera.position.set(center.x, center.y, center.z + maxDim);
                break;
            case 'left':
                this.camera.position.set(center.x + maxDim, center.y, center.z);
                break;
        }

        if (this.controls && this.controls.update) {
            this.controls.update();
        }
        this.camera.lookAt(center);
    }

    fitView() {
        this.setView('perspective');
    }

    createSimpleControls() {
        const self = this;
        const domElement = this.renderer.domElement;

        const controls = {
            target: new THREE.Vector3(0, 0, 0),
            update: function() {
                self.camera.lookAt(this.target);
            },
            dispose: function() {}
        };

        let isDragging = false;
        let previousMousePosition = { x: 0, y: 0 };
        let spherical = { theta: Math.PI / 4, phi: Math.PI / 4, radius: 60 };

        function updateCameraPosition() {
            self.camera.position.x = controls.target.x + spherical.radius * Math.sin(spherical.phi) * Math.cos(spherical.theta);
            self.camera.position.y = controls.target.y + spherical.radius * Math.cos(spherical.phi);
            self.camera.position.z = controls.target.z + spherical.radius * Math.sin(spherical.phi) * Math.sin(spherical.theta);
            self.camera.lookAt(controls.target);
        }

        domElement.addEventListener('mousedown', (e) => {
            if (e.button === 0) {
                isDragging = true;
                previousMousePosition = { x: e.clientX, y: e.clientY };
            }
        });

        domElement.addEventListener('mousemove', (e) => {
            if (!isDragging) return;

            const deltaX = e.clientX - previousMousePosition.x;
            const deltaY = e.clientY - previousMousePosition.y;

            spherical.theta -= deltaX * 0.01;
            spherical.phi = Math.max(0.1, Math.min(Math.PI - 0.1, spherical.phi + deltaY * 0.01));

            updateCameraPosition();
            previousMousePosition = { x: e.clientX, y: e.clientY };
        });

        domElement.addEventListener('mouseup', () => {
            isDragging = false;
        });

        domElement.addEventListener('mouseleave', () => {
            isDragging = false;
        });

        domElement.addEventListener('wheel', (e) => {
            e.preventDefault();
            spherical.radius = Math.max(5, Math.min(200, spherical.radius + e.deltaY * 0.1));
            updateCameraPosition();
        });

        let isPanning = false;
        domElement.addEventListener('mousedown', (e) => {
            if (e.button === 2 || e.button === 1) {
                isPanning = true;
                previousMousePosition = { x: e.clientX, y: e.clientY };
            }
        });

        domElement.addEventListener('mousemove', (e) => {
            if (!isPanning) return;

            const deltaX = e.clientX - previousMousePosition.x;
            const deltaY = e.clientY - previousMousePosition.y;

            const panSpeed = 0.1;
            const right = new THREE.Vector3();
            const up = new THREE.Vector3(0, 1, 0);
            self.camera.getWorldDirection(right);
            right.cross(up).normalize();

            controls.target.add(right.multiplyScalar(-deltaX * panSpeed));
            controls.target.y += deltaY * panSpeed;

            updateCameraPosition();
            previousMousePosition = { x: e.clientX, y: e.clientY };
        });

        domElement.addEventListener('mouseup', () => {
            isPanning = false;
        });

        domElement.addEventListener('contextmenu', (e) => e.preventDefault());

        updateCameraPosition();

        return controls;
    }

    getBoundingBox() {
        const bbox = new THREE.Box3();
        for (const { mesh } of this.elements.values()) {
            bbox.expandByObject(mesh);
        }
        if (bbox.isEmpty()) {
            bbox.setFromCenterAndSize(new THREE.Vector3(0, 0, 0), new THREE.Vector3(50, 50, 50));
        }
        return bbox;
    }

    clearElements() {
        for (const { mesh } of this.elements.values()) {
            this.scene.remove(mesh);
            if (mesh.geometry) mesh.geometry.dispose();
            if (mesh.material) {
                if (Array.isArray(mesh.material)) {
                    mesh.material.forEach(m => m.dispose());
                } else {
                    mesh.material.dispose();
                }
            }
        }
        this.elements.clear();
        this.element4DData.clear();
        this.selectedElement = null;
    }

    setShowGrid(show) {
        this.showGrid = show;
        this.gridHelper.visible = show;
    }

    setShowAxes(show) {
        this.showAxes = show;
        this.axesHelper.visible = show;
    }

    setColorByStatus(enabled) {
        this.colorByStatus = enabled;
        this.updateAllElementColors();
    }

    setFilterLevel(level) {
        this.filterLevel = level;
        this.updateAllElementColors();
    }

    setFilterCategory(category) {
        this.filterCategory = category;
        this.updateAllElementColors();
    }

    animate() {
        requestAnimationFrame(() => this.animate());
        this.controls.update();
        this.renderer.render(this.scene, this.camera);
    }

    dispose() {
        this.clearElements();
        if (this.renderer) {
            this.renderer.dispose();
            this.container.removeChild(this.renderer.domElement);
        }
    }
}
