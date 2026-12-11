# Starship V4 with clamshell cargo-bay doors (Blender 4.2)

A SpaceX Starship V4 ship (upper stage) whose nose opens on two clamshell cargo-bay doors, plus a 12 s
test animation of the ship in orbit with the doors opening and closing. Inspired by the "Starship Combine
Config" concept art by @NosuSuishinV2 (shared by @Justin_Case2112 on X). It's our own procedural model,
not a copy of anyone's mesh.

Output file: `/workspace/blender-files/starship-v4-cargo-doors.blend` (packed, compressed; there are no image textures).

## Build

```bash
B=/home/box/apps/blender-4.2.3-linux-x64/blender
F=/workspace/blender-files/starship-v4-cargo-doors.blend
$B -b --factory-startup -P src/build_ssv4_doors.py -- /tmp/stage1.blend   # stage 1: ship, doors, two space scenes (~3 s)
$B -b /tmp/stage1.blend -P src/add_hollow_sat.py -- /tmp/stage2.blend     # stage 2: hollow variant, Large_Satellite, SatDeploy scenes (~2 s)
$B -b /tmp/stage2.blend -P src/add_starlab_variant.py -- $F /workspace/projects/starlab-asset/blend/starlab-asset.blend   # stage 3: Starlab carrier + deploy scenes (~2 s)
$B -b $F -P src/check_starlab_clearance.py -- 3               # Starlab carrier door sweep, bay fit, whole deploy animation
$B -b $F -P src/check_clearance.py -- 60 110                  # full-variant door sweep, 61 steps at 110 deg
$B -b $F -P src/check_sat_clearance.py -- 3                   # hollow door sweep + satellite/doors/ship checks over the deploy animation
$B -b $F -P src/preview_satdeploy.py -- previews 32 cpu       # 6 low-sample stills of the satellite scenes
$B -b $F -P src/preview_stills.py -- previews 32 cpu          # 4 low-sample preview stills
$B -b $F -P src/debug_views.py -- debug 1 0,35 58 26          # Workbench close-ups of the nose
```

| File | What |
|---|---|
| `src/starship_asset.py` | Parametric V3/V4 Starship builder, copied unchanged from the `starship-asset` project |
| `src/ssv4_doors_lib.py` | Hull with the bay opening, doors, hinges, rig and drivers, payload bay, crew windows |
| `src/build_ssv4_doors.py` | Builds the asset collection, the two space scenes, the asset preview, then saves |
| `src/check_clearance.py` | Sweeps `doors_open` 0 to 1 and tests every door triangle against every other mesh (BVH overlap) |
| `src/preview_stills.py` | Low-sample Cycles stills from the test cameras |
| `src/debug_views.py` | Workbench close-ups for checking geometry |
| `src/ssv4_space.py` | Shared star-field world, Earth limb, orbit camera and house render settings (used by both stages) |
| `src/large_satellite.py` | The `Large_Satellite` builder, its materials, the usable-envelope check and the fill solver |
| `src/add_hollow_sat.py` | Stage 2: hollow-bay variant, satellite, SatDeploy scenes, asset marks and thumbnails |
| `src/check_sat_clearance.py` | Hollow door sweep plus satellite-vs-ship and satellite-vs-doors tests over every few frames |
| `src/preview_satdeploy.py` | Low-sample stills for the SatDeploy scenes |
| `src/ssv4_starlab_lib.py` | Stage 3 ship: SatDeploy nose-bay copy (V4 + 7.2 m payload section), wide ogive doors, flaps on doors, latches |
| `src/sl_launch.py` | Appends the Starlab asset, makes the `Starlab_Launch` linked copy, launch configuration, `arm_deploy` |
| `src/add_starlab_variant.py` | Stage 3: Starlab carrier, launch copy, StarlabDeploy scenes, markers, asset mark, thumbnail |
| `src/check_starlab_clearance.py` | Door sweep, bay fit (>= 0.15 m) and the whole Starlab deploy animation |
| `src/check_starlab_framing.py` | Screen-space framing of the ship and station at key frames (no rendering) |
| `src/preview_starlab_deploy.py` | Low-sample stills for the StarlabDeploy scenes |

