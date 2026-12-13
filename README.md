# Paperworld

A 45-second, 4K60 animated short built entirely from procedurally generated paper.
One blank sheet hangs in darkness, turns to face the light, folds into quarters,
falls and opens flat. The world is then cut out of the sheet itself: mountains
stand up on hinges, the river unzips flap by flap, trees spring up (white ones cut
from the sheet, coloured ones pushed up from beneath), and a whole region rolls back
like a carpet to reveal flat paper nets that fold into a village. A windmill
inflates and turns, a paper boat folds itself on the water, three paper people
cross an arched bridge and a flock peels out of the meadow and flies off. At dusk a
cut-paper sun sinks behind the mountains, lanterns are lowered on threads and light
one by one, windows glow, and a moon and stars descend before the camera pulls back
to show the world floating in the dark.

Every surface is paper: real thickness (solidify), cut-edge material, fibre/pulp
bump, sheen and translucency, and holes in the top sheet that reveal the coloured
layer and board beneath. Object animation is posed "on twos" with a faint per-pose
jitter and exposure flicker; the camera is a smooth motion-control move.

## Stack

- Blender 5.3 (EEVEE, raytraced GI and soft shadows), driven entirely by Python
- numpy for the folding, rolling and crease deformations (baked to point caches)
- ffmpeg for the HEVC 10-bit master with vignette and film grain

## Build and render

```sh
B=/Applications/Blender.app/Contents/MacOS/Blender
$B -b -P build.py -- --mode preview --frames 1-2700:60 --out render/check   # one frame a second
$B -b -P build.py -- --mode final  --out render/final                       # 3840x2160, 2700 frames
tools/encode.sh render/final paperworld_4k60.mp4                             # master, ~230 Mbps
ffmpeg -i paperworld_4k60.mp4 -c:v libx265 -tune grain -b:v 50M -maxrate 70M -bufsize 100M \
  -x265-params aq-mode=3 -pix_fmt yuv420p10le -tag:v hvc1 -movflags +faststart paperworld_4k60_web.mp4
tools/contact.sh render/check render/check.png 5 480                        # contact sheet
```

`--cam x,y,z,tx,ty,tz,lens` swaps in a static debug camera.

## Layout

| file | role |
| --- | --- |
| `build.py` | assembles the scene and renders frames |
| `pw/core.py` | timeline, easing, stepped keyframes, mesh helpers, point caches |
| `pw/materials.py` | procedural paper shader and palette |
| `pw/layout.py` | sheet relief after folding, river curve, regions |
| `pw/opening.py` | the hanging sheet: rounded-crease folds, fall and landing |
| `pw/ground.py` | layered ground with real boolean holes for every cut piece |
| `pw/pieces.py` | mountains, river flaps, arched bridge, cut and slit trees |
| `pw/village.py` | carpet roll, folding house nets, windmill, paper people |
| `pw/life.py` | boat, ripples, birds, lanterns, sun, moon and stars |
| `pw/lighting.py` | raking spot, sun-key to sunset to moon-key rig, fade |
| `pw/camera.py` | keyed camera poses smoothed into one continuous move |
| `pw/render.py` | EEVEE settings and bloom compositor |
