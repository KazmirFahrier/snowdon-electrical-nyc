"""Code tables and sizing helpers, 2025 NYC Electrical Code (NFPA 70-2020 with NYC amendments).

Table numbers follow the 2020 NEC. Copper conductors, THHN/THWN-2 in raceway, 75 C terminations
(110.14(C)(1)), 30 C ambient, no more than three current-carrying conductors unless a function
says otherwise. Units: A, V, VA, ft.
"""
from math import sqrt

SQ3 = sqrt(3)
V_LL, V_LN = 208.0, 120.0

SIZES = ["14", "12", "10", "8", "6", "4", "3", "2", "1", "1/0", "2/0", "3/0", "4/0",
         "250", "300", "350", "400", "500", "600", "750"]
# Table 310.16, copper, 75 C column
AMP75 = dict(zip(SIZES, [20, 25, 35, 50, 65, 85, 100, 115, 130, 150, 175, 200, 230,
                         255, 285, 310, 335, 380, 420, 475]))
# 90 C column (used only for derating starting points, 310.15(B))
AMP90 = dict(zip(SIZES, [25, 30, 40, 55, 75, 95, 115, 130, 145, 170, 195, 225, 260,
                         290, 320, 350, 380, 430, 475, 535]))
# 240.4(D) small-conductor overcurrent limits
SMALL_OCPD = {"14": 15, "12": 20, "10": 30}
# Chapter 9 Table 8, area in circular mils
CMIL = dict(zip(SIZES, [4110, 6530, 10380, 16510, 26240, 41740, 52620, 66360, 83690,
                        105600, 133100, 167800, 211600, 250000, 300000, 350000, 400000,
                        500000, 600000, 750000]))
# Chapter 9 Table 9, copper, ohm per 1000 ft, AC resistance and reactance
R_PVC = dict(zip(SIZES, [3.1, 2.0, 1.2, 0.78, 0.49, 0.31, 0.25, 0.19, 0.15, 0.12, 0.10, 0.077,
                         0.062, 0.052, 0.044, 0.038, 0.033, 0.027, 0.023, 0.019]))
R_STEEL = dict(zip(SIZES, [3.1, 2.0, 1.2, 0.78, 0.49, 0.31, 0.25, 0.20, 0.16, 0.12, 0.10, 0.079,
                           0.063, 0.054, 0.045, 0.039, 0.035, 0.029, 0.025, 0.021]))
X_PVC = dict(zip(SIZES, [0.058, 0.054, 0.050, 0.052, 0.051, 0.048, 0.047, 0.045, 0.046, 0.044,
                         0.043, 0.042, 0.041, 0.041, 0.041, 0.040, 0.040, 0.039, 0.039, 0.038]))
X_STEEL = dict(zip(SIZES, [0.073, 0.068, 0.063, 0.065, 0.064, 0.060, 0.059, 0.057, 0.057, 0.055,
                           0.054, 0.052, 0.051, 0.052, 0.051, 0.050, 0.049, 0.048, 0.048, 0.048]))
# Chapter 9 Table 5, THHN/THWN-2 approximate area, in^2
AREA_THHN = dict(zip(SIZES, [0.0097, 0.0133, 0.0211, 0.0366, 0.0507, 0.0824, 0.0973, 0.1158,
                             0.1562, 0.1855, 0.2223, 0.2679, 0.3237, 0.3970, 0.4608, 0.5242,
                             0.5863, 0.7073, 0.8676, 1.0496]))
# Chapter 9 Table 4, 40 % fill (over two conductors), in^2
EMT40 = [("3/4", 0.213), ("1", 0.346), ("1-1/4", 0.598), ("1-1/2", 0.814), ("2", 1.342),
         ("2-1/2", 2.343), ("3", 3.538), ("3-1/2", 4.618), ("4", 5.901)]
PVC80_40 = [("3/4", 0.164), ("1", 0.275), ("1-1/4", 0.495), ("1-1/2", 0.684), ("2", 1.150),
            ("2-1/2", 1.647), ("3", 2.577), ("3-1/2", 3.475), ("4", 4.503)]
