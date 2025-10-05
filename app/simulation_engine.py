# -*- coding: utf-8 -*-
# ----------------------------------------------------------------------
# --- ADVANCED SIMULATION ENGINE (NASA Challenge Requirements) ---
# --- TRAJECTORIES, DEFLECTION STRATEGIES AND RISK ASSESSMENT ---
# ----------------------------------------------------------------------
import math
import json
from typing import Dict, Any, List, Tuple
from dataclasses import dataclass
from enum import Enum

# --- Constants and Unit Conversions (SI Units) ---
JOULES_PER_MEGATON_TNT = 4.184e15
EARTH_RADIUS_KM = 6371
EARTH_MASS_KG = 5.972e24
GRAVITATIONAL_CONSTANT = 6.67430e-11  # m³/(kg·s²)
EARTH_MU = GRAVITATIONAL_CONSTANT * EARTH_MASS_KG  # Standard gravitational parameter
AU_TO_KM = 149597870.7  # 1 Astronomical Unit in km
SEISMIC_EFFICIENCY = 0.05
ATMOSPHERIC_DENSITY = 1.225
TYPICAL_ROCK_STRENGTH = 1e7
DEFENSE_VELOCITY_REDUCTION_FACTOR = 0.15

# Densities (kg/m³)
DENSITY_ROCK = 3000  
DENSITY_IRON = 8000  
DENSITY_WATER = 1030 

# --- Historical Impact Data ---
HISTORICAL_IMPACTS = {
    "Chicxulub": {
        "energy_mt": 100_000_000,
        "diameter_km": 10,
        "date": "66 million years ago",
        "description": "End of dinosaurs - Global winter and mass extinction"
    },
    "Tunguska": {
        "energy_mt": 15,
        "diameter_m": 60,
        "date": "1908",
        "description": "2000 km² forest devastation in Siberia"
    },
    "Chelyabinsk": {
        "energy_mt": 0.5,
        "diameter_m": 20,
        "date": "2013",
        "description": "Russia - 1500 injuries, thousands of buildings damaged"
    }
}

# Simplified Global City Data Model
CITIES: Dict[str, Dict[str, Any]] = {
    "Istanbul": {"latitude": 41.0082, "longitude": 28.9784, "population_density_km2": 4500, "urban_area_km2": 2500},
    "Ankara": {"latitude": 39.9334, "longitude": 32.8597, "population_density_km2": 500, "urban_area_km2": 800},
    "Izmir": {"latitude": 38.4237, "longitude": 27.1428, "population_density_km2": 700, "urban_area_km2": 600},
    "New York": {"latitude": 40.7128, "longitude": -74.0060, "population_density_km2": 10500, "urban_area_km2": 1200},
    "London": {"latitude": 51.5074, "longitude": -0.1278, "population_density_km2": 5700, "urban_area_km2": 1500},
    "Tokyo": {"latitude": 35.6895, "longitude": 139.6917, "population_density_km2": 6100, "urban_area_km2": 2000},
}

# --- Deflection Strategy Enum ---
class DeflectionStrategy(Enum):
    NONE = "none"
    KINETIC_IMPACTOR = "kinetic"
    GRAVITY_TRACTOR = "gravity_tractor"
    LASER_ABLATION = "laser"
    NUCLEAR_STANDOFF = "nuclear"

# --- Data Classes ---
@dataclass
class OrbitalElements:
    """Kepler orbital elements"""
    semi_major_axis_km: float  # a - Semi-major axis
    eccentricity: float  # e - Eccentricity (0-1)
    inclination_deg: float  # i - Orbital inclination
    longitude_ascending_node_deg: float  # Ω - Longitude of ascending node
    argument_periapsis_deg: float  # ω - Argument of periapsis
    true_anomaly_deg: float  # ν - True anomaly

@dataclass
class DeflectionResult:
    """Deflection strategy result"""
    strategy: str
    delta_v_ms: float  # Required velocity change (m/s)
    energy_required_joules: float
    mission_duration_days: float
    success_probability: float
    minimum_warning_time_days: float
    description: str

# =============================================================================
# --- NASA REQUIREMENT 1: ORBIT TRAJECTORY SIMULATION ---
# =============================================================================

