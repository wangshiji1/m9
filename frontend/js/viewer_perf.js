class PerformanceMonitor {
    constructor() {
        this.frameCount = 0;
        this.lastTime = performance.now();
        this.fps = 60;
        this.lowFpsFrames = 0;
        this.qualityLevel = 3;
    }

    update() {
        this.frameCount++;
        const now = performance.now();
        const delta = now - this.lastTime;

        if (delta >= 1000) {
            this.fps = (this.frameCount * 1000) / delta;
            this.frameCount = 0;
            this.lastTime = now;

            if (this.fps < 25) {
                this.lowFpsFrames++;
                if (this.lowFpsFrames >= 3) {
                    this.adjustQuality(false);
                    this.lowFpsFrames = 0;
                }
            } else if (this.fps > 55) {
                this.adjustQuality(true);
                this.lowFpsFrames = 0;
            }
        }
    }

    adjustQuality(improve) {
        if (improve && this.qualityLevel < 3) {
            this.qualityLevel++;
            console.log(`Improving quality to level ${this.qualityLevel}`);
            return true;
        } else if (!improve && this.qualityLevel > 0) {
            this.qualityLevel--;
            console.log(`Reducing quality to level ${this.qualityLevel}`);
            return true;
        }
        return false;
    }

    getQualitySettings() {
        return {
            useShadows: this.qualityLevel >= 2,
            useAntiAlias: this.qualityLevel >= 3,
            useLOD: this.qualityLevel <= 2,
            maxVisibleElements: [500, 1000, 2000, Infinity][this.qualityLevel],
            pixelRatio: [0.75, 1.0, 1.25, 1.5][this.qualityLevel]
        };
    }
}

class MaterialPool {
    constructor() {
        this.materials = new Map();
    }

    getMaterial(color, opacity = 1.0, transparent = false) {
        const key = `${color}_${opacity.toFixed(2)}_${transparent}`;
        if (!this.materials.has(key)) {
            const material = new THREE.MeshPhongMaterial({
                color: color,
                side: THREE.DoubleSide,
                transparent: transparent,
                opacity: opacity,
                shininess: 30,
            });
            this.materials.set(key, material);
        }
        return this.materials.get(key);
    }

    cloneMaterial(baseMaterial, color, opacity) {
        const mat = baseMaterial.clone();
        mat.color.setHex(color);
        mat.opacity = opacity;
        mat.transparent = opacity < 1.0;
        return mat;
    }

    dispose() {
        this.materials.forEach(mat => mat.dispose());
        this.materials.clear();
    }
}

class GeometryCache {
    constructor() {
        this.geometries = new Map();
    }

    getBoxGeometry(width, height, depth) {
        const key = `box_${width.toFixed(2)}_${height.toFixed(2)}_${depth.toFixed(2)}`;
        if (!this.geometries.has(key)) {
            this.geometries.set(key, new THREE.BoxGeometry(width, height, depth));
        }
        return this.geometries.get(key);
    }

    getGeometryForCategory(category, width, height, depth) {
        switch (category) {
            case '墙':
                return this.getBoxGeometry(width, height, 0.3);
            case '楼板':
                return this.getBoxGeometry(30, 0.2, 20);
            case '柱':
                return this.getBoxGeometry(0.8, height, 0.8);
            case '梁':
                return this.getBoxGeometry(width, 0.6, 0.4);
            case '门':
                return this.getBoxGeometry(1.2, 2.4, 0.1);
            case '窗':
                return this.getBoxGeometry(1.5, 1.8, 0.1);
            case '楼梯':
                return this.getBoxGeometry(3, 3, 1.5);
            default:
                return this.getBoxGeometry(2, 2, 2);
        }
    }

    dispose() {
        this.geometries.forEach(geo => geo.dispose());
        this.geometries.clear();
    }
}

class InstancedGroup {
    constructor(scene, geometry, material) {
        this.scene = scene;
        this.geometry = geometry;
        this.material = material;
        this.maxCount = 1000;
        this.count = 0;
        this.elements = [];
        this.dummy = new THREE.Object3D();

        this.mesh = new THREE.InstancedMesh(
            this.geometry,
            this.material,
            this.maxCount
        );
        this.mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
        this.mesh.castShadow = true;
        this.mesh.receiveShadow = true;
        this.scene.add(this.mesh);
    }

    addElement(element, position, elementId) {
        if (this.count >= this.maxCount) {
            return false;
        }

        this.dummy.position.copy(position);
        this.dummy.rotation.set(0, 0, 0);
        this.dummy.scale.set(1, 1, 1);
        this.dummy.updateMatrix();

        this.mesh.setMatrixAt(this.count, this.dummy.matrix);
        this.mesh.instanceMatrix.needsUpdate = true;

        this.elements.push({ element, elementId, index: this.count });
        this.count++;
        this.mesh.count = this.count;

        return true;
    }

