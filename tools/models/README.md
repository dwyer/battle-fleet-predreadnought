# 3D reference models

Basic low-poly models of every ship class, made for reference while the game is still 2D. The game does not load them.

| File | Class | Length x beam |
|---|---|---|
| `frigate.glb` | Frigate | 53 m x 8 m |
| `destroyer.glb` | Destroyer | 77 m x 9.5 m |
| `light-cruiser.glb` | Light Cruiser | 101 m x 13 m |
| `medium-cruiser.glb` | Medium Cruiser | 101 m x 15 m |
| `heavy-cruiser.glb` | Heavy Cruiser | 106 m x 18 m |
| `battleship.glb` | Battleship | 120 m x 22 m |

Each is about 2,000-3,200 triangles with plain coloured materials (no textures) matching the 2D art: grey upperworks,
red below the waterline, wooden decks, orange-banded funnels. Lengths follow the game's hull lengths (about 4.8 m per
hull unit). Bow towards +Z, +Y up, units in metres, all at the same scale.

`turret-arcs.pdf` shows each class from above with every turret's arc of fire and a table of the limits. Rebuild it
with `python3 make_arc_sheet.py` (needs ReportLab) after changing `make_ships.py`.

## Turrets

Each ship is a small node tree: a root node named for the class, the hull (everything fixed, barbettes included)
and, under the hull, one node per turret with a child node for its guns:

- Main turrets are named as navies named them: `A turret` and `B turret` forward (B is the raised, superfiring
  one), `X turret` and `Y turret` aft. Secondaries are `Port secondary 1`, `Starboard secondary 1` and so on, fore
  to aft. (In glTF +X is the ship's port side.)
- A turret node's origin is on its turning axis, on top of its barbette. **To train it to a bearing** (degrees
  clockwise from the bow, so 90 is starboard), set its rotation to a turn of `-bearing` about its local Y axis.
  Its default rotation is its rest bearing.
- The guns node (`A turret guns`, `Port secondary 1 gun`, ...) pivots at the trunnions. **To elevate** the guns by
  `e` degrees, turn it by `-e` about its local X axis.
- Each turret node carries glTF extras: `kind` (`main` or `secondary`), `guns` (barrels), `restBearing`, and `arc`
  `[from, to]` in bearings (`to` may run past 360 and `from` below 0), plus `limits` saying what ends the arc on
  each side. The generator works the arcs out with the guns level. Turning each way from rest, a turret stops
  **5 degrees short of where its gunhouse or guns would physically hit** part of the ship, if they would; otherwise
  **5 degrees short of where its line of fire would point at** part of its own ship (superstructure, funnels,
  masts, boats, other turrets; flagstaffs don't count, as they were struck before action). Other turrets count as
  the whole circle their gunhouse sweeps. A turret with nothing in the way either side gets `allRound: true`.

Rebuild them with `python3 tools/models/make_ships.py` (standard library only). They open in any glTF viewer
(Blender, Windows 3D Viewer, https://gltf-viewer.donmccurdy.com).
