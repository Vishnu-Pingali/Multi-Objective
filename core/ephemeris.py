"""
ephemeris.py
High-precision planetary state vectors via NASA JPL Horizons REST API.
Falls back silently to analytical Keplerian propagation when JPL is unavailable.
"""
import os
import math
import pickle
import numpy as np
from datetime import datetime, timedelta
from typing import Tuple

try:
    import requests as _requests
    _REQUESTS_OK = True
except ImportError:
    _REQUESTS_OK = False

# JPL Horizons REST API endpoint (user-provided)
JPL_API_URL = "https://ssd.jpl.nasa.gov/api/horizons.api"

# Mappings from planet name to JPL Horizons command ID
HORIZONS_BODIES = {
    "Mercury": "199", "Venus": "299", "Earth": "399",
    "Mars":    "499", "Jupiter": "599", "Saturn": "699",
    "Uranus":  "799", "Neptune": "899", "Moon":   "301",
}

# ---------------------------------------------------------------------------
# Keplerian orbital elements (J2000 epoch)
# (a_AU, e, i_deg, Omega_deg, omega_deg, L0_deg, n_deg_day)
# ---------------------------------------------------------------------------
AU_KM  = 149597870.7
MU_SUN = 1.32712440018e11
J2000  = datetime(2000, 1, 1, 12, 0, 0)

KEPLERIAN_ELEMENTS = {
    "Mercury": (0.38710, 0.20563, 7.005,  48.331,  29.124, 252.251,  4.09234),
    "Venus":   (0.72333, 0.00677, 3.394,  76.680,  54.884, 181.979,  1.60214),
    "Earth":   (1.00000, 0.01671, 0.000, 348.739, 114.208, 100.465,  0.98561),
    "Mars":    (1.52366, 0.09341, 1.850,  49.558, 286.502, 355.453,  0.52405),
    "Jupiter": (5.20336, 0.04839, 1.303, 100.464, 273.867,  34.396,  0.08309),
    "Saturn":  (9.53707, 0.05415, 2.485, 113.665, 339.392,  49.954,  0.03346),
    "Uranus":  (19.1913, 0.04717, 0.772,  74.016,  97.777, 313.232,  0.01172),
    "Neptune": (30.0690, 0.00859, 1.770, 131.784, 272.846, 304.882,  0.00598),
    "Moon":    (0.00257, 0.05490, 5.145, 125.080, 318.150, 115.365, 13.17640),
}


def _keplerian_state(body_name: str, date: datetime) -> Tuple[np.ndarray, np.ndarray]:
    """Analytical heliocentric state via Keplerian propagation (offline-safe)."""
    a_au, e, i_deg, Omega_deg, omega_deg, L0_deg, n_deg_day = KEPLERIAN_ELEMENTS[body_name]

    dt_days = (date - J2000).total_seconds() / 86400.0
    i     = math.radians(i_deg)
    Omega = math.radians(Omega_deg)
    omega = math.radians(omega_deg)

    L = math.radians(L0_deg + n_deg_day * dt_days)
    M = (L - omega - Omega) % (2 * math.pi)

    # Kepler's equation (Newton-Raphson)
    E = M
    for _ in range(60):
        dE = (M - E + e * math.sin(E)) / (1.0 - e * math.cos(E))
        E += dE
        if abs(dE) < 1e-12:
            break

    nu = 2.0 * math.atan2(
        math.sqrt(1.0 + e) * math.sin(E / 2.0),
        math.sqrt(1.0 - e) * math.cos(E / 2.0)
    )

    r_km = a_au * AU_KM * (1.0 - e * math.cos(E))
    cos_O, sin_O = math.cos(Omega), math.sin(Omega)
    cos_o, sin_o = math.cos(omega), math.sin(omega)
    cos_i, sin_i = math.cos(i),     math.sin(i)
    cos_v, sin_v = math.cos(nu),    math.sin(nu)

    Px = cos_O * cos_o - sin_O * sin_o * cos_i
    Py = sin_O * cos_o + cos_O * sin_o * cos_i
    Pz = sin_i * sin_o
    Qx = -cos_O * sin_o - sin_O * cos_o * cos_i
    Qy = -sin_O * sin_o + cos_O * cos_o * cos_i
    Qz =  sin_i * cos_o

    r = np.array([
        r_km * (Px * cos_v + Qx * sin_v),
        r_km * (Py * cos_v + Qy * sin_v),
        r_km * (Pz * cos_v + Qz * sin_v),
    ])

    h  = math.sqrt(MU_SUN * a_au * AU_KM * (1.0 - e**2))
    vr = MU_SUN / h * e * sin_v
    vt = MU_SUN / h * (1.0 + e * cos_v)
    v = np.array([
        vr * (Px * cos_v + Qx * sin_v) + vt * (-Px * sin_v + Qx * cos_v),
        vr * (Py * cos_v + Qy * sin_v) + vt * (-Py * sin_v + Qy * cos_v),
        vr * (Pz * cos_v + Qz * sin_v) + vt * (-Pz * sin_v + Qz * cos_v),
    ])

    # Moon: geocentric → heliocentric
    if body_name == "Moon":
        r_earth, v_earth = _keplerian_state("Earth", date)
        r = r + r_earth
        v = v + v_earth

    return r, v