## Animating the doors

Everything is driven by one controller empty, **`SS_V4_Rig`** (the circle at the ship's base).

| Custom property | Range | What it does |
|---|---|---|
| `doors_open` | 0 to 1 | 0 = sealed flush, 1 = fully open. **Keyframe this one.** |
| `open_angle_deg` | 0 to 115 (soft 90 to 110), default 105 | Door angle at `doors_open = 1` |

- In the N panel > Item > Properties (or Object Properties > Custom Properties), hover `doors_open` and press I to keyframe.
- The hinge drivers apply `smoothstep`, so linear keys on `doors_open` already ease in and out. Bezier keys ease twice, which is softer still.
- The drivers are simple expressions (`±radians(a)*smoothstep(0.0, 1.0, o)`), so they run without "Auto Run Python Scripts".
- Both properties are library-overridable, so a **linked** copy can still be animated after Object > Library Override > Make.
- Move, rotate or scale the whole ship by transforming `SS_V4_Rig`. Don't move the hinge or door objects by hand.

Hierarchy: `SS_V4_Rig` > `SSV4_Root` > `SSV4_Hinge_{L,R}_Mount` (fixed, on the hinge line) > `SSV4_Hinge_{L,R}`
(the driver spins its local Z, which is the hinge axis) > `SSV4_CargoDoor_{L,R}`.

## What's in the .blend

- **`Starship_V4_Doors`** collection (87 objects), marked as an asset with a preview and tags. It appends cleanly: base at Z = 0, tiles face -Y, doors on the leeward +Y side.
  - The hull keeps a leeward opening from z 50.8 to 67.4 m (opening half-angle 56.25°) and carries black tiles on the windward half.
  - Parts: 2 forward and 2 aft flaps, chines, raceways, aft skirt with 3 sea-level Raptors and 6 RVacs, and 8 crew windows below the doors.
  - Two door shells, each 7 cm thick with 8 inner frames and edge stiffeners. Their outer faces are flush with the hull, with 1.5–5 cm seam gaps.
  - The payload bay: liner with ring frames, floor, ceiling, and dark jambs along the hinge edges. In the middle is the central **cargo bar** with a front ladder, 5 black rack shelves with collars, cargo boxes in three finishes with straps and posts, and bay lights (1 area, 6 points; dark when shut).
- **`SSV4_Doors_Space_16x9`** (1920x1080) and **`SSV4_Doors_Space_9x16_Portrait`** (1080x1920): frames 1–360 at 30 fps (12 s).
  - Doors (keys on `doors_open` only, action `SSV4_Test_DoorsOpen`):

    | Frames | Time | Doors |
    |---|---|---|
    | 1–60 | 0–2 s | shut |
    | 60–150 | 2–5 s | opening |
    | 150–240 | 5–8 s | open |
    | 240–330 | 8–11 s | closing |
    | 330–360 | 11–12 s | shut |

  - The scenes have a star-field world (stars are visible only to the camera; the steel reflects a dim space-over-Earth gradient), a Sun key light, a blue earthshine fill, and an Earth limb with clouds and an atmosphere rim.
  - Each camera makes a slow orbit and dolly. The ship itself is not animated, so the asset stays clean.
  - Render settings: Cycles on the GPU, 160 adaptive samples, OpenImageDenoise, AgX Medium High Contrast. Output is H.264 MP4 to `//renders/`.
- Note: the test keys live on `SS_V4_Rig`. After appending the asset into a new scene, clear them if you don't want them: select the rig, then Object > Animation > Clear Keyframes, or unlink the action.

## Hollow-bay variant, `Large_Satellite` and the deploy scenes (stage 2)

### `Starship_V4_Doors_Hollow` (asset collection, 55 objects)
The same ship and doors with a clean empty bay: liner (the back wall), floor and ceiling bulkheads, the hinge-edge jambs and a few
flush seam strips on the back wall. No decks, racks, cargo, cargo bar or bay lights. Its rig is **`SS_V4_Rig_Hollow`** with the same
`doors_open` and `open_angle_deg` properties and the same drivers.

Why a second collection and not a toggle on the first one: it appends in one step, with no drivers or custom properties
to hunt for, and each variant keeps its own rig and animation. A property toggle would have meant hiding about 30
interior objects through drivers, and hidden objects still show up in the outliner and in clearance tests. The cost is small:
48 of the 55 meshes (hull, flaps, engines, doors, liner, floor, ceiling, jambs) are **the same mesh datablocks** as in `Starship_V4_Doors`, so the file only
stores the geometry once.

### `Large_Satellite` (asset collection, 21 objects, root empty `Large_Satellite_Root`)
A foil-wrapped comsat built to ride in the hollow bay: payload adapter with separation ring and clamp-band lugs, a 16-sided bus in three modules
(gold foil, silver foil with radiators, amber Kapton), four folded solar-array stacks (5 panels each, hold-down straps and hinge brackets), four radiator panels,
six stowed dishes, thruster pods and star trackers. Everything is procedural; the foil is a shader (crumpled facets), not geometry.
Base plane at the root, +Z along the axis, 16.3 m tall, 6.3 m across at its widest.

**"Usable volume".** The bay is a cone-like cavity (liner radius 4.05 m at the bottom, 1.10 m at the top, 16.6 m tall; 548 m³).
The hinge-edge jambs are radial walls on each side of the opening, so the widest round section that can still slide out along +Y has radius
`bay_r(z) * sin(56.25 deg) - 0.15 m` (3.22 m at the bottom, 2.69 m at mid height, 0.81 m at the top). The volume inside that envelope, with 15 cm
clear all round, is the **usable volume: 335.3 m³**. The satellite was solved (`solve_kc`) to fill **90.0%** of it: 301.7 m³, which is 55% of the full liner cavity.
Every vertex is checked to stay inside the envelope (smallest margin 7 mm). Volumes are summed from the closed solids; array panel gaps count as empty.

### Scenes `SSV4_SatDeploy_16x9` (1920x1080) and `SSV4_SatDeploy_9x16_Portrait` (1080x1920)
Hollow ship plus satellite, same stars, Sun, earthshine and Earth limb as before, 570 frames at 30 fps (19 s), same render settings.
Only `SS_V4_Rig_Hollow['doors_open']` and `Large_Satellite_Root` (location and rotation) are keyframed.

| Frames | Time | What happens |
|---|---|---|
| 1-45 | 0-1.5 s | doors shut, satellite sealed inside |
| 45-150 | 1.5-5 s | doors open |
| 150-195 | 5-6.5 s | hold open, satellite sits in the bay |
| 195-570 | 6.5-19 s | satellite floats out along +Y: eases up to 1.5 m/s, spins gently about its own axis (0.07 deg per frame, from frame 195), then drifts 0.8 m sideways and tilts 4 deg once it is clear (from frame 400-430) |
| 450-540 | 15-18 s | doors close (the satellite is about 10 m out) |
| 540-570 | 18-19 s | hold shut, satellite keeps drifting away |

The satellite root sits at `(0, 0, 50.92)` (ship Z), not parented to the ship, so it doesn't follow the rig. After appending `Large_Satellite` into a new scene, clear its keyframes if you don't want the test motion.

### Clearance results (`check_sat_clearance.py`, frames every 2)
- Hollow doors vs everything else, 61 steps at 105, 110 and 115 deg: **0 intersections**.
- Satellite vs ship (hull, flaps, liner, floor, ceiling, jambs, engines): **0 overlaps** on all sampled frames. Smallest gap **0.12 m** (frame 271, at the jamb).
- Satellite vs doors: **0 overlaps**. Smallest gap **0.57 m** (frame 277).

## Starship V4 Starlab carrier and the Starlab deploy scenes (stage 3)

`src/add_starlab_variant.py` adds a Starship variant that Starlab really fits in, plus a launch-configured copy of the station
and two deploy scenes. The doors ship, the hollow ship, `Large_Satellite` and the four older scenes stay as they were
(`check_starlab_clearance.py` part 4 lists them).

```bash
B=/home/box/apps/blender-4.2.3-linux-x64/blender
$B -b starship-v4-cargo-doors.blend -P src/add_starlab_variant.py -- starship-v4-cargo-doors.blend /path/to/starlab-asset.blend   # on a stage-2 file
$B -b starship-v4-cargo-doors.blend -P src/check_starlab_clearance.py -- 3        # -> check_starlab_report.txt
$B -b starship-v4-cargo-doors.blend -P src/check_starlab_framing.py               # camera framing, no rendering
$B -b starship-v4-cargo-doors.blend -P src/preview_starlab_deploy.py -- previews 16 cpu
```

### Research: how does Starlab ride on Starship?

| What | Status | Source |
|---|---|---|
| Starlab ~17 m tall, ~7.7 m wide, launched fully built on one Starship flight | Sourced | starlab-space.com space-station page and one-pager; Ars Technica, 1 Feb 2024 |
| The cone is "tapered to fit the launch vehicle fairing"; launch planned for 2029 | Sourced | Airbus Starlab page |
| Starship: 9 m outer diameter, 8 m payload dynamic envelope, extended payload volume up to 22 m tall; the clamshell door opens, the payload is released, the door closes; sidewall or nose trunnion supports possible | Sourced (2020 guide, not V4) | Starship Users Guide v1.0, March 2020 |
| SpaceX is to fly a Starship variant with "kind of the alligator mouth situation ... we're still working out some of the details" | Sourced (spoken, informal) | Dylan Taylor (Voyager CEO), Starlab mock-up tour video |
| Engineers are working with SpaceX on the fairing, the deploy and how Starlab is supported inside; "the biggest thing we've got to do now is deal with the fairing, which is in work" | Sourced | Marshall Smith (Starlab CEO), Valley of Depth podcast, June 2026 |
| The cone holds the arrays, batteries, antennas and the robotic arm's launch/stowage location; the docking-port adapters are berthed by the arm after launch | Sourced | ICES-2026 Starlab ECLSS paper (doi 10.32865/2346/108852) |
| Petal radiators on passive spring hinges, 6.5 m long | Sourced | ICES-2026 Starlab TCS paper (doi 10.32865/2346/108779) |
| What the "alligator mouth" looks like, the bay length, door split, hinges, supports, release direction | **Not published** | No drawing or render found; forum threads are speculation |

### Design chosen (our guess) and why

- **A copy of the SatDeploy nose bay** (2026-12-11, third version, as KiwiThinker asked: "look at the model you made of the
  deployment of the satellite through the doors on the nose cone payload bay. That is what this should be"). Same V4 ship as
  `Starship_V4_Doors_Hollow`: same tanks, forward dome, 18.5 m ogive nose, forward and aft flaps, engines. The bay is in the
  same place, the nose-cone payload region above the forward dome. Its two clamshell doors cut into the ogive, hinged on
  straight lines tangent to the ogive like the template's. The same `doors_open` / `open_angle_deg` rig, opening to 105°.
- **SatDeploy template, as measured:** floor 50.80 m, nose base 51.50 m, doors 50.83–67.35 m (15.85 m up into the ogive),
  half-angle 56.25° (112.5° door arc), hinges tangent at z 59.27 m, opening 105°, liner inset 0.45 m. Ship 70.0 m.
- **What had to change for Starlab** (17.0 m tall, 7.756 x 7.762 m stowed incl. fittings, at scale 1). Each change is the smallest one we found:
  - **Payload section +7.2 m** between the tank top and the nose base. The ogive shape is unchanged; it starts at 58.70 m
    instead of 51.50 m, so the ship is 77.2 m instead of 70.0 m. The tanks are untouched. Why: the stowed array stacks are r 3.62 m
    at 14.65–16.64 m and the petal radiators r 3.70 m up to 14.55 m above the station base. So Starlab is full-width almost to its
    top, and its "tapered" cone carries the folded hardware. The plain V4 ogive is already down to r 3.2 m 11 m above its base.
    A numerical search with >= 0.15 m clearance gave these results:
    - plain V4 ogive: 7.2 m stretch (77.2 m ship)
    - a fuller or longer ogive: 13.7–18.2 m
    - re-stowing the arrays (roll 90°): 6.4 m, but that changes the published stowage, so it was not used
  - **Bay floor 49.00 m** (template 50.80), 0.15 m above the forward-dome cap at 48.85 m. This is the lowest floor that stays
    out of the tanks, and it saves 1.8 m of stretch. The ceiling is at 66.75 m. The doors run 49.03–66.70 m, 8.0 m up into the
    ogive; the station's top is 66.25 m.
  - **Doors 84.4° half-angle** (template 56.25°). Starlab leaves sideways along +Y like the satellite, so the opening must pass
    the whole 7.7 m hull. Liner inset 0.12 m and door ribs 0.06 m deep (template 0.45 / 0.15) keep the 7.7 m hull >= 0.15 m from everything.
  - **Forward flaps ride on the doors.** Their ±110° position is now inside the door arc (95.6–264.4°), so each flap is
    parented to its door hinge and swings open with it.
  - The leeward raceways stop 0.6 m below the bay floor. There are no crew windows (cargo variant).
- **Release:** the latches let go and Starlab lifts 6 cm, then is pushed out sideways along +Y through the open doors. This is
  like the guide's "door opens, payload released, door closes".
- **Launch configuration of the station** (`Starlab_Launch`, a linked copy with root `Starlab_Root_Launch`):
  - Arrays and radiators are stowed.
  - The robotic arm is folded down the cone (ICES: the cone is its stowage place). It has a new `arm_deploy` 0–1 property.
  - The nadir docking-port adapter, the science airlock and both payload platforms are not on board. They would be berthed
    later by the arm (the adapter is sourced; the airlock and platforms are our guess). Flush covers close their openings.
  - The four hab grapple fixtures are left off the launch mesh. They stick out 0.53 m, past any 9 m ship (our guess: they
    are flush or fitted later).
  - The station sits rotated 180°, so its windows and nadir cover face the doors.

### `Starship_V4_Starlab` (asset collection)

Rig `SS_V4_Starlab_Rig`: `doors_open` 0–1 (smoothstep in the driver), `open_angle_deg` (default 105, checked to 115).
Hierarchy: `SS_V4_Starlab_Rig` > `SSV4SL_Root` > `SSV4SL_Hinge_{L,R}_Mount` > `SSV4SL_Hinge_{L,R}` > `SSV4SL_CargoDoor_{L,R}` and `SSV4SL_Flap_Fwd_{L,R}`.
Metres, base at Z = 0, tiles on -Y, doors on +Y. The `Starlab` asset collection is appended unchanged (fake user, in no scene),
and `Starlab_Launch` shares its meshes.

### Scenes `SSV4_StarlabDeploy_16x9` (1920x1080) and `SSV4_StarlabDeploy_9x16_Portrait` (1080x1920)

Each scene is 30 fps, frames 1–900 (30 s). They use the same world, Sun, earthshine and Earth limb as the other scenes.
Output is H.264 to `//renders/ssv4_starlab_deploy_*`, Cycles 160 spp adaptive with OIDN and AgX. Markers are on both timelines,
and the shot list is in the text block `SSV4_StarlabDeploy_Shots`.

| Frames | Time (s) | What happens |
|---|---|---|
| 1–45 | 0–1.5 | doors shut |
| 45–195 | 1.5–6.5 | doors open to 105° |
| 195–255 | 6.5–8.5 | hold, Starlab visible in the bay |
| 255 | 8.5 | separation: latches release, 6 cm lift, eased push out along +Y |
| 414 | 13.8 | whole station clear of the skin line |
| 430–900 | 14.3–30 | gentle tumble (-10° pitch, 4° roll, 8° yaw by the end) |
| 540–660 | 18–22 | petal radiators deploy |
| 600–780 | 20–26 | solar arrays unfold; doors close 600–750 |
| 780–870 | 26–29 | robotic arm unfolds from the cone |
| 870–900 | 29–30 | hold, fully deployed, ~45 m from the ship |

The drift speed (2.25 m/s after the eased start) is sped up for the video. A real release would be far slower.

### Clearance results (`check_starlab_clearance.py`, frames every 3)

- **Door sweep** at 105°, 110° and 115° (doors with their flaps), doors_open 0–1 in 61 steps: door vs door, doors vs the rest of the ship, and doors vs the
  stowed station: **PASS** (no overlaps).
- **Bay fit** (all station vertices against the ship surface, and the other way round):
  - Stowed station r_max is 3.941 m (the thruster pods), z 49.25–66.25.
  - Smallest gap to the ship and doors: **0.171 m** (required 0.15), at the top of the stowed arrays under the ogive (z 65.9): **PASS**.
  - Launch-latch pads sit 0.020 m off the hull. This is the designed contact, and they never overlap the station.
  - Top gap to the ceiling: 0.50 m. Bottom gap to the floor: 0.25 m.
- **Whole animation**, frames 1–900 every 3:
  - Station vs ship, station vs doors, station vs latches, and arm vs the rest of the station: **no overlaps**.
  - Smallest station-to-ship gap while it is in or at the bay: **0.171 m**. Just after it clears: 0.88 m (frame 418).
  - Smallest station-to-doors gap: 0.21 m.
  - Result: **PASS**.
- The arm's staged unfold (`arm_deploy` 0–1, with the radiators and arrays already out) was also swept in 21 steps, with no
  contact. It must unfold after the radiators, because the stowed petal at 157.5° is in its path.
- The existing collections and scenes are identical to the stage-2 file (object names, mesh data, positions, cameras, outputs).

Full text: `check_starlab_report.txt`.

### Previews (low-sample Cycles stills only, never the animation)

`previews/SSV4_StarlabDeploy_16x9_f030_doors_shut.png`, `..._f225_doors_open_starlab_inside.png`, `..._f380_mid_exit.png`,
`..._f690_arrays_deploying.png`, `..._f900_final.png`, `previews/SSV4_StarlabDeploy_9x16_f900_final.png` (16 spp, 960x540 / 540x960),
and `previews/asset_thumb_Starship_V4_Starlab.png`.

Render the full scenes yourself:
```bash
$B -b starship-v4-cargo-doors.blend -S SSV4_StarlabDeploy_16x9 -a
$B -b starship-v4-cargo-doors.blend -S SSV4_StarlabDeploy_9x16_Portrait -a
```
900 frames each. On an RTX 5080 that is roughly 1–1.5 h a scene, longer than the other scenes because the station adds geometry.

## Clearance

The doors swing on **straight** hinge axes. The nose is curved, so each axis is set tangent to the hull profile at
z ≈ 59.3 m and 3 cm outside it, which keeps the whole hinge edge on the inside of the axis. That's why the door edge moves into the opening (never into the hull) as it swings. The trade-off: near the top and bottom of a
door, the axis stands off the edge by up to 0.85 m, so an open door shows a tapering gap at its hinge ends.

`check_clearance.py` reported **0 intersections** at every step from 0 to 1 (61 steps) for 105°, 110° and 115°. Every
door triangle was tested against the other door, hull, flaps, liner, frames, floor, ceiling, jambs, cargo and engines. As a sanity check, the same
sweep at -40° (doors swinging inward) does report hits. Some static interior parts touch on purpose (rack posts through shelves), and none of them move.

## Dimensions and sources

| Item | Value used | Status | Source |
|---|---|---|---|
| Ship length | 70.0 m | Early claim ("~70 m") | Musk on X, 16 Nov 2026 NZDT: "Starship V4 will be ~70m long" (wiki `starship-70m-ship.md`, source `musk-x-v4-70m`) |
| Diameter | 9 m | Official (current ship) | SpaceX Starship page (wiki source `spacex-starship-vehicle`) |
| Engines | 3 Raptor sea-level + 6 Raptor Vacuum (9) | Early claim | Musk on X: "Engine count will be raised to 9, with 3 more Raptor-Vacuum engines added"; also "3 more vacuum engines … total stack engine count 42" (3 Feb 2026) |
| Barrel / nose split | barrel to 51.5 m, ogive nose 18.5 m | Illustrative | `starship_asset.py` V4 preset (our estimate) |
| Tank domes | aft 4.5, common 27.2, forward 46.4 m | Illustrative | `starship_asset.py` V4 preset |
| Flaps | V3 layout and size kept (fwd at ±110°, aft at ±90°) | Illustrative | Nothing published for V4 |
| Cargo doors | z 50.8–67.4 m, two doors each 56.25° of arc, hinge on the outer edge, 105° open | **Illustrative** | Read off the @NosuSuishinV2 concept; SpaceX has published no such doors |
| Door skin, bay liner inset, seam gaps | 7 cm, 45 cm, 1.5–5 cm | Illustrative | Our choices |
| Cargo bar, racks, cargo, crew windows | — | Illustrative | Concept art, our layout |

The brief asked for 3 sea-level + 3 vacuum Raptors. That's the current V3 ship. For V4, Musk has said the count rises to 9 with
3 more RVacs, so the model uses 3 + 6. To get the V3 layout, set `vac_engines=3, vac_exit_r=1.15, vac_ring_r=3.15, vac_bell=2.6`
in `ssv4_doors_lib.V4` and rebuild.

## Rendering the full animation (after the previews are approved)

```bash
B="C:\Program Files\Blender Foundation\Blender 4.2\blender.exe"     # or the Linux binary
$B -b starship-v4-cargo-doors.blend -S SSV4_Doors_Space_16x9 -a
$B -b starship-v4-cargo-doors.blend -S SSV4_Doors_Space_9x16_Portrait -a
$B -b starship-v4-cargo-doors.blend -S SSV4_SatDeploy_16x9 -a
$B -b starship-v4-cargo-doors.blend -S SSV4_SatDeploy_9x16_Portrait -a
$B -b starship-v4-cargo-doors.blend -S SSV4_StarlabDeploy_16x9 -a              # 900 frames
$B -b starship-v4-cargo-doors.blend -S SSV4_StarlabDeploy_9x16_Portrait -a     # 900 frames
```

Turn on OptiX first (Preferences > System > Cycles Render Devices), or Blender quietly falls back to the CPU.
Time estimates for 360 frames per scene (the SatDeploy scenes have 570, so scale by about 1.6):
- RTX 5080: roughly 3–6 s a frame, so about 20–35 min a scene (SatDeploy: about 30–55 min a scene).
- This box's 8-core CPU: about 60–80 s a frame, so 6–8 h a scene (SatDeploy: 10–13 h).

## Caveats

- This is a storytelling model, not engineering CAD. Real clamshell doors on a curved nose would need gooseneck or multi-point hinges. Here they are rigid shells on one straight axis each.
- The tiles are a shader, and the hull is stainless with procedural streaks and ring seams.

## Spec check for the Starlab carrier (2026-12-11 bay fix)

| Item | Our model | Published | Source |
|---|---|---|---|
| Starlab height / width | 17.000 m tall, hull 7.7 m (stowed envelope 7.76 m with fittings), scale 1.0 | 17 m tall, 7.7 m wide, ~400 m3 pressurised | starlab-space.com/space-station and the Starlab one-pager PDF; Teague (nearly 8 m x 17 m); Airbus Starlab page (~8 m) |
| Ship diameter | 9.0 m | 9 m | SpaceX Starship Users Guide (2020): 9 m outer fairing diameter, 8 m payload envelope |
| V4 ship length | 70.0 m before the payload-section stretch | ~70 m | Musk post 15-16 Nov 2026 (space.com, 16 Nov 2026); V3 ship is 52.1 m |
| Nose cone, tank section | 18.5 m ogive; tank domes 4.5 / 27.2 / 46.4 m | not published for V4 | existing V4 asset (`starship_asset.py`), unchanged |
| Payload volume | up to ~22 m tall extended volume | "extended payload volume ... up to 22 m of height" | Starship Users Guide |
| Payload section | 21.95 m between the forward dome seam and the nose base (V4 asset: 5.1 m) | not published | our design guess, needed because the stowed Starlab stays r 3.6-3.94 m over its whole 17 m |
