// ============================================================
// IMPACTOR-2025 - NASA CHALLENGE FRONTEND
// Backend API Integration + Full Visualization
// Version: 4.0 - FINAL ENGLISH VERSION
// ============================================================

const API_BASE_URL = 'http://localhost:8000';

const state = {
    diameter: 200,
    density: 3000,
    velocity: 25,
    angle: 45,
    timeToImpact: 730,
    impactProbability: 0.15,
    latitude: 41.0082,
    longitude: 28.9784,
    includeOrbit: false,
    includeDeflection: false,
    reductionStrategy: false,
    lastSimulationId: null,
    lastResults: null
};

const elements = {
    diameterSlider: document.getElementById('diameter'),
    densitySlider: document.getElementById('density'),
    velocitySlider: document.getElementById('velocity'),
    angleSlider: document.getElementById('angle'),
    diameterValue: document.getElementById('diameter-value'),
    densityValue: document.getElementById('density-value'),
    velocityValue: document.getElementById('velocity-value'),
    angleValue: document.getElementById('angle-value'),
    timeToImpact: document.getElementById('time-to-impact'),
    impactProbability: document.getElementById('impact-probability'),
    latitude: document.getElementById('latitude'),
    longitude: document.getElementById('longitude'),
    includeOrbit: document.getElementById('include-orbit'),
    includeDeflection: document.getElementById('include-deflection'),
    reductionStrategy: document.getElementById('reduction-strategy'),
    simulateBtn: document.getElementById('simulate-btn'),
    compareBtn: document.getElementById('compare-btn'),
    exportBtn: document.getElementById('export-btn'),
    results: document.getElementById('results'),
    riskPanel: document.getElementById('risk-panel'),
    historicalPanel: document.getElementById('historical-panel'),
    deflectionPanel: document.getElementById('deflection-panel')
};

let map = null;
let impactMarker = null;
let impactCircles = [];

function initMap() {
    map = L.map('map').setView([state.latitude, state.longitude], 3);
    
    L.tileLayer('https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png', {
        attribution: '&copy; OpenStreetMap contributors &copy; CARTO',
        subdomains: 'abcd',
        maxZoom: 19
    }).addTo(map);
    
    map.on('click', (e) => {
        state.latitude = e.latlng.lat;
        state.longitude = e.latlng.lng;
        elements.latitude.value = e.latlng.lat.toFixed(4);
        elements.longitude.value = e.latlng.lng.toFixed(4);
        updateImpactMarker(e.latlng);
        showMessage('Impact location updated', 'info');
    });
    
    updateImpactMarker({ lat: state.latitude, lng: state.longitude });
}

function updateImpactMarker(latlng) {
    if (impactMarker) {
        map.removeLayer(impactMarker);
    }
    
    impactMarker = L.marker([latlng.lat, latlng.lng], {
        icon: L.divIcon({
            className: 'impact-marker',
            html: '🎯',
            iconSize: [30, 30]
        })
    }).addTo(map);
    
    map.setView([latlng.lat, latlng.lng], map.getZoom());
}

function drawImpactZones(results) {
    impactCircles.forEach(circle => map.removeLayer(circle));
    impactCircles = [];
    
    const damageRadii = results.simulation_results?.Damage_Radii;
    if (!damageRadii) return;
    
    const parseRadius = (str) => {
        if (!str) return 0;
        const match = str.match(/[\d,]+\.?\d*/);
        return match ? parseFloat(match[0].replace(/,/g, '')) : 0;
    };
    
    const blast5psi = parseRadius(damageRadii.Air_Blast_5psi);
    const blast1psi = parseRadius(damageRadii.Air_Blast_1psi);
    const thermal = parseRadius(damageRadii.Thermal_Radius);
    
    if (thermal > 0) {
        impactCircles.push(
            L.circle([state.latitude, state.longitude], {
                radius: thermal * 1000,
                color: '#fbbf24',
                fillColor: '#fbbf24',
                fillOpacity: 0.15,
                weight: 2
            }).addTo(map).bindPopup('Thermal Radiation Zone')
        );
    }
    
    if (blast1psi > 0) {
        impactCircles.push(
            L.circle([state.latitude, state.longitude], {
                radius: blast1psi * 1000,
                color: '#f97316',
                fillColor: '#f97316',
                fillOpacity: 0.2,
                weight: 2
            }).addTo(map).bindPopup('1 psi Blast Zone')
        );
    }
    
    if (blast5psi > 0) {
        impactCircles.push(
            L.circle([state.latitude, state.longitude], {
                radius: blast5psi * 1000,
                color: '#dc2626',
                fillColor: '#dc2626',
                fillOpacity: 0.3,
                weight: 3
            }).addTo(map).bindPopup('5 psi Blast Zone')
        );
    }
    
    if (impactCircles.length > 0) {
        const bounds = L.latLngBounds(impactCircles.map(c => c.getBounds()));
        map.fitBounds(bounds, { padding: [50, 50] });
    }
}

