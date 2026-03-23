"""
mission_scenarios.py
Predefined mission scenario library for SpaceNet Navigator.
"""

from typing import Dict, Any, List

SCENARIOS: List[Dict[str, Any]] = [
    {
        "name": "Earth → Mars (Opposition Class)",
        "launch_body": "Earth",
        "target_body": "Mars",
        "max_dv_kms": 6.0,
        "max_tof_days": 250,
        "description": (
            "Short opposition-class transfer to Mars. High ∆v but fast arrival. "
            "Suitable for crewed missions with limited stay time."
        ),
        "typical_dv_kms": 5.6,
        "typical_tof_days": 210,
        "flyby": False,
    },
    {
        "name": "Earth → Moon (Geo positions)",
        "launch_body": "Earth",
        "target_body": "Moon",
        "max_dv_kms": 4.0,
        "max_tof_days": 5,
        "description": (
            "Direct cis-lunar transfer. Apollo-style free-return trajectory option. "
            "Time of flight 3–4 days."
        ),
        "typical_dv_kms": 3.1,
        "typical_tof_days": 4,
        "flyby": False,
    }
]


def get_scenario(name: str) -> Dict[str, Any]:
    """Return a named scenario configuration."""
    for s in SCENARIOS:
        if s["name"] == name:
            return s
    raise ValueError(f"Unknown scenario: {name}")


def get_scenario_names() -> List[str]:
    """Return all scenario names."""
    return [s["name"] for s in SCENARIOS]


def get_scenarios_for_bodies(launch: str, target: str) -> List[Dict[str, Any]]:
    """Return scenarios matching given launch and target bodies."""
    return [
        s for s in SCENARIOS
        if s["launch_body"] == launch and s["target_body"] == target
    ]