def calculate_orbit_trajectory(
    orbital_elements: OrbitalElements,
    time_steps: int = 100,
    time_to_impact_days: float = 365
) -> List[Dict[str, float]]:
    """
    Calculate asteroid trajectory from Kepler orbital elements.
    
    Returns:
        List of positions: [{"time_days", "x_km", "y_km", "z_km", "distance_earth_km"}]
    """
    trajectory = []
    
    a = orbital_elements.semi_major_axis_km
    e = orbital_elements.eccentricity
    i_rad = math.radians(orbital_elements.inclination_deg)
    omega_rad = math.radians(orbital_elements.longitude_ascending_node_deg)
    w_rad = math.radians(orbital_elements.argument_periapsis_deg)
    
    # Orbital period (Kepler's 3rd Law)
    period_seconds = 2 * math.pi * math.sqrt((a * 1000) ** 3 / EARTH_MU)
    period_days = period_seconds / 86400
    
    for step in range(time_steps):
        t_fraction = step / time_steps
        time_days = time_to_impact_days * (1 - t_fraction)
        
        # Mean anomaly calculation
        M = 2 * math.pi * (time_days / period_days)
        
        # Eccentric anomaly (Newton-Raphson solution)
        E = M
        for _ in range(10):
            E = M + e * math.sin(E)
        
        # True anomaly
        nu = 2 * math.atan2(
            math.sqrt(1 + e) * math.sin(E / 2),
            math.sqrt(1 - e) * math.cos(E / 2)
        )
        
        # Position in orbital plane
        r = a * (1 - e * math.cos(E))
        x_orbit = r * math.cos(nu)
        y_orbit = r * math.sin(nu)
        
        # Transform to 3D coordinates (Rotation matrices)
        cos_omega = math.cos(omega_rad)
        sin_omega = math.sin(omega_rad)
        cos_w = math.cos(w_rad)
        sin_w = math.sin(w_rad)
        cos_i = math.cos(i_rad)
        sin_i = math.sin(i_rad)
        
        x_km = (cos_omega * cos_w - sin_omega * sin_w * cos_i) * x_orbit + \
               (-cos_omega * sin_w - sin_omega * cos_w * cos_i) * y_orbit
        
        y_km = (sin_omega * cos_w + cos_omega * sin_w * cos_i) * x_orbit + \
               (-sin_omega * sin_w + cos_omega * cos_w * cos_i) * y_orbit
        
        z_km = (sin_w * sin_i) * x_orbit + (cos_w * sin_i) * y_orbit
        
        distance_earth = math.sqrt(x_km**2 + y_km**2 + z_km**2)
        
        trajectory.append({
            "time_days": time_days,
            "x_km": x_km,
            "y_km": y_km,
            "z_km": z_km,
            "distance_earth_km": distance_earth,
            "orbital_velocity_kms": math.sqrt(EARTH_MU / (r * 1000)) / 1000
        })
    
    return trajectory

def estimate_impact_probability(
    miss_distance_km: float,
    uncertainty_km: float,
    time_to_close_approach_days: float
) -> float:
    """
    Calculate impact probability (simplified model).
    
    Args:
        miss_distance_km: Closest approach distance to Earth
        uncertainty_km: Orbital uncertainty
        time_to_close_approach_days: Days until close approach
    """
    # Earth's impact cross-section (including atmosphere)
    earth_impact_radius = EARTH_RADIUS_KM + 100  # 100 km atmosphere
    
    # Uncertainty increases with time
    scaled_uncertainty = uncertainty_km * (1 + time_to_close_approach_days / 365)
    
    if miss_distance_km <= earth_impact_radius:
        return 1.0  # Certain impact
    
    if miss_distance_km > earth_impact_radius + 3 * scaled_uncertainty:
        return 0.0  # Negligible risk
    
    # Gaussian distribution assumption
    sigma = scaled_uncertainty
    probability = math.exp(-0.5 * ((miss_distance_km - earth_impact_radius) / sigma) ** 2)
    
    return min(1.0, max(0.0, probability))

# =============================================================================
# --- NASA REQUIREMENT 2: DETAILED DEFLECTION STRATEGIES ---
# =============================================================================

