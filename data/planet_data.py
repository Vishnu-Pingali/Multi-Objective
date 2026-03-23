"""
planet_data.py
Orbital elements and physical data for solar system bodies.
All values approximate — suitable for trajectory planning studies.
"""

from typing import Dict, Any

# Gravitational parameter of the Sun (km^3/s^2)
MU_SUN = 1.32712440018e11
AU_KM  = 1.496e8  # 1 AU in km

PLANETS: Dict[str, Dict[str, Any]] = {
    "Mercury": {
        "mu_km3_s2": 2.2032e4,
        "radius_au": 0.387,
        "radius_km": 2439.7,
        "period_days": 87.97,
        "eccentricity": 0.206,
        "color": "#b5b5b5",
        "icon": "☿",
    },
    "Venus": {
        "mu_km3_s2": 3.2486e5,
        "radius_au": 0.723,
        "radius_km": 6051.8,
        "period_days": 224.70,
        "eccentricity": 0.007,
        "color": "#e8cda0",
        "icon": "♀",
    },
    "Earth": {
        "mu_km3_s2": 3.9860e5,
        "radius_au": 1.000,
        "radius_km": 6371.0,
        "period_days": 365.25,
        "eccentricity": 0.017,
        "color": "#4fa8d5",
        "icon": "🌍",
        "escape_velocity_kms": 11.186,
    },
    "Moon": {
        "mu_km3_s2": 4.9048e3,
        "radius_au": 0.00257,           # ~384,400 km from Earth; stored as Sun distance approx
        "radius_km": 1737.4,
        "period_days": 27.32,
        "eccentricity": 0.055,
        "color": "#cccccc",
        "icon": "🌙",
        "parent": "Earth",
    },
    "Mars": {
        "mu_km3_s2": 4.2828e4,
        "radius_au": 1.524,
        "radius_km": 3389.5,
        "period_days": 686.97,
        "eccentricity": 0.093,
        "color": "#c1440e",
        "icon": "♂",
    },
    "Jupiter": {
        "mu_km3_s2": 1.2669e8,
        "radius_au": 5.203,
        "radius_km": 69911.0,
        "period_days": 4332.59,
        "eccentricity": 0.049,
        "color": "#c88b3a",
        "icon": "♃",
    },
    "Saturn": {
        "mu_km3_s2": 3.7931e7,
        "radius_au": 9.537,
        "radius_km": 58232.0,
        "period_days": 10759.22,
        "eccentricity": 0.057,
        "color": "#e4d191",
        "icon": "♄",
    },
    "Uranus": {
        "mu_km3_s2": 5.7940e6,
        "radius_au": 19.191,
        "radius_km": 25362.0,
        "period_days": 30688.5,
        "eccentricity": 0.046,
        "color": "#7de8e8",
        "icon": "⛢",
    },
    "Neptune": {
        "mu_km3_s2": 6.8351e6,
        "radius_au": 30.069,
        "radius_km": 24622.0,
        "period_days": 60195.0,
        "eccentricity": 0.010,
        "color": "#4b70dd",
        "icon": "♆",
    },
}


def get_planet(name: str) -> Dict[str, Any]:
    """Return orbital data for a planet by name."""
    if name not in PLANETS:
        raise ValueError(f"Unknown body: {name}. Available: {list(PLANETS.keys())}")
    return PLANETS[name]


def get_planet_names() -> list:
    """Return list of all available planet/body names."""
    return list(PLANETS.keys())


def get_interplanetary_bodies() -> list:
    """Return bodies that can be used as origin/destination."""
    return ["Earth", "Mars", "Moon"]