let scene, camera, renderer, earth, asteroid;
let cameraControls = { radius: 300, theta: Math.PI / 6, phi: 0 };

function init3D() {
    const container = document.querySelector('.three-container');
    const canvas = document.getElementById('three-canvas');
    
    scene = new THREE.Scene();
    scene.background = new THREE.Color(0x000011);
    
    camera = new THREE.PerspectiveCamera(60, container.clientWidth / container.clientHeight, 0.1, 100000);
    camera.position.set(0, 100, 300);
    camera.lookAt(0, 0, 0);
    
    renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
    renderer.setSize(container.clientWidth, container.clientHeight);
    
    const earthGeometry = new THREE.SphereGeometry(80, 32, 32);
    const earthMaterial = new THREE.MeshPhongMaterial({ 
        color: 0x2233ff, 
        shininess: 30,
        emissive: 0x001133
    });
    earth = new THREE.Mesh(earthGeometry, earthMaterial);
    scene.add(earth);
    
    const asteroidGeometry = new THREE.SphereGeometry(8, 16, 16);
    const asteroidMaterial = new THREE.MeshPhongMaterial({ 
        color: 0xff4444,
        emissive: 0x661111,
        shininess: 10
    });
    asteroid = new THREE.Mesh(asteroidGeometry, asteroidMaterial);
    asteroid.visible = false;
    scene.add(asteroid);
    
    const starsGeometry = new THREE.BufferGeometry();
    const starsMaterial = new THREE.PointsMaterial({ color: 0xFFFFFF, size: 0.7 });
    const starsVertices = [];
    for (let i = 0; i < 3000; i++) {
        starsVertices.push(
            (Math.random() - 0.5) * 10000,
            (Math.random() - 0.5) * 10000,
            (Math.random() - 0.5) * 10000
        );
    }
    starsGeometry.setAttribute('position', new THREE.Float32BufferAttribute(starsVertices, 3));
    scene.add(new THREE.Points(starsGeometry, starsMaterial));
    
    const ambient = new THREE.AmbientLight(0x333333, 0.5);
    scene.add(ambient);
    
    const sun = new THREE.DirectionalLight(0xffffff, 1);
    sun.position.set(200, 100, 150);
    scene.add(sun);
    
    const backLight = new THREE.DirectionalLight(0x6666ff, 0.3);
    backLight.position.set(-100, -50, -100);
    scene.add(backLight);
    
    setupCameraControls(canvas);
    animate3D();
    
    window.addEventListener('resize', () => {
        camera.aspect = container.clientWidth / container.clientHeight;
        camera.updateProjectionMatrix();
        renderer.setSize(container.clientWidth, container.clientHeight);
    });
}

function animate3D() {
    requestAnimationFrame(animate3D);
    earth.rotation.y += 0.002;
    if (asteroid.visible) {
        asteroid.rotation.x += 0.02;
        asteroid.rotation.y += 0.03;
    }
    renderer.render(scene, camera);
}

function setupCameraControls(canvas) {
    let isDragging = false;
    let lastX = 0, lastY = 0;
    
    const updateCamera = () => {
        camera.position.x = cameraControls.radius * Math.sin(cameraControls.phi) * Math.cos(cameraControls.theta);
        camera.position.y = cameraControls.radius * Math.sin(cameraControls.theta);
        camera.position.z = cameraControls.radius * Math.cos(cameraControls.phi) * Math.cos(cameraControls.theta);
        camera.lookAt(0, 0, 0);
    };
    
    canvas.addEventListener('mousedown', (e) => {
        isDragging = true;
        lastX = e.clientX;
        lastY = e.clientY;
    });
    
    canvas.addEventListener('mouseup', () => isDragging = false);
    canvas.addEventListener('mouseleave', () => isDragging = false);
    
    canvas.addEventListener('mousemove', (e) => {
        if (!isDragging) return;
        const deltaX = e.clientX - lastX;
        const deltaY = e.clientY - lastY;
        cameraControls.phi += deltaX * 0.01;
        cameraControls.theta += deltaY * 0.01;
        cameraControls.theta = Math.max(-Math.PI / 2 + 0.1, Math.min(Math.PI / 2 - 0.1, cameraControls.theta));
        updateCamera();
        lastX = e.clientX;
        lastY = e.clientY;
    });
    
    canvas.addEventListener('wheel', (e) => {
        e.preventDefault();
        cameraControls.radius += e.deltaY * 0.5;
        cameraControls.radius = Math.max(150, Math.min(100000, cameraControls.radius));
        updateCamera();
    });
    
    updateCamera();
}