    clear() {
        this.elements = [];
        this.count = 0;
        this.mesh.count = 0;
        this.scene.remove(this.mesh);
        this.mesh.dispose();
    }

    getElementAtInstance(instanceId) {
        if (instanceId >= 0 && instanceId < this.elements.length) {
            return this.elements[instanceId];
        }
        return null;
    }

    updateOpacity(opacity) {
        this.mesh.material.opacity = opacity;
        this.mesh.material.transparent = opacity < 1.0;
        this.mesh.material.needsUpdate = true;
    }
}

class BIMViewerV2 {
    constructor(containerId) {
        this.container = document.getElementById(containerId);
        this.scene = null;
        this.camera = null;
        this.renderer = null;
        this.controls = null;

        this.elements = new Map();
        this.element4DData = new Map();
        this.instancedGroups = new Map();
        this.individualMeshes = [];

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

        this.perfMonitor = new PerformanceMonitor();
        this.materialPool = new MaterialPool();
        this.geometryCache = new GeometryCache();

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

        this.useInstancing = true;
        this.instanceThreshold = 50;

        this.init();
    }

    init() {
        const width = this.container.clientWidth;
        const height = this.container.clientHeight;
        const quality = this.perfMonitor.getQualitySettings();

        this.scene = new THREE.Scene();
        this.scene.background = new THREE.Color(0xe3f2fd);
        this.scene.fog = new THREE.Fog(0xe3f2fd, 50, 200);

        this.camera = new THREE.PerspectiveCamera(60, width / height, 0.1, 1000);
        this.camera.position.set(40, 40, 40);

        this.renderer = new THREE.WebGLRenderer({
            antialias: quality.useAntiAlias,
            powerPreference: 'high-performance'
        });
        this.renderer.setSize(width, height);
        this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, quality.pixelRatio));
        this.renderer.shadowMap.enabled = quality.useShadows;
        this.renderer.shadowMap.type = THREE.PCFSoftShadowMap;
        this.container.appendChild(this.renderer.domElement);

        this.setupControls();
        this.setupLights();
        this.setupHelpers();
        this.setupEventListeners();

        this.animate();
    }

    setupControls() {
        if (THREE.OrbitControls) {
            this.controls = new THREE.OrbitControls(this.camera, this.renderer.domElement);
            this.controls.enableDamping = true;
            this.controls.dampingFactor = 0.05;
            this.controls.screenSpacePanning = true;
            this.controls.minDistance = 5;
            this.controls.maxDistance = 200;
        } else {
            console.warn('OrbitControls not available, using fallback');
            this.controls = this.createSimpleControls();
        }
    }

    setupLights() {
        const quality = this.perfMonitor.getQualitySettings();

        const ambientLight = new THREE.AmbientLight(0xffffff, 0.6);
        this.scene.add(ambientLight);

        const directionalLight = new THREE.DirectionalLight(0xffffff, 0.8);
        directionalLight.position.set(50, 100, 50);
        directionalLight.castShadow = quality.useShadows;

        if (quality.useShadows) {
            directionalLight.shadow.mapSize.width = 1024;
            directionalLight.shadow.mapSize.height = 1024;
            directionalLight.shadow.camera.near = 0.5;
            directionalLight.shadow.camera.far = 500;
            directionalLight.shadow.camera.left = -100;
            directionalLight.shadow.camera.right = 100;
            directionalLight.shadow.camera.top = 100;
            directionalLight.shadow.camera.bottom = -100;
        }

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

        const targets = [];
        for (const group of this.instancedGroups.values()) {
            targets.push(group.mesh);
        }
        for (const mesh of this.individualMeshes) {
            targets.push(mesh);
        }

        const intersects = this.raycaster.intersectObjects(targets, false);

        if (intersects.length > 0) {
            const hit = intersects[0];

            if (hit.object.isInstancedMesh && hit.instanceId !== undefined) {
                for (const group of this.instancedGroups.values()) {
                    if (group.mesh === hit.object) {
                        const elementInfo = group.getElementAtInstance(hit.instanceId);
                        if (elementInfo) {
                            this.selectElement(elementInfo.elementId);
                            return;
                        }
                    }
                }
            }

            let mesh = hit.object;
            while (mesh.parent && !mesh.userData.elementId) {
                mesh = mesh.parent;
            }
            if (mesh.userData.elementId) {
                this.selectElement(mesh.userData.elementId);
                return;
            }
        }

        this.deselectElement();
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
            if (elementData.mesh) {
                elementData.mesh.traverse((child) => {
                    if (child.isMesh) {
                        child.material = child.material.clone();
                        child.material.emissive = new THREE.Color(0x2196F3);
                        child.material.emissiveIntensity = 0.3;
                    }
                });
            }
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

        const quality = this.perfMonitor.getQualitySettings();
        const totalElements = elementsData.length;

        const groupedByCategory = new Map();
        for (const element of elementsData) {
            const cat = element.category || '其他';
            if (!groupedByCategory.has(cat)) {
                groupedByCategory.set(cat, []);
            }
            groupedByCategory.get(cat).push(element);
        }

        for (const [category, elements] of groupedByCategory) {
            if (this.useInstancing && elements.length >= this.instanceThreshold) {
                this.createInstancedGroup(category, elements);
            } else {
                for (const element of elements) {
                    this.createElementMesh(element);
                }
            }
        }

        console.log(`Loaded ${totalElements} elements: ${this.instancedGroups.size} instanced groups, ${this.individualMeshes.length} individual meshes`);
        this.fitView();
    }

    createInstancedGroup(category, elements) {
        const baseColor = this.categoryColors[category] || 0x78909C;
        const material = this.materialPool.getMaterial(baseColor, 1.0, false);

        const firstElem = elements[0];
        const dims = firstElem.geometry_data?.dimensions || { width: 3, height: 3, depth: 0.3 };
        const geometry = this.geometryCache.getGeometryForCategory(
            category,
            dims.width || 3,
            dims.height || 3,
            dims.depth || 0.3
        );

        const group = new InstancedGroup(this.scene, geometry, material);

        for (const element of elements) {
            const position = new THREE.Vector3();
            if (element.geometry_data?.position) {
                position.set(
                    element.geometry_data.position.x || 0,
                    element.geometry_data.position.z || 0,
                    element.geometry_data.position.y || 0
                );
            }

            if (group.addElement(element, position, element.id)) {
                this.elements.set(element.id, { element, data: element, group: group });
            } else {
                this.createElementMesh(element);
            }
        }

        this.instancedGroups.set(category, group);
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

        const quality = this.perfMonitor.getQualitySettings();
        mesh.castShadow = quality.useShadows;
        mesh.receiveShadow = quality.useShadows;
        mesh.userData.elementId = element.id;

        this.scene.add(mesh);
        this.individualMeshes.push(mesh);
        this.elements.set(element.id, { mesh, data: element });

        return mesh;
    }

    createElementGeometry(element) {
        const geomData = element.geometry_data || {};
        const dims = geomData.dimensions || {};
        const width = dims.width || 3;
        const height = dims.height || 3;
        const depth = dims.depth || 0.3;

        return this.geometryCache.getGeometryForCategory(element.category, width, height, depth);
    }

    createElementMaterial(element) {
        let color = this.categoryColors[element.category] || 0x78909C;
        return this.materialPool.getMaterial(color, 1.0, false);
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

        if (elementData.group) {
            const colorHex = '#' + color.toString(16).padStart(6, '0');
            elementData.group.mesh.material.color.set(color);
            elementData.group.mesh.material.opacity = opacity;
            elementData.group.mesh.material.transparent = opacity < 1.0;
            elementData.group.mesh.material.needsUpdate = true;
        } else if (elementData.mesh) {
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

    getBoundingBox() {
        const bbox = new THREE.Box3();
        for (const { data } of this.elements.values()) {
            if (data.geometry_data?.position) {
                bbox.expandByPoint(new THREE.Vector3(
                    data.geometry_data.position.x || 0,
                    data.geometry_data.position.z || 0,
                    data.geometry_data.position.y || 0
                ));
            }
        }
        if (bbox.isEmpty()) {
            bbox.setFromCenterAndSize(new THREE.Vector3(0, 0, 0), new THREE.Vector3(50, 50, 50));
        }
        return bbox;
    }

    clearElements() {
        for (const group of this.instancedGroups.values()) {
            group.clear();
        }
        this.instancedGroups.clear();

        for (const mesh of this.individualMeshes) {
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
        this.individualMeshes = [];

        this.elements.clear();
        this.element4DData.clear();
        this.selectedElement = null;

        this.materialPool.dispose();
        this.geometryCache.dispose();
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

        domElement.addEventListener('mouseup', () => { isDragging = false; });
        domElement.addEventListener('mouseleave', () => { isDragging = false; });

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

        domElement.addEventListener('mouseup', () => { isPanning = false; });
        domElement.addEventListener('contextmenu', (e) => e.preventDefault());

        updateCameraPosition();
        return controls;
    }

    animate() {
        requestAnimationFrame(() => this.animate());

        this.perfMonitor.update();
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
