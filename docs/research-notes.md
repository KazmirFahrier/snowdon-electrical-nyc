# Research notes (sources read for the design basis)

Working notes with what each source says and where it is used. Quotes are paraphrased; page and line
references are to the documents as opened in December 2026.

## Con Edison, Specifications for Electric Installations ("Blue Book"), 2026 edition, revised May 2026

Source: https://www.coned.com/-/media/files/coned/documents/small-medium-large-businesses/electricbluebook.pdf

- Standard service: three-phase 4-wire 120/208 V; single-phase 120 V; single-phase 3-wire 120/208 V (two
  phases and the neutral). 265/460 V may be designated by Con Edison when the load warrants it, with the
  customer's concurrence. (Section I.Q, p. 28) → design criterion: 120/208 V 3-phase 4-wire service;
  dwelling units fed 120/208 V single-phase 3-wire.
- Available short-circuit current: Con Edison determines it on written request, at the point of service
  termination; service equipment must interrupt "at values specified by the company". (p. 39) → the
  design uses an assumed value, stated on E-501 and in CALC-01.
- Con Edison EO-2080 (120/208 V network installations): network buses are designed for a solid
  three-phase fault of 200,000 A rms symmetrical. https://www.coned.com/-/media/files/coned/documents/es/specs/eo-2080.pdf
  → assumed available fault current at the service: 200 kA (worst case, network area).
- Meters in a multiple dwelling or commercial building: in a public or common area, preferably basement or
  cellar. (Section on meter location, p. 44)
- Fire alarm metering where tenants are individually metered: a separate meter ahead of the main service
  switch feeding the fire alarm exclusively; socket meter pan on the line side of the main switch, marked
  "FIRE ALARM" in red. (p. 44) → E-501 shows the fire alarm tap ahead of the main.
- CT metering for 4-wire loads with conductors larger than 4/0 Cu (Type T); CT cabinet within 10 ft of
  the meter. (Section F, p. 42)

## NYC Local Law 154 of 2021 (building electrification)

Source: https://www.nyc.gov/site/buildings/codes/ll154-building-electrification.page

- New buildings under seven stories: compliance from January 1, 2024 (by filing date of the initial
  application); seven stories and taller from July 2, 2027. Prohibits on-site combustion of fuels emitting
  more than 25 kg CO2/MMBtu (space heating, hot water, cooking ranges, clothes dryers).
  → the design assumes an all-electric building (heat pumps, heat-pump water heaters, electric ranges and
  dryers in the units). Exemptions to be checked in the FAQ before the restaurant load is fixed.

## NYC Local Law 55 of 2024 (Building Code 406.4.10, EV supply equipment in parking garages)

Source: https://intro.nyc/local-laws/2024-55 (law text PDF)

- New parking garage: at least 20 % of spaces equipped with Level 2 charging stations; at least 60 % of
  spaces capable of supporting EVSE. One DC fast charger counts as 10 Level 2 stations, for no more than
  50 % of the required Level 2 stations. The capacity may be coupled with an EV load management system to
  serve more spaces at lower amperage above 40 % of spaces. Work per the NYC Electrical Code and
  Mechanical Code (ventilation).
- "Level 2 charging station": an EVSE with a minimum charging capacity established by DOB rule (value to
  confirm; the design uses 40 A circuits, 32 A continuous, 6.7 kVA at 208 V, as the station rating).
- Exceptions: temporary garages (3 years or less); 100 % affordable multiple dwellings (waiver); city and
  NYCHA property; technical infeasibility (vertical parking and similar) on the owner's evidence. None
  applies to this building (market-rate assumption).
- Takes effect with the local law adopting the 2025 NYC Electrical Code (Intro 436 of 2024).
  → 20-space garage: 4 Level 2 stations, 12 EV-capable spaces (raceway, panel space and capacity).

## NYC DOB How-to Guide: Lighting and Electrical Power, 2025 NYCECC (supporting documentation)

Source: https://www.nyc.gov/assets/buildings/pdf/le_power25.pdf

- Dwelling units (also inside commercial buildings): 100 % of permanently installed luminaires high
  efficacy (lamp >= 65 lm/W or luminaire >= 45 lm/W); schedules must show efficacy; dimming required for
  permanently installed lighting. (R404.1 / C405.3.3, C405.2.3)