def calculate_deflection_strategy(
    asteroid_mass_kg: float,
    current_velocity_ms: float,
    time_until_impact_days: float,
    strategy_type: DeflectionStrategy,
    asteroid_diameter_m: float
) -> DeflectionResult:
    """
    Analyze and compare different deflection strategies.
    
    Returns:
        DeflectionResult with detailed mission parameters
    """
    
    if strategy_type == DeflectionStrategy.KINETIC_IMPACTOR:
        # NASA DART-like kinetic impactor
        impactor_mass = 500  # kg (DART: 570 kg)
        impactor_velocity = 6000  # m/s (DART: ~6.6 km/s)
        momentum_enhancement = 3.0  # Beta factor (ejecta effect)
        
        # Momentum transfer
        delta_v = (impactor_mass * impactor_velocity * momentum_enhancement) / asteroid_mass_kg
        
        # Minimum warning time (rocket prep + flight time)
        min_warning = 180  # 6 months
        mission_duration = max(180, time_until_impact_days * 0.5)
        
        # Success probability (decreases with time)
        if time_until_impact_days < min_warning:
            success_prob = 0.1
        elif time_until_impact_days > 730:  # Over 2 years
            success_prob = 0.95
        else:
            success_prob = 0.5 + (time_until_impact_days - min_warning) / 1100
        
        energy_required = 0.5 * impactor_mass * impactor_velocity ** 2
        
        return DeflectionResult(
            strategy="Kinetic Impactor (DART-type)",
            delta_v_ms=delta_v,
            energy_required_joules=energy_required,
            mission_duration_days=mission_duration,
            success_probability=success_prob,
            minimum_warning_time_days=min_warning,
            description=f"500kg impactor, {momentum_enhancement}x momentum boost, "
                       f"velocity change: {delta_v*1000:.2f} mm/s"
        )
    
    elif strategy_type == DeflectionStrategy.GRAVITY_TRACTOR:
        # Gravity tractor - long duration, low thrust
        spacecraft_mass = 20000  # kg
        tractor_distance = 100  # meters
        
        # Gravitational force: F = G * m1 * m2 / r²
        grav_force = GRAVITATIONAL_CONSTANT * spacecraft_mass * asteroid_mass_kg / (tractor_distance ** 2)
        
        # Delta-V accumulates over time
        operation_days = min(time_until_impact_days * 0.8, 1825)  # Max 5 years
        delta_v = (grav_force / asteroid_mass_kg) * operation_days * 86400
        
        min_warning = 1825  # 5 years (very long time required)
        
        if time_until_impact_days < min_warning:
            success_prob = 0.05
        else:
            success_prob = 0.80
        
        energy_required = spacecraft_mass * 1e7  # High energy (spacecraft launch)
        
        return DeflectionResult(
            strategy="Gravity Tractor",
            delta_v_ms=delta_v,
            energy_required_joules=energy_required,
            mission_duration_days=operation_days,
            success_probability=success_prob,
            minimum_warning_time_days=min_warning,
            description=f"20 ton spacecraft, {operation_days/365:.1f} year operation, "
                       f"cumulative velocity change: {delta_v*100:.1f} cm/s"
        )
    
    elif strategy_type == DeflectionStrategy.LASER_ABLATION:
        # Laser ablation - surface vaporization
        laser_power_watts = 1e6  # 1 MW laser
        ablation_efficiency = 0.05  # 5% energy produces thrust
        
        operation_days = min(time_until_impact_days * 0.6, 730)  # Max 2 years
        total_energy = laser_power_watts * operation_days * 86400
        
        # Ablated mass
        ablated_mass = total_energy * ablation_efficiency / (current_velocity_ms ** 2)
        
        # Rocket equation-like delta-v
        if ablated_mass < asteroid_mass_kg:
            delta_v = current_velocity_ms * math.log(asteroid_mass_kg / (asteroid_mass_kg - ablated_mass))
        else:
            delta_v = current_velocity_ms * 0.1  # Limited effect
        
        min_warning = 730  # 2 years
        success_prob = 0.70 if time_until_impact_days > min_warning else 0.2
        
        return DeflectionResult(
            strategy="Laser Ablation",
            delta_v_ms=delta_v,
            energy_required_joules=total_energy,
            mission_duration_days=operation_days,
            success_probability=success_prob,
            minimum_warning_time_days=min_warning,
            description=f"1MW laser, {operation_days/30:.0f} month operation, "
                       f"{ablated_mass/1000:.1f} ton ablation"
        )
    
    elif strategy_type == DeflectionStrategy.NUCLEAR_STANDOFF:
        # Nuclear explosive (last resort)
        warhead_yield_mt = 1.0  # 1 megaton
        standoff_distance_km = 1.0  # 1 km standoff detonation
        coupling_efficiency = 0.10  # 10% energy transfer
        
        explosion_energy = warhead_yield_mt * JOULES_PER_MEGATON_TNT
        transferred_energy = explosion_energy * coupling_efficiency
        
        # Momentum transfer via surface vaporization
        delta_v = math.sqrt(2 * transferred_energy / asteroid_mass_kg)
        
        min_warning = 90  # 3 months (emergency)
        success_prob = 0.60  # Risky (fragmentation risk)
        
        return DeflectionResult(
            strategy="Nuclear Standoff (Last Resort)",
            delta_v_ms=delta_v,
            energy_required_joules=explosion_energy,
            mission_duration_days=min(90, time_until_impact_days * 0.3),
            success_probability=success_prob,
            minimum_warning_time_days=min_warning,
            description=f"1MT nuclear device, {standoff_distance_km}km standoff, "
                       f"RISK: Fragmentation possible!"
        )
    
    else:  # NONE
        return DeflectionResult(
            strategy="No Deflection",
            delta_v_ms=0.0,
            energy_required_joules=0.0,
            mission_duration_days=0.0,
            success_probability=0.0,
            minimum_warning_time_days=0.0,
            description="No deflection strategy applied"
        )

def compare_deflection_strategies(
    asteroid_mass_kg: float,
    current_velocity_ms: float,
    time_until_impact_days: float,
    asteroid_diameter_m: float
) -> Dict[str, DeflectionResult]:
    """Compare all deflection strategies"""
    strategies = {}
    
    for strategy in DeflectionStrategy:
        if strategy != DeflectionStrategy.NONE:
            result = calculate_deflection_strategy(
                asteroid_mass_kg,
                current_velocity_ms,
                time_until_impact_days,
                strategy,
                asteroid_diameter_m
            )
            strategies[strategy.value] = result
    
    return strategies

# =============================================================================
# --- NASA REQUIREMENT 3: RISK SCORING (Torino Scale) ---
# =============================================================================

