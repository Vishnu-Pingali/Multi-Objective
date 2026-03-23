"""
orbital_mechanics.py
Core physics engine for SpaceNet Navigator.
Implements Lambert solver, Hohmann transfer, and planetary position utilities.
"""

import numpy as np
from typing import Tuple, Dict


# Gravitational parameter of the Sun (km^3/s^2)
MU_SUN = 1.32712440018e11
AU_KM  = 1.496e8          # 1 AU in km


def hohmann_transfer(r1_km: float, r2_km: float, mu: float = MU_SUN) -> Dict:
    """
    Compute delta-v budget for a Hohmann transfer between two circular orbits.

    Args:
        r1_km: Radius of departure orbit (km)
        r2_km: Radius of arrival orbit (km)
        mu:    Gravitational parameter (km^3/s^2)

    Returns:
        dict with dv1, dv2, dv_total (km/s), tof_days
    """
    v1    = np.sqrt(mu / r1_km)                    # circular velocity at r1
    v2    = np.sqrt(mu / r2_km)                    # circular velocity at r2
    a_t   = (r1_km + r2_km) / 2.0                 # semi-major axis of transfer ellipse
    vt1   = np.sqrt(mu * (2.0 / r1_km - 1.0 / a_t))
    vt2   = np.sqrt(mu * (2.0 / r2_km - 1.0 / a_t))
    dv1   = abs(vt1 - v1)
    dv2   = abs(v2  - vt2)
    tof_s = np.pi * np.sqrt(a_t**3 / mu)          # half-period of transfer ellipse

    return {
        "dv1_kms":      round(dv1, 4),
        "dv2_kms":      round(dv2, 4),
        "dv_total_kms": round(dv1 + dv2, 4),
        "tof_days":     round(tof_s / 86400.0, 1),
        "a_transfer_km": round(a_t, 0),
    }