- Each dwelling unit in a Group R-2 building: separate electric meter (R404.5 / C405.6); each covered
  tenant space in a new building: separate meter or submeter (C405.6.2, with Admin Code 28-311.2 cited for
  definitions); meter locations on plans.
- Interior LPD: building area method or space-by-space method, not combined (C405.3.2); COMcheck report
  or a manual calculation showing fixture schedule, TCLP, allowance and compliance. Emergency lighting,
  signage and display lighting are outside TCLP.
  → in the code text (C405.3.1) only display windows enclosed by ceiling-height partitions are exempt, so the
  retail display track is counted in the TCLP (Equation 4-9, TRK) and earns the additional allowance of
  C405.3.2.2.1.
- Occupant sensors (C405.2.1): enclosed offices, open offices, restrooms, storage, corridors, stairs,
  break rooms, spaces <= 300 ft2; auto-off within 15 min; manual-on or <= 50 % auto-on (full auto-on only in
  open offices, public corridors, stairways, restrooms, lobbies). Open offices >= 300 ft2: zones <= 600 ft2,
  unoccupied zones off or <= 20 %. Egress lighting: reduce 50 % after 15 min unoccupied (Building Code
  emergency lighting exempt).
- Time-switch controls where occupant sensors are not used (C405.2.2): 7-day, holiday, 2 h override per
  <= 5,000 ft2.
- Dimming (C405.2.3): offices, lobbies, dining areas, break rooms, dwelling units, and spaces without
  occupant sensors; down to <= 10 %.
- Daylight-responsive controls (C405.2.4): primary sidelit zones > 75 W, combined sidelit > 150 W, toplit
  > 75 W; zone boundaries and separate circuiting shown on plans.
- Display/accent lighting: dedicated control (C405.2.5).
- Parking garage (C405.2.9): occupant sensors + time switch; reduce >= 30 % within 15 min in zones <= 3,600 ft2;
  garage entrances reduced 50 % sunset to sunrise; within 20 ft of perimeter openings reduce 50 % in daylight.
- Exterior (C405.5, 1 RCNY 5000-01(g)(3)(ii)): allowance = base site allowance + area allowances for the
  lighting zone. Zone 2: R districts, R with C overlays, MX; Zone 3: M and C districts (not C5/C6);
  Zone 4: C5, C6. Controls (C405.2.7): daylight shutoff, facade/landscape off 1 h after closing, 50 % setback
  midnight-6 am, 7-day time switch.
- Functional testing (C408.3.1, with the occupant-sensor, time-switch and daylight tests in C408.3.1.1 to
  C408.3.1.3): an approved agency certifies the lighting controls; documents to the owner within 90 days of the
  certificate of occupancy (C408.3.2). The guide cites C408.2.3, which in the code text is functional testing of
  mechanical, renewable energy and service water-heating systems.
- Voltage drop (C405.11): feeders and branch circuits combined <= 5 %. The guide's summary excepts emergency
  circuits, but the code text has no exception, so the LP-EM branch circuits are checked too (CALC-01, Branch VD).
- Automatic receptacle control (ASHRAE 8.4.2 path): >= 50 % of receptacles in private offices, conference
  rooms, classrooms; >= 25 % of modular furniture branch circuits.
- Energy monitoring (C405.14): new buildings >= 10,000 ft2 gross conditioned: meters/submeters for HVAC,
  interior lighting, exterior lighting, plug loads, process, building operations, service water heating, EV
  charging; 36 months of data, graphical reporting; show meters, risers and DAS architecture on drawings.
- Elevator cabs (C405.10.1): >= 35 lm/W, fans <= 0.33 W/cfm, de-energize after 15 min idle.
- Renewable energy (C405.15): new buildings >= 5,000 ft2 gross conditioned: on-site renewable capacity
  >= 0.75 W/ft2 of gross conditioned floor area, or qualified off-site procurement.
  → C405.15.1 exception 2 applies (green roof and occupied terraces cover 86.8 % of the roof), so the building
  complies by off-site procurement under C405.15.2 (Equation 4-11: 322,505 kWh), net of a voluntary 10.32 kW DC
  array on the upper roofs with its interconnection on the one-line (E-501).
