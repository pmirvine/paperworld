# Paperworld Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A 45 s, 4K60, fully procedural Blender film of a paper sheet folding into a living world.

**Architecture:** A small Python package (`pw/`) imported by one entry script `build.py`, run as `blender -b -P build.py -- [--preview|--final] [--frames a-b]`. Each module owns one concern; scene beats are functions that add objects and keyframes to a shared timeline. Rendering writes PNG frames to `render/<mode>/`, `tools/encode.sh` turns them into video, `tools/contact.py` builds contact sheets for inspection.

**Tech Stack:** Blender 5.3 (EEVEE; Cycles fallback), Python (bpy), ffmpeg (HEVC).

**Spec:** `docs/superpowers/specs/2026-12-13-paperworld-design.md`

## Global Constraints
- Everything procedural: no external textures, models or images.
- Duration 45 s at 60 fps = 2700 frames; final 3840×2160.
- Every object is paper: thickness (solidify), fibre texture, visible edges, soft shadows.
- Motion stepped "on twos" (hold each pose 2 frames at 60 fps → 30 poses/s) plus tiny jitter, for stop-motion feel; camera moves smoothly.

## Review Focus
- Paper looking like plastic or flat colour at 4K → inspect full-res stills of close-ups.
- Z-fighting / interpenetration where layers overlap on the ground sheet → offsets per layer.
- Dead moments where nothing moves → contact sheet every 1 s.
- Too-dark or blown-out dusk section → check histograms of beat 5 frames.
- Camera clipping through geometry during forest glide → preview inspection.

---

### Task 1: Package skeleton + paper material + sheet in darkness (beat 1)
**Files:** `build.py`, `pw/__init__.py`, `pw/materials.py`, `pw/paper.py`, `pw/timeline.py`, `pw/render.py`
**Produces:** `paper_material(name, color, translucency=0.25) -> Material`; `make_sheet(name, w, h, thickness, mat) -> Object`; `T(seconds) -> frame`; `setup_render(mode)`.
- [ ] Render beat-1 still at preview res; inspect fibre, edge, shadow. Commit.

### Task 2: Fold/pop-up primitives + mountains + valley crease (beat 2)
**Produces:** `hinge(obj, axis, angle_from, angle_to, t0, t1, ease)`; `popup_mountain(...)`; `stepped()` keyframe quantiser.
- [ ] Render frames across 6–14 s; inspect motion; commit.

### Task 3: River + accordion trees (beat 3)

### Task 4: Village, windmill, boat, birds, walkers (beat 4)

### Task 5: Lighting arc, dusk lanterns, camera path, pull-back (beats 5–6)

### Task 6: Full preview render, contact sheets, critique & fix weakest moments
- [ ] Encode preview; extract contact sheet; list 3 weakest moments; fix; re-render those ranges.

### Task 7: Final 4K60 render + encode + verification
- [ ] Render 2700 frames at 3840×2160; encode HEVC; ffprobe confirms 3840x2160, 60 fps, 45.0 s; spot-check frames.