def lambert_solver(
    r1: np.ndarray,
    r2: np.ndarray,
    tof_days: float,
    mu: float = MU_SUN,
    prograde: bool = True,
    iterations: int = 50,
) -> Tuple[np.ndarray, np.ndarray, bool]:
    """
    Simplified universal-variable Lambert solver (Bate-Mueller-White formulation).

    Args:
        r1, r2     : Position vectors (km, 3-element arrays)
        tof_days   : Time of flight (days)
        mu         : Gravitational parameter
        prograde   : Transfer direction
        iterations : Max Newton iterations

    Returns:
        (v1, v2, converged) velocity vectors in km/s
    """
    tof = tof_days * 86400.0
    r1n = np.linalg.norm(r1)
    r2n = np.linalg.norm(r2)

    cos_dnu = np.dot(r1, r2) / (r1n * r2n)
    cos_dnu = np.clip(cos_dnu, -1.0, 1.0)

    cross = np.cross(r1, r2)
    if prograde:
        dm = 1.0 if cross[2] >= 0 else -1.0
    else:
        dm = -1.0 if cross[2] >= 0 else 1.0

    sin_dnu = dm * np.sqrt(1.0 - cos_dnu**2)
    A = sin_dnu * np.sqrt(r1n * r2n / (1.0 - cos_dnu))

    if abs(A) < 1e-9:
        # Degenerate / 180-degree transfer: fall back to Hohmann estimate
        v1 = np.array([0.0, np.sqrt(mu / r1n), 0.0])
        v2 = np.array([0.0, np.sqrt(mu / r2n), 0.0])
        return v1, v2, False

    # Stumpff functions via series expansion
    def stumpff_c(z):
        if z > 1e-6:
            return (1.0 - np.cos(np.sqrt(z))) / z
        elif z < -1e-6:
            sqn = np.sqrt(-z)
            if sqn > 300:          # overflow guard
                return 0.5
            return (np.cosh(sqn) - 1.0) / (-z)
        return 0.5

    def stumpff_s(z):
        if z > 1e-6:
            sqz = np.sqrt(z)
            return (sqz - np.sin(sqz)) / (sqz**3)
        elif z < -1e-6:
            sq = np.sqrt(-z)
            if sq > 300:           # overflow guard
                return 1.0 / 6.0
            return (np.sinh(sq) - sq) / (sq**3)
        return 1.0 / 6.0

    def F(z):
        c = stumpff_c(z)
        s = stumpff_s(z)
        y = r1n + r2n + A * (z * s - 1.0) / np.sqrt(c) if c > 1e-12 else r1n + r2n
        if y < 0:
            return None
        x = np.sqrt(y / c) if c > 1e-12 else np.sqrt(y)
        return x**3 * s + A * np.sqrt(y) - np.sqrt(mu) * tof

    def dF(z):
        c = stumpff_c(z)
        s = stumpff_s(z)
        y = r1n + r2n + A * (z * s - 1.0) / np.sqrt(c) if c > 1e-12 else r1n + r2n
        if y <= 0:
            return 1e-9
        x = np.sqrt(y / c) if c > 1e-12 else np.sqrt(y)
        if abs(z) > 1e-6:
            dc = (0.5 / z) * (stumpff_c(z) - 3.0 * stumpff_s(z))
            ds = (0.5 / z) * (stumpff_c(z) - 2.0 * stumpff_s(z))
        else:
            dc = -1.0 / 12.0
            ds = -1.0 / 20.0
        dy = A * (3.0 * s * dc - dc * s + c * ds) / (2.0 * c + 1e-30) if c > 1e-12 else 0
        return (x**2 * (dc - 3.0 * s * dy / (2.0 * y)) + A / 8.0 * (3.0 * s * dy / np.sqrt(y) + A / x))

    # Newton–Raphson iteration
    z = 0.0
    converged = False
    for i in range(iterations):
        fz = F(z)
        if fz is None or np.isnan(fz):
            z += 0.1
            continue
        dfz = dF(z)
        if np.isnan(dfz) or abs(dfz) < 1e-30:
            dz = 0.1
        else:
            dz = fz / dfz
            
        # Prevent wild jumps that cause overflow
        dz = np.clip(dz, -5.0, 5.0)
        z -= dz
        if abs(dz) < 1e-5:
            converged = True
            break

    if not converged or np.isnan(z):
        # Fallback to Hohmann-like tangential burn if Lambert diverges for this geometry
        v1 = np.array([0.0, np.sqrt(mu / r1n), 0.0])
        v2 = np.array([0.0, np.sqrt(mu / r2n), 0.0])
        return v1, v2, False

    c = stumpff_c(z)
    s = stumpff_s(z)
    y = r1n + r2n + A * (z * s - 1.0) / (np.sqrt(c) + 1e-30)
    y = max(y, 1e-3)
    x = np.sqrt(y / (c + 1e-30))

    f   =  1.0 - y / r1n
    g   =  A   * np.sqrt(y / mu)
    gd  =  1.0 - y / r2n

    # Guard against divide by zero or NaN propagation
    if abs(g) < 1e-9 or np.isnan(g) or np.isnan(f) or np.isnan(gd):
        v1 = np.array([0.0, np.sqrt(mu / r1n), 0.0])
        v2 = np.array([0.0, np.sqrt(mu / r2n), 0.0])
        return v1, v2, False

    v1 = (r2 - f * r1) / g
    v2 = (gd * r2 - r1) / g

    return v1, v2, converged


def planet_circular_position(radius_au: float, angle_deg: float) -> np.ndarray:
    """
    Return position vector (km) for a planet on a circular orbit.

    Args:
        radius_au : Orbital radius in AU
        angle_deg : Current orbital angle in degrees (0 = x-axis)
    """
    r_km = radius_au * AU_KM
    theta = np.radians(angle_deg)
    return np.array([r_km * np.cos(theta), r_km * np.sin(theta), 0.0])


def compute_launch_c3(dv_kms: float, v_escape_kms: float = 11.186) -> float:
    """
    Compute launch energy C3 (km^2/s^2) from departure ∆v and escape velocity.
    """
    v_inf = max(dv_kms - v_escape_kms, 0.0)
    return round(v_inf**2, 3)


def orbital_period_days(radius_au: float, mu: float = MU_SUN) -> float:
    """Orbital period in days for a circular orbit."""
    r_km = radius_au * AU_KM
    T_s  = 2 * np.pi * np.sqrt(r_km**3 / mu)
    return T_s / 86400.0