def calculate_torino_scale(
    energy_mt: float,
    impact_probability: float,
    time_to_impact_years: float
) -> Dict[str, Any]:
    """
    Torino Scale risk assessment (0-10).
    
    Scale:
    0 = No hazard
    1 = Normal (routine discovery)
    2-4 = Meriting attention by astronomers
    5-7 = Threatening (tracking essential)
    8-10 = Certain collisions (global to regional)
    """
    
    # Energy categories (MT TNT)
    if energy_mt < 1:
        energy_category = 1
    elif energy_mt < 10:
        energy_category = 2
    elif energy_mt < 100:
        energy_category = 3
    elif energy_mt < 10000:
        energy_category = 4
    else:
        energy_category = 5
    
    # Probability categories
    if impact_probability < 1e-8:
        prob_category = 0
    elif impact_probability < 1e-6:
        prob_category = 1
    elif impact_probability < 1e-4:
        prob_category = 2
    elif impact_probability < 0.01:
        prob_category = 3
    elif impact_probability < 0.99:
        prob_category = 4
    else:
        prob_category = 5
    
    # Torino value (lookup table-like)
    if prob_category == 0:
        torino_value = 0
    elif impact_probability >= 0.99:
        # Certain impact
        if energy_mt < 1:
            torino_value = 8
        elif energy_mt < 100:
            torino_value = 9
        else:
            torino_value = 10
    else:
        # Uncertain cases
        base_value = min(energy_category, prob_category)
        if time_to_impact_years < 1:
            base_value += 2
        elif time_to_impact_years < 10:
            base_value += 1
        torino_value = min(10, base_value)
    
    # Color codes
    color_map = {
        0: "WHITE (No Hazard)",
        1: "GREEN (Normal)",
        2: "YELLOW (Meriting Attention)",
        3: "YELLOW (Meriting Attention)",
        4: "YELLOW (Meriting Attention)",
        5: "ORANGE (Threatening)",
        6: "ORANGE (Threatening)",
        7: "ORANGE (Threatening)",
        8: "RED (Certain Collision - Local)",
        9: "RED (Certain Collision - Regional)",
        10: "RED (Certain Collision - Global Catastrophe)"
    }
    
    return {
        "torino_scale": torino_value,
        "color_category": color_map[torino_value],
        "energy_category": energy_category,
        "probability_category": prob_category,
        "interpretation": get_torino_interpretation(torino_value, energy_mt)
    }

def get_torino_interpretation(torino_value: int, energy_mt: float) -> str:
    """Torino Scale value interpretation"""
    interpretations = {
        0: "Zero impact probability or too small to survive atmospheric entry.",
        1: "Routine discovery. Impact probability extremely low.",
        2: "Close pass but low impact probability. Observation recommended.",
        3: "Localized regional damage possible. Astronomers should monitor.",
        4: "Regional damage threat. Observation critical.",
        5: "Regional devastation threat. Urgent observation and public notification required.",
        6: "Global catastrophe threat. Governments on high alert.",
        7: "High global catastrophe threat. Emergency action plans activated.",
        8: f"Certain local impact. {energy_mt:.1f} MT energy. Evacuation plans active.",
        9: f"Certain regional catastrophe. {energy_mt:.1f} MT energy. International crisis.",
        10: f"Certain global catastrophe. {energy_mt:.1f} MT energy. Civilization-ending threat."
    }
    return interpretations.get(torino_value, "Unknown risk level")

# =============================================================================
# --- Existing Functions (From Original Code) ---
# =============================================================================