let orbitPath = null;
let trajectoryPoints = [];
let allOrbitalObjects = [];

function renderOrbitalTrajectory(dataPoints) {
    console.log('Rendering trajectory with', dataPoints.length, 'points');
    
    allOrbitalObjects.forEach(obj => {
        scene.remove(obj);
        if (obj.geometry) obj.geometry.dispose();
        if (obj.material) obj.material.dispose();
    });
    allOrbitalObjects = [];

    if (orbitPath) orbitPath = null;
    trajectoryPoints = [];
    
    if (!dataPoints || dataPoints.length === 0) return;
    
    const scaleFactor = 0.02;
    
    const points = [];
    for (let i = 0; i < dataPoints.length; i++) {
        const p = dataPoints[i];
        points.push(new THREE.Vector3(
            p.x_km * scaleFactor,
            p.y_km * scaleFactor,
            p.z_km * scaleFactor
        ));
    }
    
    const geometry = new THREE.BufferGeometry().setFromPoints(points);
    const material = new THREE.LineBasicMaterial({
        color: 0xff0000,
        linewidth: 2
    });
    
    orbitPath = new THREE.Line(geometry, material);
    scene.add(orbitPath);
    allOrbitalObjects.push(orbitPath);
    
    if (points.length > 0) {
        const startMarker = new THREE.Mesh(
            new THREE.SphereGeometry(4, 8, 8),
            new THREE.MeshBasicMaterial({ color: 0x00ff00 })
        );
        startMarker.position.copy(points[0]);
        scene.add(startMarker);
        allOrbitalObjects.push(startMarker);
        
        const endMarker = new THREE.Mesh(
            new THREE.SphereGeometry(4, 8, 8),
            new THREE.MeshBasicMaterial({ color: 0xff0000 })
        );
        endMarker.position.copy(points[points.length - 1]);
        scene.add(endMarker);
        allOrbitalObjects.push(endMarker);
        
        asteroid.position.copy(points[0]);
        asteroid.visible = true;
    }
    
    cameraControls.radius = 400;
    camera.position.set(300, 200, 300);
    camera.lookAt(0, 0, 0);
    
    animateAsteroidAlongPath(points);
}

function animateAsteroidAlongPath(points) {
    if (!points || points.length < 2) return;
    
    let currentIndex = 0;
    const speed = 0.3;
    
    function animate() {
        if (!asteroid.visible) return;
        
        currentIndex += speed;
        if (currentIndex >= points.length - 1) {
            currentIndex = 0;
        }
        
        const idx = Math.floor(currentIndex);
        const nextIdx = Math.min(idx + 1, points.length - 1);
        const t = currentIndex - idx;
        
        asteroid.position.lerpVectors(points[idx], points[nextIdx], t);
        
        requestAnimationFrame(animate);
    }
    
    animate();
}

