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
$B -b --factory-startup -P src/build_ssv4_doors.py -- $F      # build + save (~3 s)
$B -b $F -P src/check_clearance.py -- 60 110                  # door collision sweep, 61 steps at 110 deg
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
```

Turn on OptiX first (Preferences > System > Cycles Render Devices), or Blender quietly falls back to the CPU.
Time estimates for 360 frames per scene:
- RTX 5080: roughly 3–6 s a frame, so about 20–35 min a scene.
- This box's 8-core CPU: about 60–80 s a frame, so 6–8 h a scene.

## Caveats

- This is a storytelling model, not engineering CAD. Real clamshell doors on a curved nose would need gooseneck or multi-point hinges. Here they are rigid shells on one straight axis each.
- The tiles are a shader, and the hull is stainless with procedural streaks and ring seams.
