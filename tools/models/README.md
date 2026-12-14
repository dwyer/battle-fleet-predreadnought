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

Rebuild them with `python3 tools/models/make_ships.py` (standard library only). They open in any glTF viewer
(Blender, Windows 3D Viewer, https://gltf-viewer.donmccurdy.com).