async function runSimulation() {
    showMessage('Running simulation...', 'info');
    elements.simulateBtn.disabled = true;
    elements.simulateBtn.textContent = '⏳ Simulating...';
    
    if (asteroid) asteroid.visible = false;
    
    allOrbitalObjects.forEach(obj => scene.remove(obj));
    allOrbitalObjects = [];
    
    const payload = {
        projectile_diameter: state.diameter,
        projectile_density: state.density,
        impact_velocity: state.velocity,
        impact_angle: state.angle,
        latitude: state.latitude,
        longitude: state.longitude,
        distance_from_impact: 0,
        reduction_strategy: state.reductionStrategy,
        time_to_impact_days: state.timeToImpact,
        impact_probability: state.impactProbability,
        include_orbit_trajectory: state.includeOrbit,
        include_deflection_analysis: state.includeDeflection,
        orbital_elements: state.includeOrbit ? {
            semi_major_axis_km: 15000,
            eccentricity: 0.2,
            inclination_deg: 15,
            longitude_ascending_node_deg: 90,
            argument_periapsis_deg: 45,
            true_anomaly_deg: 0
        } : null
    };
    
    try {
        const response = await fetch(`${API_BASE_URL}/api/simulate`, {
            method: 'POST',
            headers: { 
                'Content-Type': 'application/json',
                'Accept': 'application/json'
            },
            body: JSON.stringify(payload)
        });
        
        if (!response.ok) {
            const errorData = await response.json().catch(() => ({}));
            throw new Error(errorData.message || errorData.detail || `HTTP ${response.status}`);
        }
        
        const data = await response.json();
        
        if (!data.simulation_results) {
            throw new Error('Invalid response format');
        }
        
        state.lastSimulationId = data.simulation_id;
        state.lastResults = data;
        
        displayResults(data);
        drawImpactZones(data);
        
        if (state.includeDeflection && data.simulation_results.Deflection_Analysis) {
            displayDeflectionStrategies(data.simulation_results.Deflection_Analysis);
        }
        
        if (state.includeOrbit && data.simulation_results.Orbit_Trajectory) {
            renderOrbitalTrajectory(data.simulation_results.Orbit_Trajectory.data_points);
        }
        
        showMessage('Simulation completed successfully', 'success');
        
    } catch (error) {
        console.error('Simulation error:', error);
        showMessage(`Error: ${error.message}`, 'error');
    } finally {
        elements.simulateBtn.disabled = false;
        elements.simulateBtn.textContent = '🎯 Run Simulation';
    }
}

function displayResults(data) {
    if (!data.simulation_results) {
        showMessage('Invalid response format', 'error');
        return;
    }
    
    const results = data.simulation_results;
    const input = results.Input_Parameters || {};
    const physical = results.Physical_Results || {};
    const surface = results.Surface_Effects || {};
    const damage = results.Damage_Radii || {};
    const impact = results.Global_Impact_Assessment || {};
    const risk = results.Risk_Assessment || {};
    const historical = results.Historical_Context || {};
    
    let html = `
        <h3 style="color: #f97316; margin-bottom: 10px;">📊 SIMULATION RESULTS</h3>
        <p><strong>Impact Energy:</strong> ${physical.Total_Kinetic_Energy_MT || 'N/A'}</p>
        <p><strong>Asteroid Mass:</strong> ${physical.Estimated_Mass || 'N/A'}</p>
        <p><strong>Final Velocity:</strong> ${input.Final_Surface_Velocity || 'N/A'}</p>
        <p style="font-size: 12px; color: #9ca3af; margin-top: 5px;">${physical.Atmospheric_Processing || ''}</p>
        
        <h3 style="color: #60a5fa; margin-top: 15px;">💥 Surface Effects</h3>
        <p><strong>Crater:</strong> ${surface.Crater_Diameter || 'N/A'} (depth: ${surface.Crater_Depth || 'N/A'})</p>
        <p><strong>Seismic:</strong> ${surface.Seismic_Magnitude || 'N/A'}</p>
        <p><strong>Tsunami:</strong> ${surface.Tsunami_Assessment || 'N/A'}</p>
        
        <h3 style="color: #fbbf24; margin-top: 15px;">📏 Damage Zones</h3>
        <p>🔴 ${damage.Air_Blast_5psi || 'N/A'}</p>
        <p>🟠 ${damage.Air_Blast_1psi || 'N/A'}</p>
        <p>🟡 ${damage.Thermal_Radius || 'N/A'}</p>
        
        <h3 style="color: #dc2626; margin-top: 15px;">👥 Population Impact</h3>
        <p><strong>${impact.Total_Global_Loss_Text || 'No data'}</strong></p>
    `;
    
    if (impact.Detailed_Impacts_List && impact.Detailed_Impacts_List.length > 0) {
        html += `<p style="margin-top: 10px; font-size: 12px; color: #9ca3af;">Top affected cities:</p>`;
        impact.Detailed_Impacts_List.slice(0, 3).forEach(city => {
            html += `<p style="font-size: 11px; color: #d1d5db;">• ${city.City}: ${city.Impact_Category}</p>`;
            html += `<p style="font-size: 10px; color: #9ca3af; margin-left: 12px;">${city.Estimated_Loss}</p>`;
        });
    }
    
    elements.results.innerHTML = html;
    
    if (risk && risk.torino_scale !== undefined) {
        displayTorinoScale(risk);
    }
    
    if (historical && historical.all_comparisons) {
        displayHistoricalComparison(historical);
    }
}

