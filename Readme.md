☄️ Impactor-2025: Planetary Defense Simulator
Advanced Simulation and Interactive Decision Support Tool
Team Name: S.T.A.R.
NASA Challenge: Meteor Madness

1. Executive Summary & Problem Solved 🎯
Impactor-2025 is a full-stack, data-driven web application designed to empower policymakers, scientists, and the public with the ability to model, assess, and mitigate hypothetical Near-Earth Asteroid (NEO) impact scenarios. It solves the core problem of fragmented data by unifying NASA NEO parameters and USGS geophysical impact scaling laws into a single, intuitive platform.

Mission Statement: To provide scientifically rigorous, rapid-response asteroid risk and mitigation analysis, visualized through an accessible and interactive interface.

2. Technical Architecture & Component Breakdown 🧠
The platform is engineered using a robust, modular architecture to ensure performance, scalability, and maintainability.

A. Backend (Data Processing & Simulation Core)
The backend is the computational heart, responsible for all complex physics calculations, data modeling, and API routing.

simulation_engine.py (Scientific Core):

Technology: Pure Python, Dataclasses, Enums.

Function: calculate_orbit_trajectory

Detail: Models the orbit using Kepler's Laws and orbital elements. Calculates precise 3D position vectors (x, y, z) over time for visualization.

Function: calculate_kinetic_energy

Detail: Determines the asteroid's true impact energy (in Megatons TNT) after accounting for Atmospheric Entry based on size, density, and angle.

Function: get_damage_radii

Detail: Implements Nuclear Weapon Scaling Laws to quantify Air Blast (5 psi / 1 psi) and Thermal Damage radii.

Function: calculate_torino_scale

Detail: Implements the official Torino Scale risk matrix, balancing impact probability, energy, and time to impact.

main.py (API Layer):

Technology: FastAPI, Uvicorn, Pydantic, httpx.

Function: handle_simulation

Detail: Main endpoint for receiving user inputs and returning complete simulation results, including Caching Logic to prevent redundant calculation.

Feature: rate_limit_middleware

Detail: Ensures API stability by enforcing a maximum request limit per client IP address.

B. Frontend (User Interface & Visualization)
The frontend offers an immersive and interactive experience, turning raw data into visual decisions.

app.js (JavaScript):

Technology: ES6+, Three.js & Leaflet Integration.

Function: renderOrbitalTrajectory

Detail: Takes Keplerian coordinates (from Python) and draws a single continuous path using THREE.Line. (Includes robust allOrbitalObjects cleanup logic to mitigate rendering bugs).

Function: drawImpactZones

Detail: Takes blast radii and renders concentric danger circles (5 psi, 1 psi, Thermal) onto the Leaflet map, providing a geo-localized impact assessment.

index.html (HTML5) & .css Files:

Content: Defines the Controls Panel and visualization containers.

Styling: Ensures a clean, dark-themed, and responsive UI. Includes visual design for the Torino Scale (Color-Coded Risk Matrix).

3. Scientific Models and Formulas (Deep Dive) 🔬
The core scientific reliability of Impactor-2025 is based on the application of industry-standard physical scaling relationships.

Kinetic Energy (E) Calculation:

Principle: Standard Kinetic Energy Formula.

Focus: Calculation focuses on surface-reaching velocity after drag and fragmentation effects are factored in, providing a precise MT equivalent.

Crater Diameter (Dc) Estimation:

Principle: Based on Pi-Scaling Relations (derived from energy and target density).

Focus: Uses different exponents applied for Land versus Ocean impacts (simulating complex geological targets).

Seismic Magnitude (Mw) Estimate:

Principle: Standard Seismic Energy to Moment Magnitude Conversion.

Focus: Estimates Seismic Moment Magnitude based on calculated seismic energy efficiency (5% of kinetic energy).

Deflection (ΔV) Requirement:

Principle: Derived from Momentum Transfer (Kinetic Impactor) or Gravitational Force Accumulation (Gravity Tractor).

Focus: Calculates the required velocity change (m/s) needed to achieve a successful miss distance over the warning time.

Geographic Distance Measurement:

Principle: Haversine Formula.

Focus: Used to accurately calculate the distance (km) between the impact location and major population centers.

4. Application Workflow & User Guide 🚀
4.1. Deployment and Startup Sequence
Step 1: Launch the Backend (Simulation Engine)

Command: Execute uvicorn app.main:app --reload --host 0.0.0.0 --port 8000 in your terminal.

Step 2: Launch the Frontend (User Interface)

Action: Double-click index.html in your web browser.

Connection Logic: The app.js file immediately attempts a health check (/health endpoint) on the backend to confirm the API is active before allowing simulation.

4.2. Interpreting the Simulation Results
Impact Energy: The total kinetic energy delivered upon impact. This value drives the subsequent damage calculations.

Final Velocity: The asteroid's speed upon impact, factoring in deceleration and potential fragmentation during Atmospheric Entry.

Damage Zones (5 psi / 1 psi): The radial distance (km) from ground zero where air blast overpressure will cause Absolute Destruction (5 psi) or Severe Structural Damage (1 psi).

Torino Scale: The international standard (0-10) for categorizing impact hazard risk.

4.3. Advanced Decision Support Modules
3D Trajectory Visualization (Three.js): Displays the asteroid's Keplerian Orbital Path relative to the Earth. (Note: Any visual artifacts are a known frontend rendering bug and do not affect the backend calculations).

Deflection Strategy Analysis: Compares the feasibility of various planetary defense strategies based on the available warning time (Mission Duration vs. Minimum Warning Days).

5. Vision for Future Development 💡
Priority Fix: Resolve the known Three.js render cleaning bug to stabilize the 3D Trajectory Visualization.

Dynamic Entrainment: Implement live data fetching from NASA NEO API for dynamic "Asteroid of the Week" scenarios.

Educational Enhancement: Integrate explanatory Tooltips directly into the interface to demystify complex terms like 'Eccentricity' and 'Pi-Scaling' for the public.

Advanced Deflection: Incorporate more complex success probability models for mitigation strategies, integrating geological and structural stability data for asteroid fragmentation risk.

🤝 6. Team Members (S.T.A.R.)
Aydin Baris AKBULUT: [Lead Developer, Simulation Engineer]

Sudenur EVES: [Frontend/UI Design & Integration]

Nadire CAPKİN: [Backend/Scientific Modeling & Testing]