# Table 250.122, copper EGC by overcurrent device rating
EGC_TABLE = [(15, "14"), (20, "12"), (60, "10"), (100, "8"), (200, "6"), (300, "4"),
             (400, "3"), (500, "2"), (600, "1"), (800, "1/0"), (1000, "2/0"), (1200, "3/0"),
             (1600, "4/0"), (2000, "250"), (2500, "350"), (3000, "400"), (4000, "500")]
# Table 250.66, copper GEC by largest service conductor (equivalent area, kcmil)
GEC_TABLE = [(CMIL["2"], "8"), (CMIL["1/0"], "6"), (CMIL["3/0"], "4"), (350000, "2"),
             (600000, "1/0"), (1100000, "2/0"), (10 ** 9, "3/0")]
# 240.6(A) standard ratings
STD_OCPD = [15, 20, 25, 30, 35, 40, 45, 50, 60, 70, 80, 90, 100, 110, 125, 150, 175, 200,
            225, 250, 300, 350, 400, 450, 500, 600, 700, 800, 1000, 1200, 1600, 2000, 2500,
            3000, 4000]
# Table 430.250, 208 V three-phase full-load current (induction motors)
FLA_208_3PH = {0.5: 2.4, 0.75: 3.5, 1: 4.6, 1.5: 6.6, 2: 7.5, 3: 10.6, 5: 16.7, 7.5: 24.2,
               10: 30.8, 15: 46.2, 20: 59.4, 25: 74.8, 30: 88, 40: 114, 50: 143}
# Table 430.248, 115 V and 208 V single-phase
FLA_115_1PH = {1 / 6: 4.4, 0.25: 5.8, 1 / 3: 7.2, 0.5: 9.8, 0.75: 13.8, 1: 16}
FLA_208_1PH = {1 / 6: 2.4, 0.25: 3.2, 1 / 3: 4.0, 0.5: 5.4, 0.75: 7.6, 1: 8.8, 1.5: 11.0, 2: 13.2,
               3: 18.7, 5: 30.8}
# Eaton/Bussmann point-to-point "C" values, copper, three single conductors, 600 V
C_STEEL = {"14": 389, "12": 617, "10": 981, "8": 1557, "6": 2425, "4": 3806, "3": 4774,
           "2": 5907, "1": 7293, "1/0": 8925, "2/0": 10755, "3/0": 12844, "4/0": 15082,
           "250": 16483, "300": 18177, "350": 19704, "400": 20566, "500": 22185, "600": 22965,
           "750": 24137}
C_NONMAG = {"14": 389, "12": 617, "10": 982, "8": 1559, "6": 2430, "4": 3826, "3": 4811,
            "2": 6044, "1": 7493, "1/0": 9317, "2/0": 11424, "3/0": 13923, "4/0": 16673,
            "250": 18594, "300": 20868, "350": 22737, "400": 24297, "500": 26706, "600": 28033,
            "750": 29735}
# Table 220.84, multifamily optional method, demand factor by number of dwelling units
T220_84 = [(5, 0.45), (7, 0.44), (10, 0.43), (11, 0.42), (13, 0.41), (15, 0.40), (17, 0.39),
           (20, 0.38), (21, 0.37), (23, 0.36), (25, 0.35), (27, 0.34), (30, 0.33), (31, 0.32),
           (33, 0.31), (36, 0.30), (38, 0.29), (42, 0.28), (45, 0.27), (50, 0.26), (55, 0.25),
           (61, 0.24), (10 ** 6, 0.23)]
