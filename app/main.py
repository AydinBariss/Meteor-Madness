# -*- coding: utf-8 -*-
# ----------------------------------------------------------------------
# --- IMPACTOR-2025 API - COMPLETE NASA CHALLENGE VERSION ---
# --- FIX: Export endpoint made Windows-compatible ---
# ----------------------------------------------------------------------
import math
import logging
import asyncio
import os
import sys
import hashlib
import json
import tempfile
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, Tuple, List
from functools import lru_cache, wraps
from time import time

# Third-party libraries
from fastapi import FastAPI, HTTPException, Query, Request, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse
from pydantic import BaseModel, Field 
import httpx

# --- Simulation Engine Import ---
try:
    current_dir = os.path.dirname(os.path.abspath(__file__))
    if current_dir not in sys.path:
        sys.path.append(current_dir)
except NameError:
    if "." not in sys.path:
        sys.path.append(".")

try:
    from simulation_engine import (
        run_full_simulation,
        OrbitalElements,
        DeflectionStrategy,
        compare_deflection_strategies,
        calculate_orbit_trajectory,
        compare_multiple_scenarios,
        export_simulation_to_json,
        generate_quick_summary,
        HISTORICAL_IMPACTS
    )
except ImportError as e:
    print(f"FATAL ERROR: simulation_engine module could not be loaded: {e}")
    raise