function displayTorinoScale(risk) {
    elements.riskPanel.style.display = 'block';
    
    const torino = risk.torino_scale;
    const boxes = document.querySelectorAll('.torino-box');
    boxes.forEach(box => box.style.opacity = '0.3');
    
    if (torino === 0) boxes[0].style.opacity = '1';
    else if (torino === 1) boxes[1].style.opacity = '1';
    else if (torino >= 2 && torino <= 4) boxes[2].style.opacity = '1';
    else if (torino >= 5 && torino <= 7) boxes[3].style.opacity = '1';
    else if (torino >= 8) boxes[4].style.opacity = '1';
    
    document.getElementById('risk-details').innerHTML = `
        <p><strong>Risk Level:</strong> ${torino}/10</p>
        <p><strong>Category:</strong> ${risk.color_category || 'N/A'}</p>
        <p style="margin-top: 8px; font-size: 12px; color: #d1d5db;">${risk.interpretation || ''}</p>
    `;
}

function displayHistoricalComparison(historical) {
    elements.historicalPanel.style.display = 'block';
    
    let html = '';
    
    if (historical.all_comparisons && Array.isArray(historical.all_comparisons)) {
        historical.all_comparisons.forEach(event => {
            html += `
                <div class="historical-card">
                    <h4>${event.event} (${event.date})</h4>
                    <p><strong>Energy:</strong> ${event.historical_energy_mt}</p>
                    <p><strong>Comparison:</strong> ${event.comparison}</p>
                    <p style="font-size: 11px; color: #9ca3af;">${event.description}</p>
                </div>
            `;
        });
    }
    
    if (historical.closest_historical_analog) {
        html += `<p style="margin-top: 10px; font-size: 13px; color: #9ca3af;"><strong>Closest analog:</strong> ${historical.closest_historical_analog.event}</p>`;
    }
    
    if (historical.severity_assessment) {
        html += `<p style="font-size: 12px; color: #fbbf24; margin-top: 5px;">${historical.severity_assessment}</p>`;
    }
    
    document.getElementById('historical-content').innerHTML = html;
}

function displayDeflectionStrategies(deflectionData) {
    if (!deflectionData || !deflectionData.all_strategies) return;
    
    elements.deflectionPanel.style.display = 'block';
    
    const strategies = deflectionData.all_strategies;
    let html = '';
    
    if (deflectionData.time_constraint_warning) {
        html += `<p style="margin-bottom: 10px; color: #fbbf24; font-size: 13px;">${deflectionData.time_constraint_warning}</p>`;
    }
    
    Object.keys(strategies).forEach(key => {
        const strat = strategies[key];
        const name = strat.strategy || key;
        const success = strat.success_probability || 'N/A';
        const deltaV = strat.delta_v_cms || strat.delta_v_ms || 'N/A';
        const duration = strat.mission_duration_years || strat.mission_duration_days || 'N/A';
        const feasible = strat.feasible !== undefined ? strat.feasible : true;
        const mark = feasible ? '✓' : '✗';
        const color = feasible ? '#4ade80' : '#f87171';
        
        html += `
            <div style="background: rgba(0,0,0,0.3); padding: 10px; border-radius: 6px; margin-bottom: 10px; border-left: 3px solid ${color};">
                <h4 style="color: ${color}; margin-bottom: 5px; font-size: 13px;">${mark} ${name}</h4>
                <p style="font-size: 11px;">Success: ${success}</p>
                <p style="font-size: 11px;">Delta-V: ${deltaV}</p>
                <p style="font-size: 11px;">Duration: ${duration}</p>
                <p style="font-size: 10px; color: #9ca3af; margin-top: 5px;">${strat.description || ''}</p>
            </div>
        `;
    });
    
    if (deflectionData.recommended && deflectionData.recommended.name) {
        html += `
            <div style="margin-top: 15px; padding: 10px; background: rgba(59, 130, 246, 0.1); border-radius: 6px; border-left: 3px solid #60a5fa;">
                <p style="font-size: 12px; color: #60a5fa; margin-bottom: 5px;"><strong>Recommended:</strong></p>
                <p style="font-size: 13px; color: white;">${deflectionData.recommended.name}</p>
                <p style="font-size: 11px; color: #9ca3af; margin-top: 5px;">${deflectionData.recommended.reason || ''}</p>
            </div>
        `;
    }
    
    document.getElementById('deflection-content').innerHTML = html;
}

