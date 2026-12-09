# Web client (graphics preview)
Browser build used to inspect the game art in context: large-map isometric view, animated water/foam, firelight, HUD mock-up and an asset gallery
(all villager roles + clubman in 8 directions, buildings, flora, terrain). **No game mechanics.**

Runtime assets are generated, not committed:
```
python3 dev/render/run_all.sh /tmp/work/render      # Blender/Cycles sprite batch (see dev/render)
python3 dev/render/pack_sheets.py /tmp/work/render  # -> assets/sprites + manifest.json
python3 dev/render/export_web.py dev/webview/src/game   # -> WebP atlas + lone_island.json (merged shadows)
```
Then use any Vite + React + Tailwind v4 shell (`src/` here, `vite-plugin-singlefile` for a one-file build).
Controls: drag = pan, wheel = zoom, WASD = scroll, click = inspect, G = gallery, L = firelight.