# Logging
logging.basicConfig(
    level=logging.INFO, 
    format='%(asctime)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger(__name__)

# --- In-Memory Cache and Rate Limiting ---
class SimulationCache:
    """Cache simulation results in memory"""
    def __init__(self, max_size: int = 100, ttl_seconds: int = 3600):
        self.cache: Dict[str, Tuple[Any, float]] = {}
        self.max_size = max_size
        self.ttl_seconds = ttl_seconds
    
    def get(self, key: str) -> Optional[Any]:
        if key in self.cache:
            result, timestamp = self.cache[key]
            if time() - timestamp < self.ttl_seconds:
                logger.info(f"Cache HIT: {key[:16]}...")
                return result
            else:
                del self.cache[key]
        return None
    
    def set(self, key: str, value: Any):
        if len(self.cache) >= self.max_size:
            oldest_key = min(self.cache.keys(), key=lambda k: self.cache[k][1])
            del self.cache[oldest_key]
        self.cache[key] = (value, time())
        logger.info(f"Cache SET: {key[:16]}... (Total: {len(self.cache)})")
    
    def clear(self):
        self.cache.clear()
        logger.info("Cache cleared")

class RateLimiter:
    """Simple rate limiting (IP-based)"""
    def __init__(self, requests_per_minute: int = 30):
        self.requests: Dict[str, List[float]] = {}
        self.limit = requests_per_minute
    
    def is_allowed(self, client_id: str) -> bool:
        now = time()
        if client_id not in self.requests:
            self.requests[client_id] = []
        
        self.requests[client_id] = [
            req_time for req_time in self.requests[client_id]
            if now - req_time < 60
        ]
        
        if len(self.requests[client_id]) >= self.limit:
            return False
        
        self.requests[client_id].append(now)
        return True

simulation_cache = SimulationCache(max_size=100, ttl_seconds=3600)
rate_limiter = RateLimiter(requests_per_minute=30)

def get_cache_key(data: Dict) -> str:
    """Generate cache key from simulation parameters"""
    sorted_data = json.dumps(data, sort_keys=True)
    return hashlib.md5(sorted_data.encode()).hexdigest()

# --- Data Models ---

class OrbitalElementsInput(BaseModel):
    """Orbital elements input"""
    semi_major_axis_km: float = Field(..., gt=0, description="Semi-major axis (km)", example=150000000)
    eccentricity: float = Field(..., ge=0, lt=1, description="Eccentricity (0-1)", example=0.2)
    inclination_deg: float = Field(..., ge=0, le=180, description="Orbital inclination (degrees)", example=15.0)
    longitude_ascending_node_deg: float = Field(0, ge=0, le=360, description="Longitude of ascending node", example=90.0)
    argument_periapsis_deg: float = Field(0, ge=0, le=360, description="Argument of periapsis", example=45.0)
    true_anomaly_deg: float = Field(0, ge=0, le=360, description="True anomaly", example=0.0)

class SimulationInput(BaseModel):
    """Advanced simulation inputs"""
    projectile_diameter: float = Field(..., gt=0, description="Asteroid diameter (m)", example=200.0)
    projectile_density: float = Field(..., gt=0, description="Density (kg/m³)", example=3000.0)
    impact_velocity: float = Field(..., gt=0, description="Velocity (km/s)", example=25.0)
    impact_angle: float = Field(..., ge=0, le=90, description="Angle (degrees)", example=45.0)
    latitude: float = Field(..., ge=-90, le=90, description="Latitude", example=41.0082)
    longitude: float = Field(..., ge=-180, le=180, description="Longitude", example=28.9784)
    distance_from_impact: float = Field(..., ge=0, description="Distance (km)", example=0.0)
    reduction_strategy: Optional[bool] = Field(False, description="Simple defense (legacy)")
    time_to_impact_days: Optional[float] = Field(365, gt=0, description="Days until impact", example=730)
    impact_probability: Optional[float] = Field(1.0, ge=0, le=1, description="Probability (0-1)", example=0.15)
    orbital_elements: Optional[OrbitalElementsInput] = Field(None, description="Orbital elements")
    include_orbit_trajectory: Optional[bool] = Field(False, description="Include orbit data")
    include_deflection_analysis: Optional[bool] = Field(False, description="Include deflection analysis")

class ScenarioInput(BaseModel):
    """Multiple scenario comparison"""
    name: str = Field(..., description="Scenario name", example="Large Asteroid")
    simulation_params: SimulationInput

class NotificationMessage(BaseModel):
    recipient: str = Field(..., description="Recipient", example="Team Leader")
    message: str = Field(..., description="Message", example="Emergency alert")

# FastAPI application
app = FastAPI(
    title="Impactor-2025 API - Complete NASA Challenge Edition",
    description="""
    🚀 NASA Space Apps Challenge - Full-Featured Asteroid Simulation
    
    ✅ ORBIT SIMULATION: 3D trajectory with Kepler mechanics
    ✅ DEFLECTION STRATEGIES: Kinetic, Gravity Tractor, Laser, Nuclear
    ✅ RISK SCORING: Torino Scale (0-10) assessment
    ✅ HISTORICAL COMPARISONS: Chicxulub, Tunguska, Chelyabinsk
    ✅ SCENARIO ANALYSIS: What-if comparisons
    ✅ EXPORT: JSON/CSV result download
    ✅ CACHING: Prevent recalculation
    ✅ RATE LIMITING: API protection
    
    Endpoints:
    - POST /api/simulate - Main simulation
    - GET /api/orbit-animation/{id} - Animation data
    - GET /api/deflection-strategies - Strategy comparison
    - POST /api/compare-scenarios - Multiple scenarios
    - GET /api/export/{id} - Result download
    - GET /api/neo - NASA real-time data
    """,
    version="2.1.0",
    contact={"name": "Project Sentinel", "url": "https://github.com/your-repo"}
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- Rate Limiting Middleware ---
@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    """Rate limiting check"""
    client_ip = request.client.host
    
    if request.url.path in ["/health", "/", "/docs", "/openapi.json"]:
        return await call_next(request)
    
    if not rate_limiter.is_allowed(client_ip):
        logger.warning(f"Rate limit exceeded: {client_ip}")
        return JSONResponse(
            status_code=429,
            content={
                "status": "error",
                "message": "Rate limit exceeded. Maximum 30 requests per minute.",
                "retry_after": 60
            }
        )
    
    return await call_next(request)

# --- USGS Ground Density ---
async def fetch_geological_data(latitude: float, longitude: float) -> Tuple[str, float]:
    """USGS geological data simulation"""
    WATER_DENSITY = 1030.0 
    
    if (40.0 < latitude < 42.0 and -75.0 < longitude < -73.0):
        return "Atlantic Ocean", WATER_DENSITY
    elif (40.5 < latitude < 41.5 and 28.0 < longitude < 30.0):
        return "Marmara Sea", WATER_DENSITY
    elif abs(latitude) < 60 and (longitude < -150 or longitude > 140 or (longitude < -10 and longitude > -90)):
        return "Deep Ocean", WATER_DENSITY
    elif 25.0 < longitude < 45.0 and 35.0 < latitude < 45.0:
        await asyncio.sleep(0.05)
        return "Hard Rock (Anatolia)", 2850.0
    elif abs(latitude) < 55.0 and abs(longitude) < 10.0:
        return "Sedimentary Basin", 2200.0
    else:
        return "Default Continental Crust", 2700.0

# --- NASA NEO API ---
NASA_API_URL = "https://api.nasa.gov/neo/rest/v1/feed"
NASA_API_KEY = os.getenv("NASA_API_KEY", "DEMO_KEY")

async def get_nasa_neo_data() -> Dict[str, Any]:
    """NASA NEO API integration"""
    today = datetime.now().strftime('%Y-%m-%d')
    start_date = (datetime.now() - timedelta(days=7)).strftime('%Y-%m-%d')
    url = f"{NASA_API_URL}?start_date={start_date}&end_date={today}&api_key={NASA_API_KEY}"
    
    try:
        max_retries = 3
        for attempt in range(max_retries):
            try:
                async with httpx.AsyncClient(timeout=15.0) as client:
                    response = await client.get(url)
                    response.raise_for_status() 
                    data = response.json()
                
                dangerous_neos = []
                for date_key in data.get("near_earth_objects", {}):
                    for neo in data["near_earth_objects"][date_key]:
                        if neo.get("is_potentially_hazardous_asteroid", False):
                            close_approach = neo.get("close_approach_data", [{}])[0]
                            rel_velocity_km_s = float(
                                close_approach.get("relative_velocity", {}).get("kilometers_per_second", 0)
                            )
                            diam_data = neo.get("estimated_diameter", {}).get("meters", {})
                            
                            dangerous_neos.append({
                                "id": neo.get("id", "N/A"),
                                "name": neo.get("name", "Unknown"),
                                "estimated_diameter_meters": diam_data,
                                "close_approach_date": close_approach.get("close_approach_date", "N/A"),
                                "relative_velocity_km_s": rel_velocity_km_s,
                                "miss_distance_km": float(
                                    close_approach.get("miss_distance", {}).get("kilometers", 0)
                                ),
                                "nasa_jpl_url": neo.get("nasa_jpl_url", "")
                            })
                
                return {
                    "status": "success",
                    "count": len(dangerous_neos),
                    "asteroids": dangerous_neos,
                    "date_range": f"{start_date} to {today}"
                }
            
            except httpx.HTTPStatusError as e:
                if e.response.status_code == 429 and attempt < max_retries - 1:
                    wait_time = 2 ** attempt
                    logger.warning(f"NASA API rate limit. Waiting {wait_time}s...")
                    await asyncio.sleep(wait_time)
                    continue
                raise
    
    except Exception as e:
        logger.error(f"NASA API error: {e}")
        return {"status": "error", "error": str(e)}

def send_notification(notification: NotificationMessage) -> Dict[str, str]:
    """Notification sending"""
    logger.info("=" * 50)
    logger.info("NOTIFICATION SYSTEM")
    logger.info(f"Recipient: {notification.recipient}")
    logger.info(f"Message: {notification.message}")
    logger.info("=" * 50)
    return {
        "status": "success",
        "message": "Notification sent",
        "recipient": notification.recipient,
        "timestamp": datetime.now().isoformat()
    }

async def check_for_threats_periodically():
    """Periodic threat check (15 minutes)"""
    logger.info("Periodic check started")
    while True:
        try:
            neo_data = await get_nasa_neo_data()
            if neo_data.get("status") == "success" and neo_data.get("count", 0) > 0:
                logger.warning(f"⚠️ {neo_data['count']} dangerous asteroids detected!")
                for asteroid in neo_data["asteroids"]:
                    diam_max = asteroid["estimated_diameter_meters"].get("estimated_diameter_max", 0)
                    diam_min = asteroid["estimated_diameter_meters"].get("estimated_diameter_min", 0)
                    avg_diameter = (diam_max + diam_min) / 2 if diam_max and diam_min else 0
                    message = (
                        f"🚨 Asteroid: {asteroid['name']}\n"
                        f"Diameter: {avg_diameter:.1f} m\n"
                        f"Velocity: {asteroid['relative_velocity_km_s']:.2f} km/s\n"
                        f"Date: {asteroid['close_approach_date']}"
                    )
                    send_notification(NotificationMessage(recipient="Team Leader", message=message))
            else:
                logger.info("✓ No dangerous asteroids")
        except Exception as e:
            logger.error(f"Background error: {e}")
        await asyncio.sleep(900)

@app.on_event("startup")
async def startup_event():
    logger.info("=" * 60)
    logger.info("🚀 Impactor-2025 API v2.1 (NASA Challenge - Complete)")
    logger.info("=" * 60)
    logger.info("Features:")
    logger.info("  ✓ Orbit Simulation (Kepler Mechanics)")
    logger.info("  ✓ Deflection Strategies (4 Types)")
    logger.info("  ✓ Torino Scale Risk Scoring")
    logger.info("  ✓ Scenario Comparison")
    logger.info("  ✓ Export (JSON/CSV)")
    logger.info("  ✓ Caching (100 simulations)")
    logger.info("  ✓ Rate Limiting (30 req/min)")
    logger.info("=" * 60)
    asyncio.create_task(check_for_threats_periodically())

@app.on_event("shutdown")
async def shutdown_event():
    logger.info("System shutting down...")
    simulation_cache.clear()

# --- API Endpoints ---

@app.get("/")
def home():
    return {
        "status": "online",
        "service": "Impactor-2025 API v2.1 (Complete NASA Challenge)",
        "version": "2.1.0",
        "features": {
            "orbital_mechanics": "✓ Kepler orbit simulation",
            "deflection_strategies": "✓ 4 strategy comparison",
            "risk_assessment": "✓ Torino Scale (0-10)",
            "scenario_comparison": "✓ What-if analysis",
            "caching": "✓ 100 simulation cache",
            "rate_limiting": "✓ 30 requests/minute",
            "export": "✓ JSON/CSV download"
        },
        "endpoints": {
            "simulation": "/api/simulate",
            "orbit_animation": "/api/orbit-animation/{id}",
            "deflection": "/api/deflection-strategies",
            "scenarios": "/api/compare-scenarios",
            "export": "/api/export/{id}",
            "historical": "/api/historical-impacts",
            "neo": "/api/neo",
            "cache": "/api/cache/stats",
            "docs": "/docs"
        }
    }

@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "simulation_engine": "v2.0 loaded",
        "cache_size": len(simulation_cache.cache),
        "features": {
            "orbital_mechanics": True,
            "deflection_analysis": True,
            "risk_assessment": True,
            "caching": True,
            "rate_limiting": True
        }
    }

@app.post("/api/simulate")
async def handle_simulation(input_data: SimulationInput, request: Request) -> Dict[str, Any]:
    """
    Main simulation endpoint - Supports all NASA requirements
    Caching prevents recalculation of same parameters
    """
    logger.info("=" * 60)
    logger.info("NEW SIMULATION REQUEST")
    logger.info(f"Client: {request.client.host}")
    logger.info(f"Asteroid: {input_data.projectile_diameter}m, {input_data.impact_velocity} km/s")
    logger.info(f"Time: {input_data.time_to_impact_days} days")
    logger.info(f"Probability: {input_data.impact_probability*100:.1f}%")
    
    cache_key = get_cache_key(input_data.model_dump())
    cached_result = simulation_cache.get(cache_key)
    
    if cached_result:
        logger.info("✓ Returned from cache!")
        logger.info("=" * 60)
        cached_result["cache_info"] = {"cached": True, "timestamp": datetime.now().isoformat()}
        return cached_result
    
    try:
        target_surface, target_density = await fetch_geological_data(
            input_data.latitude, input_data.longitude
        )
        logger.info(f"✓ Ground: {target_surface} - {target_density} kg/m³")
        
        impact_velocity_ms = input_data.impact_velocity * 1000
        
        orbital_elements = None
        if input_data.orbital_elements:
            orbital_elements = OrbitalElements(
                semi_major_axis_km=input_data.orbital_elements.semi_major_axis_km,
                eccentricity=input_data.orbital_elements.eccentricity,
                inclination_deg=input_data.orbital_elements.inclination_deg,
                longitude_ascending_node_deg=input_data.orbital_elements.longitude_ascending_node_deg,
                argument_periapsis_deg=input_data.orbital_elements.argument_periapsis_deg,
                true_anomaly_deg=input_data.orbital_elements.true_anomaly_deg
            )
            logger.info("✓ Orbital elements prepared")
        
        results = run_full_simulation(
            projectile_diameter=input_data.projectile_diameter,
            projectile_density=input_data.projectile_density,
            impact_velocity=impact_velocity_ms,
            impact_angle=input_data.impact_angle,
            latitude=input_data.latitude,
            longitude=input_data.longitude,
            distance_from_impact=input_data.distance_from_impact,
            reduction_strategy=input_data.reduction_strategy,
            target_density=target_density,
            orbital_elements=orbital_elements,
            time_to_impact_days=input_data.time_to_impact_days,
            impact_probability=input_data.impact_probability,
            include_orbit_trajectory=input_data.include_orbit_trajectory,
            include_deflection_analysis=input_data.include_deflection_analysis
        )
        
        logger.info("✓ Simulation completed!")
        logger.info("=" * 60)
        
        response = {
            "status": "success",
            "timestamp": datetime.now().isoformat(),
            "simulation_id": cache_key,
            "input_parameters": input_data.model_dump(),
            "usgs_geological_data": {
                "surface_type": target_surface,
                "target_density_kg_m3": target_density
            },
            "simulation_results": results,
            "quick_summary": generate_quick_summary(results),
            "cache_info": {"cached": False, "cache_key": cache_key}
        }
        
        simulation_cache.set(cache_key, response)
        
        return response
        
    except Exception as e:
        logger.error(f"✗ Simulation error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Simulation error: {str(e)}")

@app.get("/api/orbit-animation/{asteroid_id}")
async def get_orbit_animation_data(
    asteroid_id: str,
    time_steps: int = Query(100, ge=10, le=500, description="Animation steps"),
    time_to_impact_days: float = Query(365, gt=0, description="Days until impact")
):
    """
    Returns asteroid orbit time series (for frontend animation)
    """
    try:
        orbital_elements = OrbitalElements(
            semi_major_axis_km=150000000,
            eccentricity=0.2,
            inclination_deg=15,
            longitude_ascending_node_deg=90,
            argument_periapsis_deg=45,
            true_anomaly_deg=0
        )
        
        trajectory = calculate_orbit_trajectory(
            orbital_elements, 
            time_steps=time_steps, 
            time_to_impact_days=time_to_impact_days
        )
        
        return {
            "status": "success",
            "asteroid_id": asteroid_id,
            "total_frames": len(trajectory),
            "time_to_impact_days": time_to_impact_days,
            "frame_rate_recommendation": "1 second per frame for 30 fps",
            "trajectory_data": trajectory,
            "usage_instructions": {
                "threejs": "Use each frame as THREE.Vector3(x, y, z)",
                "d3js": "Use x, y coordinates for 2D projection",
                "animation": "Render all frames sequentially"
            }
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/deflection-strategies")
async def get_deflection_strategies(
    asteroid_mass_kg: float = Query(..., gt=0, description="Mass (kg)"),
    velocity_ms: float = Query(..., gt=0, description="Velocity (m/s)"),
    time_until_impact_days: float = Query(..., gt=0, description="Time (days)"),
    asteroid_diameter_m: float = Query(..., gt=0, description="Diameter (m)")
):
    """Compare all deflection strategies"""
    try:
        strategies = compare_deflection_strategies(
            asteroid_mass_kg, velocity_ms, time_until_impact_days, asteroid_diameter_m
        )
        
        best = max(strategies.items(), key=lambda x: x[1].success_probability)
        
        feasible_strategies = [
            name for name, strat in strategies.items()
            if time_until_impact_days >= strat.minimum_warning_time_days
        ]
        
        return {
            "status": "success",
            "input": {
                "mass_kg": asteroid_mass_kg,
                "velocity_ms": velocity_ms,
                "time_days": time_until_impact_days,
                "diameter_m": asteroid_diameter_m
            },
            "all_strategies": {
                name: {
                    "strategy": s.strategy,
                    "delta_v_ms": f"{s.delta_v_ms:.6f} m/s",
                    "delta_v_cms": f"{s.delta_v_ms*100:.3f} cm/s",
                    "energy_joules": f"{s.energy_required_joules:.2e} J",
                    "mission_duration_days": s.mission_duration_days,
                    "mission_duration_years": f"{s.mission_duration_days/365:.1f} years",
                    "success_probability": f"{s.success_probability*100:.1f}%",
                    "minimum_warning_days": s.minimum_warning_time_days,
                    "minimum_warning_years": f"{s.minimum_warning_time_days/365:.1f} years",
                    "description": s.description,
                    "feasible": time_until_impact_days >= s.minimum_warning_time_days
                }
                for name, s in strategies.items()
            },
            "recommended": {
                "name": best[0],
                "reason": f"Highest success rate: {best[1].success_probability*100:.1f}%",
                "details": best[1].description
            },
            "feasible_strategies": feasible_strategies,
            "warning": (
                "⚠️ URGENT: Insufficient time for any strategy!" 
                if len(feasible_strategies) == 0
                else f"✓ {len(feasible_strategies)} strategies feasible"
            )
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/compare-scenarios")
async def compare_scenarios(scenarios: List[ScenarioInput]):
    """Compare multiple scenarios (What-if analysis)"""
    if len(scenarios) < 2:
        raise HTTPException(status_code=400, detail="Minimum 2 scenarios required")
    
    if len(scenarios) > 10:
        raise HTTPException(status_code=400, detail="Maximum 10 scenarios can be compared")
    
    try:
        logger.info(f"Scenario comparison started: {len(scenarios)} scenarios")
        
        scenario_params = []
        for scenario in scenarios:
            params = scenario.simulation_params.model_dump()
            params['name'] = scenario.name
            
            target_surface, target_density = await fetch_geological_data(
                params['latitude'], params['longitude']
            )
            params['target_density'] = target_density
            params['impact_velocity'] = params['impact_velocity'] * 1000
            
            if params.get('orbital_elements'):
                orbit_data = params['orbital_elements']
                params['orbital_elements'] = OrbitalElements(**orbit_data)
            
            scenario_params.append(params)
        
        comparison = compare_multiple_scenarios(scenario_params)
        
        logger.info(f"✓ {len(scenarios)} scenarios compared")
        
        return {
            "status": "success",
            "timestamp": datetime.now().isoformat(),
            "total_scenarios": len(scenarios),
            "comparison_results": comparison
        }
    except Exception as e:
        logger.error(f"Scenario comparison error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/export/{simulation_id}")
async def export_simulation(
    simulation_id: str,
    format: str = Query("json", regex="^(json|csv)$", description="Export format")
):
    """
    Download simulation results (JSON or CSV)
    FIX: Windows-compatible file path usage
    """
    try:
        cached_result = simulation_cache.get(simulation_id)
        
        if not cached_result:
            raise HTTPException(
                status_code=404,
                detail=f"Simulation ID not found: {simulation_id}. "
                       "Simulation results are cached for 1 hour."
            )
        
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"simulation_{simulation_id[:8]}_{timestamp}.{format}"
        
        temp_dir = tempfile.gettempdir()
        temp_file = os.path.join(temp_dir, filename)
        
        logger.info(f"Export file creating: {temp_file}")
        
        if format == "json":
            with open(temp_file, 'w', encoding='utf-8') as f:
                json.dump(cached_result, f, ensure_ascii=False, indent=2)
            
            return FileResponse(
                temp_file,
                media_type='application/json',
                filename=filename,
                headers={"Content-Disposition": f"attachment; filename={filename}"}
            )
        
        elif format == "csv":
            import csv
            import io
            
            output = io.StringIO()
            writer = csv.writer(output)
            
            writer.writerow(['Parameter', 'Value'])
            
            sim_results = cached_result.get('simulation_results', {})
            input_params = cached_result.get('input_parameters', {})
            
            writer.writerow(['=== INPUT PARAMETERS ===', ''])
            for key, value in input_params.items():
                writer.writerow([key, str(value)])
            
            writer.writerow(['', ''])
            writer.writerow(['=== RISK ASSESSMENT ===', ''])
            risk = sim_results.get('Risk_Assessment', {})
            for key, value in risk.items():
                writer.writerow([key, str(value)])
            
            with open(temp_file, 'w', encoding='utf-8', newline='') as f:
                f.write(output.getvalue())
            
            return FileResponse(
                temp_file,
                media_type='text/csv',
                filename=filename,
                headers={"Content-Disposition": f"attachment; filename={filename}"}
            )
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Export error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Export error: {str(e)}")

@app.get("/api/historical-impacts")
def get_historical_impacts():
    """List historical asteroid impact events"""
    return {
        "status": "success",
        "historical_events": HISTORICAL_IMPACTS,
        "count": len(HISTORICAL_IMPACTS),
        "usage": "You can compare these with your simulation results",
        "comparison_example": {
            "endpoint": "/api/simulate",
            "note": "Historical comparisons are automatically included in simulation results"
        }
    }

@app.get("/api/neo")
async def get_nasa_neo_data_endpoint():
    """Fetch potentially hazardous asteroids from NASA NEO API for last 7 days"""
    logger.info("Calling NASA NEO API...")
    result = await get_nasa_neo_data()
    
    if result.get("status") == "success":
        logger.info(f"✓ {result.get('count', 0)} asteroid data retrieved")
    else:
        logger.warning(f"✗ NASA API error: {result.get('error', 'Unknown')}")
    
    return result

@app.post("/api/notify")
def notification_endpoint(notification: NotificationMessage):
    """Notification sending (simulation mode)"""
    return send_notification(notification)

@app.get("/api/cache/stats")
def get_cache_stats():
    """Return cache statistics"""
    return {
        "status": "success",
        "cache_statistics": {
            "total_cached_simulations": len(simulation_cache.cache),
            "max_cache_size": simulation_cache.max_size,
            "cache_ttl_seconds": simulation_cache.ttl_seconds,
            "cache_ttl_hours": simulation_cache.ttl_seconds / 3600,
            "cache_usage_percent": (len(simulation_cache.cache) / simulation_cache.max_size) * 100
        },
        "actions": {
            "clear_cache": "DELETE /api/cache/clear (admin only)"
        }
    }

@app.delete("/api/cache/clear")
def clear_cache(admin_key: str = Query(..., description="Admin key")):
    """Clear cache (admin only)"""
    ADMIN_KEY = os.getenv("ADMIN_KEY", "nasa2025sentinel")
    
    if admin_key != ADMIN_KEY:
        raise HTTPException(status_code=403, detail="Unauthorized access")
    
    old_size = len(simulation_cache.cache)
    simulation_cache.clear()
    
    logger.info(f"Cache cleared: {old_size} simulations deleted")
    
    return {
        "status": "success",
        "message": "Cache successfully cleared",
        "cleared_simulations": old_size,
        "timestamp": datetime.now().isoformat()
    }

@app.get("/api/statistics")
def get_api_statistics():
    """API usage statistics"""
    return {
        "status": "success",
        "statistics": {
            "cache": {
                "cached_simulations": len(simulation_cache.cache),
                "max_size": simulation_cache.max_size,
                "usage_percent": f"{(len(simulation_cache.cache) / simulation_cache.max_size) * 100:.1f}%"
            },
            "rate_limiting": {
                "active_clients": len(rate_limiter.requests),
                "limit_per_minute": rate_limiter.limit
            },
            "features": {
                "orbital_mechanics": "Active",
                "deflection_strategies": "Active (4 types)",
                "risk_assessment": "Active (Torino Scale)",
                "historical_comparison": "Active (3 events)",
                "export": "Active (JSON/CSV)"
            }
        },
        "timestamp": datetime.now().isoformat()
    }

@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc):
    logger.error(f"HTTP Error {exc.status_code}: {exc.detail}")
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "status": "error",
            "error_code": exc.status_code,
            "message": exc.detail,
            "timestamp": datetime.now().isoformat()
        }
    )

@app.exception_handler(Exception)
async def general_exception_handler(request, exc):
    logger.error(f"Unexpected error: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "status": "error",
            "error_code": 500,
            "message": "Internal server error occurred",
            "detail": str(exc),
            "timestamp": datetime.now().isoformat()
        }
    )

if __name__ == "__main__":
    import uvicorn
    
    logger.info("Application starting manually...")
    logger.info("Recommended: Use 'uvicorn main:app --reload' command")
    
    uvicorn.run(
        "main:app", 
        host="0.0.0.0", 
        port=8000, 
        reload=True,
        log_level="info"
    )