async function exportResults() {
    if (!state.lastSimulationId) {
        alert('No simulation to export');
        return;
    }
    
    const format = confirm('Export as JSON?\n\nOK = JSON\nCancel = CSV') ? 'json' : 'csv';
    
    try {
        const response = await fetch(`${API_BASE_URL}/api/export/${state.lastSimulationId}?format=${format}`);
        
        if (!response.ok) {
            const errorData = await response.json().catch(() => ({}));
            throw new Error(errorData.detail || 'Export failed');
        }
        
        const blob = await response.blob();
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `simulation_${state.lastSimulationId.slice(0, 8)}_${Date.now()}.${format}`;
        document.body.appendChild(a);
        a.click();
        
        setTimeout(() => {
            window.URL.revokeObjectURL(url);
            document.body.removeChild(a);
        }, 100);
        
        alert(`Downloaded as ${format.toUpperCase()}`);
    } catch (error) {
        console.error('Export error:', error);
        alert(`Export failed: ${error.message}`);
    }
}

function showMessage(text, type = 'info') {
    const existingResults = elements.results.innerHTML;
    if (existingResults.includes('SIMULATION RESULTS')) return;
    elements.results.innerHTML = `<p class="${type}">${text}</p>`;
}

function updateSliderValue(id, value, unit = '') {
    const element = document.getElementById(`${id}-value`);
    if (element) element.textContent = `${value}${unit}`;
}

function setupEventListeners() {
    elements.diameterSlider.addEventListener('input', (e) => {
        state.diameter = parseInt(e.target.value);
        updateSliderValue('diameter', state.diameter, ' m');
    });
    
    elements.densitySlider.addEventListener('input', (e) => {
        state.density = parseInt(e.target.value);
        updateSliderValue('density', state.density, ' kg/m³');
    });
    
    elements.velocitySlider.addEventListener('input', (e) => {
        state.velocity = parseInt(e.target.value);
        updateSliderValue('velocity', state.velocity, ' km/s');
    });
    
    elements.angleSlider.addEventListener('input', (e) => {
        state.angle = parseInt(e.target.value);
        updateSliderValue('angle', state.angle, '°');
    });
    
    elements.timeToImpact.addEventListener('change', (e) => {
        state.timeToImpact = parseFloat(e.target.value);
    });
    
    elements.impactProbability.addEventListener('change', (e) => {
        state.impactProbability = parseFloat(e.target.value);
    });
    
    elements.latitude.addEventListener('change', (e) => {
        state.latitude = parseFloat(e.target.value);
        updateImpactMarker({ lat: state.latitude, lng: state.longitude });
    });
    
    elements.longitude.addEventListener('change', (e) => {
        state.longitude = parseFloat(e.target.value);
        updateImpactMarker({ lat: state.latitude, lng: state.longitude });
    });
    
    elements.includeOrbit.addEventListener('change', (e) => {
        state.includeOrbit = e.target.checked;
    });
    
    elements.includeDeflection.addEventListener('change', (e) => {
        state.includeDeflection = e.target.checked;
    });
    
    elements.reductionStrategy.addEventListener('change', (e) => {
        state.reductionStrategy = e.target.checked;
    });
    
    elements.simulateBtn.addEventListener('click', runSimulation);
    elements.exportBtn.addEventListener('click', exportResults);
    
    elements.compareBtn.addEventListener('click', () => {
        showMessage('Scenario comparison feature coming soon', 'info');
    });
    
    document.querySelectorAll('.collapsible').forEach(el => {
        el.addEventListener('click', () => {
            el.classList.toggle('collapsed');
            const content = el.nextElementSibling;
            if (content) {
                content.classList.toggle('hidden');
            }
        });
    });
}

document.addEventListener('DOMContentLoaded', () => {
    console.log('Impactor-2025 initializing...');
    
    try {
        initMap();
        init3D();
        setupEventListeners();
        
        console.log('Frontend ready');
        
        fetch(`${API_BASE_URL}/health`)
            .then(res => res.json())
            .then(data => {
                console.log('Backend connected:', data);
                showMessage('System ready. Select impact location and run simulation.', 'info');
            })
            .catch(err => {
                console.error('Backend connection failed:', err);
                showMessage('Backend not detected. Check if server is running.', 'warning');
            });
    } catch (error) {
        console.error('Initialization error:', error);
        showMessage(`Initialization error: ${error.message}`, 'error');
    }
});