def _query_jpl_rest(body_id: str, date_str: str, end_date_str: str) -> Tuple[np.ndarray, np.ndarray]:
    """
    Query the JPL Horizons REST API directly.
    Raises RuntimeError if the query fails or data cannot be parsed.
    """
    params = {
        "format":      "json",
        "EPHEM_TYPE":  "VECTORS",
        "OBJ_DATA":    "NO",
        "VEC_TABLE":   "2",           # X,Y,Z,VX,VY,VZ
        "OUT_UNITS":   "AU-D",
        "REF_PLANE":   "ECLIPTIC",
        "REF_SYSTEM":  "ICRF",
        "VEC_CORR":    "NONE",
        "CSV_FORMAT":  "YES",
        "CENTER":      "@10",         # Sun
        "COMMAND":     f'"{body_id}"',
        "START_TIME":  f'"{date_str}"',
        "STOP_TIME":   f'"{end_date_str}"',
        "STEP_SIZE":   '"1d"',
    }

    resp = _requests.get(JPL_API_URL, params=params, timeout=5)
    resp.raise_for_status()

    data = resp.json()
    result_text = data.get("result", "")

    # Parse CSV block — look for $$SOE ... $$EOE
    in_data = False
    for line in result_text.splitlines():
        if "$$SOE" in line:
            in_data = True
            continue
        if "$$EOE" in line:
            break
        if in_data and line.strip():
            # Format: JDTDB, Cal, X, Y, Z, VX, VY, VZ
            parts = [p.strip() for p in line.split(",")]
            if len(parts) >= 8:
                x, y, z   = float(parts[2]), float(parts[3]), float(parts[4])
                vx,vy,vz  = float(parts[5]), float(parts[6]), float(parts[7])
                r = np.array([x, y, z])  * AU_KM
                v = np.array([vx, vy, vz]) * AU_KM / 86400.0
                return r, v

    raise RuntimeError("No valid data in JPL Horizons response")


class HorizonsEphemeris:
    """
    Fetches and caches planetary state vectors (position km, velocity km/s).
      1) Disk cache (instant)
      2) JPL Horizons REST API (direct, timeout=5 s)
      3) Analytical Keplerian fallback (always works offline)
    """

    def __init__(self, cache_dir: str = "cache"):
        self.cache_dir = cache_dir
        os.makedirs(self.cache_dir, exist_ok=True)
        self.cache_file = os.path.join(self.cache_dir, "horizons_cache.pkl")
        self._cache = self._load_cache()

    def _load_cache(self) -> dict:
        if os.path.exists(self.cache_file):
            try:
                with open(self.cache_file, "rb") as f:
                    return pickle.load(f)
            except Exception:
                return {}
        return {}

    def _save_cache(self):
        try:
            with open(self.cache_file, "wb") as f:
                pickle.dump(self._cache, f)
        except Exception:
            pass

    def get_state(self, body_name: str, date: datetime) -> Tuple[np.ndarray, np.ndarray]:
        """
        Return heliocentric (r, v) in km / km/s.
        Falls back to Keplerian silently — no error spam.
        """
        date_str  = date.strftime("%Y-%m-%d")
        cache_key = f"{body_name}_{date_str}"

        if cache_key in self._cache:
            return self._cache[cache_key]

        # --- Try JPL Horizons REST API ---
        if _REQUESTS_OK and body_name in HORIZONS_BODIES:
            body_id      = HORIZONS_BODIES[body_name]
            end_date_str = (date + timedelta(days=1)).strftime("%Y-%m-%d")
            try:
                r, v = _query_jpl_rest(body_id, date_str, end_date_str)
                self._cache[cache_key] = (r, v)
                self._save_cache()
                return r, v
            except Exception:
                pass   # Silently fall through to Keplerian

        # --- Keplerian fallback ---
        if body_name not in KEPLERIAN_ELEMENTS:
            raise ValueError(f"Unknown body: {body_name}")

        r, v = _keplerian_state(body_name, date)
        self._cache[cache_key] = (r, v)
        self._save_cache()
        return r, v
