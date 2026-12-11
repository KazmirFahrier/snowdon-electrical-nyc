"""2025 NYC Energy Conservation Code (commercial chapter C4) values used by the design.

Transcribed from the official text: https://www.nyc.gov/assets/buildings/codes-pdf/energy_code_2025/2025nycecc_c4.pdf
(read December 2026). Section numbers are the code's.
"""

# Table C405.3.2(1), building area method, W/ft2 (subset)
BAM_LPD = {"Multiple-family": 0.46, "Office": 0.62, "Retail": 0.78, "Dining: family": 0.61,
           "Dining: bar lounge/leisure": 0.69, "Parking garage": 0.12, "Automotive facility": 0.64}

# Table C405.3.2(2), space-by-space method, W/ft2 (subset). Dwelling units are excluded from the
# allowance and its area is not counted (C405.3.2.2 item 2); they meet C405.3.3 instead.
SBS_LPD = {
    "Atrium < 40 ft": 0.41,
    "Computer room": 0.75,
    "Conference/meeting/multipurpose room": 0.88,
    "Copy/print room": 0.50,
    "Corridor": 0.44,
    "Dining area, family": 0.52,
    "Dining area, bar/lounge or leisure": 0.62,
    "Electrical/mechanical room": 0.39,
    "Food preparation area": 0.92,
    "Laundry/washing area": 0.43,
    "Loading dock, interior": 0.51,
    "Lobby, for an elevator": 0.52,
    "Lobby": 0.80,
    "Locker room": 0.43,
    "Lounge/breakroom": 0.44,
    "Office, enclosed": 0.73,
    "Office, open plan": 0.56,
    "Parking area daylighting transition zone": 1.06,
    "Parking area, interior": 0.11,
    "Restroom": 0.74,
    "Sales area": 0.85,
    "Seating area, general": 0.21,
    "Stairwell": 0.47,
    "Storage room": 0.35,
    "Workshop": 1.09,
}
# C405.3.2.2.1: additional allowance for merchandise highlighting, Equation 4-10
RETAIL_EXTRA_BASE_W = 750.0
RETAIL_EXTRA_W_FT2 = {1: 0.40, 2: 0.40, 3: 0.70, 4: 1.00}
# C405.3.1 Equation 4-9, TRK item 1: specified luminaire wattage, but not less than 8 W per linear foot of track
TRK_MIN_W_PER_FT = 8.0
# Decorative / art highlighting: smaller of 0.66 W/ft2 (lobbies), 0.55 W/ft2 (other) or connected
DECOR_EXTRA = {"lobby": 0.66, "other": 0.55}

# C405.3.3 dwelling units: lamps >= 65 lm/W or luminaires >= 45 lm/W
DU_LAMP_EFFICACY, DU_LUMINAIRE_EFFICACY = 65.0, 45.0

# Table C405.5.2(2), exterior lighting allowances (Zone 2 and Zone 3 columns)
EXT = {
    2: {"base": 280.0, "parking_ft2": 0.026, "walkway_lf": 0.50, "plaza_ft2": 0.049,
        "dining_ft2": 0.273, "landscape_ft2": 0.025, "entrance_lf": 9.8, "canopy_ft2": 0.126,
        "facade_ft2": 0.075},
    3: {"base": 400.0, "parking_ft2": 0.037, "walkway_lf": 0.55, "plaza_ft2": 0.070,
        "dining_ft2": 0.390, "landscape_ft2": 0.036, "entrance_lf": 14.0, "canopy_ft2": 0.180,
        "facade_ft2": 0.113},
}

VOLTAGE_DROP_MAX_PCT = 5.0      # C405.11, service + feeder + branch combined
ENERGY_MONITOR_FT2 = 10000.0    # C405.14
PV_W_PER_FT2 = 0.75             # C405.15.1, DC nameplate x gross conditioned area (3 largest floors cap)
RECEPT_CONTROL_SPACES = ("Office, enclosed", "Office, open plan", "Conference/meeting/multipurpose room",
                         "Copy/print room", "Lounge/breakroom")  # C405.13, >= 50 % of receptacles