def haversine(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate distance between two points on Earth using Haversine formula (km)."""
    R = EARTH_RADIUS_KM 
    lat1_rad, lon1_rad, lat2_rad, lon2_rad = map(math.radians, [lat1, lon1, lat2, lon2])

    dlon = lon2_rad - lon1_rad
    dlat = lat2_rad - lat1_rad

    a = math.sin(dlat / 2)**2 + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(dlon / 2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    return R * c

def get_impact_location_type(latitude: float, longitude: float) -> str:
    """Determine if impact location is land or water based on coordinates."""
    if (40.0 < latitude < 42.0 and -75.0 < longitude < -73.0) or \
       (40.5 < latitude < 41.5 and 28.0 < longitude < 30.0) or \
       (abs(latitude) < 60 and (longitude < -10 and longitude > -90 or longitude < -150 or longitude > 140)):
        return "water"
    return "land"

def calculate_mass(diameter_m: float, projectile_density: float) -> float:
    """Calculate asteroid mass (kg)."""
    radius_m = diameter_m / 2
    volume_m3 = (4/3) * math.pi * (radius_m ** 3)
    return volume_m3 * projectile_density

def atmospheric_entry_check(diameter_m: float, density_kg_m3: float, velocity_ms: float, angle_deg: float) -> float:
    """Calculate atmospheric deceleration and fragmentation effects."""
    initial_velocity = velocity_ms
    
    if initial_velocity < 11000:
        return initial_velocity * 0.8

    try:
        angle_rad = math.radians(angle_deg)
    except ValueError:
        angle_rad = math.radians(90.0)

    ram_pressure = 0.5 * ATMOSPHERIC_DENSITY * (initial_velocity ** 2)
    
    if density_kg_m3 <= DENSITY_ROCK and ram_pressure > TYPICAL_ROCK_STRENGTH:
        if diameter_m < 50:
            return max(2000.0, initial_velocity * 0.3)
        if diameter_m < 10:
            return max(1000.0, initial_velocity * 0.2)

    C_d = 0.5
    A = math.pi * (diameter_m / 2)**2
    M = calculate_mass(diameter_m, density_kg_m3)
    
    sin_angle = math.sin(angle_rad)
    if sin_angle == 0:
        delta_v_estimate = 0
    else:
        delta_v_estimate = (C_d * ATMOSPHERIC_DENSITY * A * 100000) / (2 * M * sin_angle)
    
    final_velocity = max(1000.0, initial_velocity - delta_v_estimate)

    return final_velocity

def calculate_kinetic_energy(diameter_m: float, initial_velocity_ms: float, density_kg_m3: float, angle_deg: float, reduction_strategy: bool) -> tuple[float, float, float, str]:
    """Calculate asteroid mass, surface-reaching velocity and energy."""
    
    mass_kg = calculate_mass(diameter_m, density_kg_m3)
    final_velocity_ms = atmospheric_entry_check(diameter_m, density_kg_m3, initial_velocity_ms, angle_deg)
    current_velocity = final_velocity_ms
    
    velocity_loss_ratio = final_velocity_ms / initial_velocity_ms
    if velocity_loss_ratio < 0.5:
        atmospheric_status = f"Significant Atmospheric Slowdown (Velocity Loss: {(1-velocity_loss_ratio)*100:.0f}%)"
    else:
        atmospheric_status = "Minimal Atmospheric Effect (Reached Surface Intact)"

    if reduction_strategy:
        velocity_reduction = current_velocity * DEFENSE_VELOCITY_REDUCTION_FACTOR
        current_velocity = max(500.0, current_velocity - velocity_reduction)
        
        if final_velocity_ms > 0:
            energy_reduction = 1 - ((current_velocity / final_velocity_ms) ** 2)
        else:
            energy_reduction = 0.0
        
        atmospheric_status = (
            f"DEFENSE SUCCESS: Kinetic Impactor/Deflection Applied. "
            f"Velocity Reduced by {DEFENSE_VELOCITY_REDUCTION_FACTOR * 100:.1f}%. "
            f"Kinetic Energy Reduced by {energy_reduction * 100:.1f}%. "
            f"(Final Velocity: {current_velocity/1000:,.1f} km/s)"
        )
        
    kinetic_energy_joules = 0.5 * mass_kg * (current_velocity ** 2)
    
    return kinetic_energy_joules, mass_kg, current_velocity, atmospheric_status

def calculate_crater_dimensions(kinetic_energy_joules: float, target_density: float, impact_location: str) -> Dict[str, str]:
    """Calculate crater diameter and depth using realistic Pi-Scaling Model."""
    energy_mt = kinetic_energy_joules / JOULES_PER_MEGATON_TNT
    
    if impact_location == "land":
        crater_diameter_km = 1.8 * (energy_mt ** 0.29) if energy_mt > 0 else 0.0
        crater_depth_km = crater_diameter_km / 10
    else:
        crater_diameter_km = 2.2 * (energy_mt ** 0.28) if energy_mt > 0 else 0.0
        crater_depth_km = crater_diameter_km / 8
        
    final_diameter_m = crater_diameter_km * 1000 
    final_depth_m = crater_depth_km * 1000
    
    if final_diameter_m < 50:
        return {"diameter": "Small Pit (< 50m)", "depth": "Shallow Damage", "info": "Localized surface damage."}
        
    return {
        "diameter": f"{final_diameter_m:,.0f} m",
        "depth": f"{final_depth_m:,.0f} m",
        "info": f"Target density: {target_density:.0f} kg/m³. Transient crater diameter estimated."
    }

def calculate_seismic_effect_magnitude(kinetic_energy_joules: float) -> float:
    """Moment Magnitude (Mw) based on seismic energy."""
    energy_joules_to_seismic = kinetic_energy_joules * SEISMIC_EFFICIENCY
    try:
        if energy_joules_to_seismic <= 0:
             return 0.0
        log_es = math.log10(energy_joules_to_seismic)
        seismic_magnitude = (log_es - 4.8) / 1.5
        return max(0.0, seismic_magnitude)
    except ValueError:
        return 0.0

def get_damage_radii(kinetic_energy_joules: float) -> Dict[str, float]:
    """Nuclear weapon scaling laws - real scientific formulas."""
    energy_mt = kinetic_energy_joules / JOULES_PER_MEGATON_TNT
    
    if energy_mt <= 0:
        return {
            "Air_Blast_5psi_Radius_km": 0.0,
            "Air_Blast_1psi_Radius_km": 0.0,
            "Thermal_25cal_Radius_km": 0.0,
            "Air_Blast_5psi": "0.0 km (Absolute Destruction - 5 psi)",
            "Air_Blast_1psi": "0.0 km (Severe Damage - 1 psi)",
            "Thermal_Radius": "0.0 km (3rd Degree Burns)"
        }
    
    blast_radius_5psi_km = 2.3 * (energy_mt ** (1/3))
    blast_radius_1psi_km = 5.5 * (energy_mt ** (1/3))
    thermal_radius_25cal_km = 7.6 * (energy_mt ** (1/2))
    
    return {
        "Air_Blast_5psi_Radius_km": blast_radius_5psi_km,
        "Air_Blast_1psi_Radius_km": blast_radius_1psi_km,
        "Thermal_25cal_Radius_km": thermal_radius_25cal_km,
        "Air_Blast_5psi": f"{blast_radius_5psi_km:,.1f} km (Absolute Destruction - 5 psi)",
        "Air_Blast_1psi": f"{blast_radius_1psi_km:,.1f} km (Severe Damage - 1 psi)",
        "Thermal_Radius": f"{thermal_radius_25cal_km:,.1f} km (3rd Degree Burns)"
    }

def calculate_tsunami_risk(kinetic_energy_joules: float, impact_location: str) -> str:
    """Tsunami risk assessment."""
    energy_mt = kinetic_energy_joules / JOULES_PER_MEGATON_TNT

    if impact_location.lower() == 'water':
        if energy_mt > 100000:
            return "GLOBAL CATASTROPHE (> 100 m Wave Height, Continental Impact)"
        elif energy_mt > 10000:
            return "MAJOR CATASTROPHE: Giant Tsunami (30-100 m Wave, Ocean-Wide Impact)"
        elif energy_mt > 1000:
            return "HIGH RISK: Destructive Tsunami (10-30 m Wave, Regional Impact)"
        elif energy_mt > 100:
            return "MODERATE RISK: Large Tsunami (3-10 m Wave, National Coastal Impact)"
        else:
            return "LOW RISK: Localized Tsunami (< 3 m Wave)"

    return "No Risk (Terrestrial Impact)"

def calculate_global_population_impact(
    latitude: float, 
    longitude: float, 
    air_blast_radius_5psi_km: float
) -> Dict[str, Any]:
    """Population loss estimate based on air blast radius."""
    
    total_estimated_loss = 0
    detailed_city_impacts = []
    
    if air_blast_radius_5psi_km <= 0:
        return {
            "Total_Global_Estimated_Loss": 0,
            "Total_Global_Loss_Text": "Total Estimated Global Loss: 0 people (No Impact Zone)",
            "Detailed_Impacts_List": []
        }
    
    for city_name, data in CITIES.items():
        city_lat, city_lon = data["latitude"], data["longitude"]
        distance_km = haversine(latitude, longitude, city_lat, city_lon)
        city_pop_density = data["population_density_km2"]
        city_urban_area = data["urban_area_km2"]
        
        estimated_loss_for_city = 0
        impact_description = "Outside Impact Zone"
        
        if distance_km < air_blast_radius_5psi_km:
            impact_description = "TOTAL LOSS: Complete Destruction (5 psi Overpressure)"
            affected_area = min(city_urban_area, math.pi * air_blast_radius_5psi_km**2)
            estimated_loss_for_city = city_pop_density * affected_area * 0.90
        elif distance_km < air_blast_radius_5psi_km * 2.4:
            impact_description = "SEVERE DAMAGE: Structural Collapse (1-5 psi Range)"
            damage_factor = (air_blast_radius_5psi_km * 2.4 - distance_km) / (air_blast_radius_5psi_km * 1.4)
            damage_factor = max(0, min(1, damage_factor))
            estimated_loss_for_city = city_pop_density * city_urban_area * damage_factor * 0.35
        elif distance_km < air_blast_radius_5psi_km * 4:
            impact_description = "MINOR DAMAGE: Glass Breakage, Minor Injuries"
            damage_factor = (air_blast_radius_5psi_km * 4 - distance_km) / (air_blast_radius_5psi_km * 2)
            damage_factor = max(0, min(1, damage_factor))
            estimated_loss_for_city = city_pop_density * city_urban_area * damage_factor * 0.05
        
        total_estimated_loss += max(0, estimated_loss_for_city)
        
        detailed_city_impacts.append({
            "City": city_name,
            "Distance": f"{distance_km:,.1f} km",
            "Population_Density": f"{city_pop_density:,} people/km²",
            "Urban_Area": f"{city_urban_area:,} km²",
            "Impact_Category": impact_description,
            "Estimated_Loss": f"{int(estimated_loss_for_city):,} people"
        })

    return {
        "Total_Global_Estimated_Loss": int(total_estimated_loss),
        "Total_Global_Loss_Text": f"Total Estimated Loss: {int(total_estimated_loss):,} people (Selected cities)",
        "Detailed_Impacts_List": detailed_city_impacts
    }

# =============================================================================
# --- NASA REQUIREMENT 4: HISTORICAL COMPARISONS ---
# =============================================================================

def compare_with_historical_impacts(energy_mt: float, diameter_m: float) -> Dict[str, Any]:
    """Compare current asteroid with historical impacts"""
    comparisons = []
    
    for event_name, event_data in HISTORICAL_IMPACTS.items():
        historical_energy = event_data["energy_mt"]
        energy_ratio = energy_mt / historical_energy
        
        if energy_ratio > 1:
            comparison_text = f"{energy_ratio:.1f}x more powerful"
        elif energy_ratio < 1:
            comparison_text = f"{1/energy_ratio:.1f}x less powerful"
        else:
            comparison_text = "Equal power"
        
        comparisons.append({
            "event": event_name,
            "date": event_data["date"],
            "historical_energy_mt": f"{historical_energy:,.0f} MT",
            "comparison": comparison_text,
            "description": event_data["description"]
        })
    
    # Find closest historical event
    closest_event = min(
        comparisons,
        key=lambda x: abs(math.log10(energy_mt) - math.log10(HISTORICAL_IMPACTS[x["event"]]["energy_mt"]))
    )
    
    return {
        "all_comparisons": comparisons,
        "closest_historical_analog": closest_event,
        "severity_assessment": get_severity_assessment(energy_mt)
    }

def get_severity_assessment(energy_mt: float) -> str:
    """Severity assessment based on energy level"""
    if energy_mt < 0.1:
        return "Minimal Threat - Atmospheric burnup or small crater"
    elif energy_mt < 1:
        return "Local Event - Chelyabinsk level (city damage)"
    elif energy_mt < 100:
        return "Regional Catastrophe - Tunguska level (regional devastation)"
    elif energy_mt < 10000:
        return "Continental Disaster - Continental effects, climate changes"
    else:
        return "Global Extinction Event - Chicxulub level, civilization-ending"

# =============================================================================
# --- MAIN SIMULATION FUNCTION (Enhanced) ---
# =============================================================================

def run_full_simulation(
    projectile_diameter: float,
    projectile_density: float,
    impact_velocity: float,
    impact_angle: float,
    latitude: float,
    longitude: float,
    distance_from_impact: float,
    reduction_strategy: bool,
    target_density: float,
    # New parameters
    orbital_elements: OrbitalElements = None,
    time_to_impact_days: float = 365,
    impact_probability: float = 1.0,
    include_orbit_trajectory: bool = False,
    include_deflection_analysis: bool = False
) -> Dict[str, Any]:
    """
    Full simulation - includes all NASA requirements.
    
    Args:
        ... (existing parameters)
        orbital_elements: Orbital elements (optional)
        time_to_impact_days: Days until impact
        impact_probability: Impact probability (0-1)
        include_orbit_trajectory: Add orbit animation
        include_deflection_analysis: Add deflection strategies
    """
    
    # Error checking
    if not all([projectile_diameter > 0, projectile_density > 0, impact_velocity > 0]):
        impact_velocity = max(1000.0, impact_velocity) 
    
    impact_location = get_impact_location_type(latitude, longitude)
    
    # 1. Kinetic Energy and Velocity Calculation
    ke_joules, mass_kg, final_velocity_ms, atmospheric_status = calculate_kinetic_energy(
        projectile_diameter, impact_velocity, projectile_density, impact_angle, reduction_strategy
    )
    
    energy_mt = ke_joules / JOULES_PER_MEGATON_TNT
    
    # 2. Surface Effects
    crater_results = calculate_crater_dimensions(ke_joules, target_density, impact_location)
    seismic_mw = calculate_seismic_effect_magnitude(ke_joules)
    tsunami_risk = calculate_tsunami_risk(ke_joules, impact_location)
    
    # 3. Damage Radii
    damage_radii = get_damage_radii(ke_joules)
    air_blast_5psi_km_numerical = damage_radii["Air_Blast_5psi_Radius_km"]
    
    # 4. Global Population Impact
    population_impact = calculate_global_population_impact(
        latitude, longitude, air_blast_5psi_km_numerical
    )
    
    # 5. Risk Scoring (Torino Scale)
    time_to_impact_years = time_to_impact_days / 365.25
    torino_assessment = calculate_torino_scale(energy_mt, impact_probability, time_to_impact_years)
    
    # 6. Historical Comparisons
    historical_comparison = compare_with_historical_impacts(energy_mt, projectile_diameter)
    
    # Base result structure
    result = {
        "Input_Parameters": {
            "Asteroid_Diameter": f"{projectile_diameter:.1f} m",
            "Initial_Velocity": f"{impact_velocity/1000:,.1f} km/s", 
            "Final_Surface_Velocity": f"{final_velocity_ms/1000:,.1f} km/s",
            "Asteroid_Density": f"{projectile_density:.0f} kg/m³",
            "Impact_Location": f"{latitude:.4f}° N, {longitude:.4f}° E",
            "Defense_Strategy": "Applied (Kinetic Impactor)" if reduction_strategy else "Not Applied",
            "Impact_Angle": f"{impact_angle:.1f}° (from vertical)",
            "Analysis_Distance": f"{distance_from_impact:.1f} km",
            "Time_to_Impact": f"{time_to_impact_days:.0f} days ({time_to_impact_years:.1f} years)",
            "Impact_Probability": f"{impact_probability*100:.2f}%"
        },
        "Physical_Results": {
            "Total_Kinetic_Energy_MT": f"{energy_mt:,.1f} Megaton TNT", 
            "Total_Kinetic_Energy_Joules": f"{ke_joules:.2e} Joules",
            "Estimated_Mass": f"{mass_kg/1e9:,.2f} Billion kg",
            "Atmospheric_Processing": atmospheric_status,
            "Impact_Surface_Type": impact_location.upper()
        },
        "Surface_Effects": {
            "Crater_Diameter": crater_results["diameter"],
            "Crater_Depth": crater_results["depth"],
            "Crater_Info": crater_results["info"],
            "Seismic_Magnitude": f"{seismic_mw:.1f} Mw" if seismic_mw > 0 else "Negligible (< 1.0 Mw)",
            "Tsunami_Assessment": tsunami_risk
        },
        "Damage_Radii": {
            "Air_Blast_5psi": damage_radii["Air_Blast_5psi"],
            "Air_Blast_1psi": damage_radii["Air_Blast_1psi"],
            "Thermal_Radius": damage_radii["Thermal_Radius"],
            "Note": "Radii calculated for idealized surface burst"
        },
        "Global_Impact_Assessment": population_impact,
        "Risk_Assessment": torino_assessment,
        "Historical_Context": historical_comparison
    }
    
    # 7. Optional: Orbit Trajectory
    if include_orbit_trajectory and orbital_elements:
        trajectory = calculate_orbit_trajectory(orbital_elements, time_steps=500, time_to_impact_days=time_to_impact_days)
        result["Orbit_Trajectory"] = {
            "data_points": trajectory,
            "total_steps": len(trajectory),
            "orbital_period_days": trajectory[0].get("orbital_period_days", "N/A") if trajectory else "N/A"
        }
    
    # 8. Optional: Deflection Strategies Analysis
    if include_deflection_analysis:
        deflection_strategies = compare_deflection_strategies(
            mass_kg, final_velocity_ms, time_to_impact_days, projectile_diameter
        )
        
        # Select best strategy
        best_strategy = max(
            deflection_strategies.items(),
            key=lambda x: x[1].success_probability * (1 / max(x[1].minimum_warning_time_days, 1))
        )
        
        result["Deflection_Analysis"] = {
            "all_strategies": {
                name: {
                    "strategy": strat.strategy,
                    "delta_v_ms": f"{strat.delta_v_ms:.3f} m/s",
                    "delta_v_cms": f"{strat.delta_v_ms*100:.2f} cm/s",
                    "energy_required": f"{strat.energy_required_joules:.2e} Joules",
                    "mission_duration_days": f"{strat.mission_duration_days:.0f} days",
                    "mission_duration_years": f"{strat.mission_duration_days/365:.1f} years",
                    "success_probability": f"{strat.success_probability*100:.1f}%",
                    "minimum_warning_days": f"{strat.minimum_warning_time_days:.0f} days",
                    "description": strat.description,
                    "feasible": strat.success_probability > 0.3
                }
                for name, strat in deflection_strategies.items()
            },
            "recommended": {
                "name": best_strategy[0],
                "reason": f"Highest combination of success probability and feasibility",
                "details": best_strategy[1].description
            },
            "time_constraint_warning": (
                "⚠️ URGENT: Current time insufficient for all strategies!" 
                if time_to_impact_days < 180 
                else "✓ Sufficient warning time available"
            )
        }
    
    return result

# =============================================================================
# --- SCENARIO COMPARISON FUNCTION ---
# =============================================================================

def compare_multiple_scenarios(scenarios: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Run and compare multiple scenarios in parallel.
    
    Args:
        scenarios: List of simulation input parameters
    
    Returns:
        Comparative analysis of all scenarios
    """
    results = []
    
    for idx, scenario in enumerate(scenarios):
        scenario_result = run_full_simulation(**scenario)
        scenario_result["scenario_id"] = idx + 1
        scenario_result["scenario_name"] = scenario.get("name", f"Scenario {idx + 1}")
        results.append(scenario_result)
    
    # Comparative analysis
    energies = [float(r["Physical_Results"]["Total_Kinetic_Energy_MT"].split()[0].replace(",", "")) 
                for r in results]
    casualties = [r["Global_Impact_Assessment"]["Total_Global_Estimated_Loss"] for r in results]
    torino_values = [r["Risk_Assessment"]["torino_scale"] for r in results]
    
    comparison_summary = {
        "total_scenarios": len(scenarios),
        "energy_range": {
            "min_mt": f"{min(energies):,.1f} MT",
            "max_mt": f"{max(energies):,.1f} MT",
            "average_mt": f"{sum(energies)/len(energies):,.1f} MT"
        },
        "casualty_range": {
            "min": f"{min(casualties):,} people",
            "max": f"{max(casualties):,} people",
            "total": f"{sum(casualties):,} people"
        },
        "risk_levels": {
            "highest_torino": max(torino_values),
            "lowest_torino": min(torino_values),
            "average_torino": sum(torino_values) / len(torino_values)
        },
        "worst_case_scenario": results[casualties.index(max(casualties))]["scenario_name"],
        "best_case_scenario": results[casualties.index(min(casualties))]["scenario_name"]
    }
    
    return {
        "comparison_summary": comparison_summary,
        "individual_results": results,
        "ranking_by_severity": sorted(
            results,
            key=lambda x: x["Risk_Assessment"]["torino_scale"],
            reverse=True
        )
    }

# =============================================================================
# --- UTILITY FUNCTIONS (Export/Utility) ---
# =============================================================================

def export_simulation_to_json(simulation_result: Dict[str, Any], filename: str = "simulation_result.json") -> str:
    """Save simulation results to JSON file"""
    try:
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(simulation_result, f, ensure_ascii=False, indent=2)
        return f"Results saved successfully: {filename}"
    except Exception as e:
        return f"Error: {str(e)}"

def generate_quick_summary(simulation_result: Dict[str, Any]) -> str:
    """Return brief summary of simulation results"""
    torino = simulation_result["Risk_Assessment"]["torino_scale"]
    energy = simulation_result["Physical_Results"]["Total_Kinetic_Energy_MT"]
    casualties = simulation_result["Global_Impact_Assessment"]["Total_Global_Estimated_Loss"]
    
    summary = f"""
    ========================================
    ASTEROID IMPACT SIMULATION - SUMMARY
    ========================================
    Risk Level: {torino}/10 ({simulation_result["Risk_Assessment"]["color_category"]})
    Energy: {energy}
    Estimated Loss: {casualties:,} people
    Assessment: {simulation_result["Risk_Assessment"]["interpretation"]}
    ========================================
    """
    return summary