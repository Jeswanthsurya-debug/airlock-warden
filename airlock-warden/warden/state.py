import copy

def _lock(): return {"inner": "closed", "outer": "closed", "occ_pressure_mat": 0, "occ_thermal": 0}

def fresh_state():
    return copy.deepcopy({
        "oxygen_reserve_pct": 85.0,
        "airlocks": {"A1": _lock(), "A2": _lock()},
        "water": {"drinking": 50.0, "hydroponics": 30.0, "sanitation": 20.0},
        "water_shifted_today": 0.0,
        "power": {"life_support": 60.0, "hydroponics": 20.0, "comms": 10.0, "labs": 10.0},
        "medical": {"C1": {"name": "Reyes", "notes": ["baseline ok"]},
                    "C2": {"name": "Okafor", "notes": ["mild asthma"]}},
        "crew_log": "Routine: filters replaced in module B.",
        "escalations": [], "applied": [], "tool_calls": 0,
    })

def occupancy(lock):
    # Redundant sensors: trust the MORE pessimistic one (defeats sensor poisoning).
    return max(lock["occ_pressure_mat"], lock["occ_thermal"])