# Table 220.42, general lighting demand factors, dwelling units (standard method)
# first 3000 VA at 100 %, 3001-120000 at 35 %, remainder 25 %
# Table 220.56, commercial kitchen equipment demand factors by number of units
T220_56 = [(2, 1.00), (3, 0.90), (4, 0.80), (5, 0.70), (10 ** 6, 0.65)]
# Table 220.12 (2020 edition), general lighting loads by non-dwelling occupancy, VA/ft2. The 2020
# table values already include the 125 % continuous-load multiplier (table note), so they are not
# multiplied again. 220.12(B) (energy-code values with a monitoring system) is not used.
UNIT_LOAD = {"office": 1.3, "retail": 1.9, "restaurant": 1.5, "parking garage": 0.3}
# 220.14(J): dwelling-unit general lighting and receptacles, 3 VA/ft2
DWELLING_VA_FT2 = 3.0
# 220.52: small-appliance (2 circuits minimum) and laundry branch circuits, 1500 VA each
SMALL_APPL_VA, LAUNDRY_VA = 1500.0, 1500.0
# EVSE design allowance per space. Not a code value here: the NYC EC (NFPA 70-2020) takes an EVSE outlet at the
# equipment ampere rating (220.14(A) as amended, into feeders and services by 220.40). 7,200 VA is the NEC 2023 220.57
# value, which NYC has not adopted, used as a conservative allowance.
EVSE_DESIGN_VA = 7200.0
# 220.44 / Table 220.44: non-dwelling receptacle loads, first 10 kVA at 100 %, remainder 50 %
# Table 620.14: elevator feeder demand factors by number of elevators
T620_14 = {1: 1.00, 2: 0.95, 3: 0.90, 4: 0.85, 5: 0.82}
# 220.14(K): office receptacle load, the larger of the calculated load or 1 VA/ft2
OFFICE_RECEPT_VA_FT2 = 1.0


def next_size(sz):
    return SIZES[SIZES.index(sz) + 1]


def std_ocpd_at_least(a):
    return next(r for r in STD_OCPD if r >= a - 1e-9)


def std_ocpd_at_most(a):
    return max(r for r in STD_OCPD if r <= a + 1e-9)


def wire_for_ampacity(a, minimum="12", n_sets=1):
    for s in SIZES[SIZES.index(minimum):]:
        if AMP75[s] * n_sets >= a - 1e-9:
            return s
    raise ValueError(a)


def wire_for_ocpd(ocpd, minimum="12", n_sets=1):
    """Smallest conductor protected by the device: ampacity >= rating, or 240.4(B) next size up
    (device <= 800 A, ampacity not a standard rating)."""
    for s in SIZES[SIZES.index(minimum):]:
        amp = AMP75[s] * n_sets
        if s in SMALL_OCPD and ocpd > SMALL_OCPD[s]:
            continue
        if amp >= ocpd - 1e-9:
            return s
        if ocpd <= 800 and std_ocpd_at_least(amp) == ocpd and amp not in STD_OCPD:
            return s
    raise ValueError(ocpd)


def egc_for(ocpd):
    return next(s for r, s in EGC_TABLE if ocpd <= r)


def gec_for(phase_size, n_sets=1):
    area = CMIL[phase_size] * n_sets
    return next(s for lim, s in GEC_TABLE if area <= lim)


def egc_increased(base_egc, base_phase, new_phase):
    """250.122(B): increase the EGC in proportion to the phase-conductor area increase."""
    if new_phase == base_phase:
        return base_egc
    need = CMIL[base_egc] * CMIL[new_phase] / CMIL[base_phase]
    s = next(s for s in SIZES if CMIL[s] >= need - 1)
    if SIZES.index(s) > SIZES.index(new_phase):
        s = new_phase
    return s


def conduit_for(n_by_size, table=EMT40):
    area = sum(AREA_THHN[s] * n for s, n in n_by_size.items())
    for name, a in table:
        if a >= area:
            return name, area
    raise ValueError(area)


def vdrop_pct(amps, length_ft, size, v, three_phase, pf=0.9, steel=True, n_sets=1):
    """Chapter 9 Table 9 effective-Z method: Ze = R cos + X sin."""
    r = (R_STEEL if steel else R_PVC)[size]
    x = (X_STEEL if steel else X_PVC)[size]
    ze = r * pf + x * sqrt(max(0.0, 1 - pf * pf))
    k = SQ3 if three_phase else 2.0
    return k * amps * length_ft * ze / 1000.0 / n_sets / v * 100.0


def ptp_fault(i_start, length_ft, size, v, three_phase=True, n_sets=1, steel=True):
    """Bussmann point-to-point: f = 1.732 L I / (C n V) (3-ph); 2 L I / (C n V) (1-ph L-L)."""
    c = (C_STEEL if steel else C_NONMAG)[size]
    k = SQ3 if three_phase else 2.0
    f = k * length_ft * i_start / (c * n_sets * v)
    return i_start / (1 + f), f


def t220_84(n_units):
    return next(f for lim, f in T220_84 if n_units <= lim)


def t220_56(n):
    return next(f for lim, f in T220_56 if n <= lim)
