# Paperworld — design

## Intent
A 45-second, fully code-generated animated short in which a single blank sheet of
paper folds, creases, cuts and unfolds into a living miniature world. It must read
as an expensive handcrafted stop-motion film: real paper fibre, thickness, layered
edges, soft contact shadows — never flat vector shapes. Deliverable: 4K60 video.

## Goals
- Continuous, mechanically satisfying construction from one sheet.
- Mountains, river, forest, architecture, animals, miniature moving characters.
- Delightful small events; cinematic camera travelling through the world.
- Physically convincing paper material and lighting.
- Render → inspect actual frames → fix weakest moments → final 4K60.

## Non-goals / anti-goals
- No hand-made assets, no external textures or models: everything procedural.
- Anti-goal: anything that looks like flat vector art or glossy CG plastic.
- Don't overengineer: no custom renderer, no physics cloth sim for folding.

## Approaches considered
1. **Blender + Python (EEVEE, Cycles fallback)** — chosen. Production-grade
   PBR, translucency, DoF, soft shadows, AO; fully scriptable headless; fast on
   M4 Max GPU.
2. three.js + headless browser capture — easier iteration, but weaker
   shadows/translucency and frame-capture plumbing at 4K60.
3. Custom path tracer — maximum control, far too much engineering.

## Design
- `paperworld/` repo; one Python build script per concern (materials, paper
  primitives, scene beats, camera, render), run via `blender -b -P`.
- Paper material: procedural fibre noise (bump + subtle albedo), translucency
  for backlight, slightly bevelled cut edges, real thickness (solidify).
- Folding: sheets are hinged meshes / shape keys / rotation about crease lines,
  animated with eased keyframes, quantised to "twos" with tiny jitter.
- Lighting: warm key + cool fill, tabletop miniature feel; dusk with glowing
  paper lanterns late in the film.
- Camera: shallow DoF macro look, slow dollies and a low glide through forest.
- Beats: 0–6 sheet in darkness · 6–14 valley crease + pop-up mountains ·
  14–22 river unrolls, accordion trees spring up · 22–32 village, windmill,
  boat, birds, walking figures · 32–40 dusk, lanterns · 40–45 pull-back reveal.
- Output: frames → ffmpeg HEVC 3840×2160 @ 60fps.

## Left to the builder
Exact composition, palette, timing within beats, render engine settings.
