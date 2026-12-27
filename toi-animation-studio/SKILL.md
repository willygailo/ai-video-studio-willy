---
name: toi-animation-studio
description: Produces stylized 3D or 2D-drawn "What If..." animated short videos end-to-end with Blender, procedural character rigs, modular environments, TTS/ElevenLabs voiceover, synthesized SFX, contact-sheet QA, and FFmpeg assembly. Use when creating animated storytelling shorts, "What If" explainer videos, stylized Blender episodes, contact sheets, or multi-language dubbed animated reels (16:9 or 9:16).
---

# TOI Animation Studio

Build complete, style-locked "What If..." animated shorts from a single prompt using Blender 4.x/5.x, Python 3.10+, and FFmpeg. Every episode follows an 8-step interactive state machine tracked in `project.json`—never skip the contact-sheet review gate before final rendering.

## Quick start

```bash
python3 scripts/project_init.py my_episode --title "The Lie Bell" --style 3d_stylized --aspect 16:9
python3 scripts/sfx_synth.py --out projects/my_episode/audio/sfx
python3 scripts/voice_gen.py projects/my_episode --provider auto --lang en
blender -b --factory-startup --python scripts/blender_core/render_shot.py -- \
  --project projects/my_episode --profile preview --mode stills
python3 scripts/contact_sheet.py projects/my_episode
# Inspect renders/contact_sheet.png, fix issues, then run full render + assemble:
blender -b --factory-startup --python scripts/blender_core/render_shot.py -- \
  --project projects/my_episode --profile final --mode sequence
python3 scripts/assemble_video.py projects/my_episode --lang en --subtitles srt
```

## 8-step interactive state machine

Update `state.current_step` and `state.steps[...].status` in `project.json` as each gate passes. Pause for user sign-off at marked **Gate** steps.

| Step | Key | Action & Output | Gate |
|------|-----|-----------------|------|
| 1 | `1_brief` | Scaffold via `scripts/project_init.py`; lock premise, audience, runtime, hook, and twist | Confirm brief |
| 2 | `2_style_and_format` | Lock `style` (`3d_stylized` or `2d_drawn` from `config/styles.json`), `aspect_ratio` (`16:9`/`9:16`), `languages` | Confirm lock |
| 3 | `3_script` | Draft `script.json` beats using `references/storytelling_formula.md` (second-person hook, escalating consequences, emotional turn) | Confirm script |
| 4 | `4_cast_and_places` | Author original `characters.json` specs (no copied IP) and pick places from `scripts/blender_core/place_library.py` | Confirm cast |
| 5 | `5_voice_and_sfx` | Run `scripts/sfx_synth.py` + `scripts/voice_gen.py` to generate audio tracks, exact `timings.json`, and 24 fps amplitude envelopes | Verify durations |
| 6 | `6_storyboard_and_previews` | Author `storyboard.json` following `references/camera_and_blocking.md`; render `--profile preview --mode stills` | Visual check |
| 7 | `7_contact_sheet_review` | Build `renders/contact_sheet.png` via `scripts/contact_sheet.py`; inspect every frame against `references/troubleshooting_checklist.md`; patch & re-render bad shots | **Mandatory approval** |
| 8 | `8_final_render_and_assemble` | Render `--profile final --mode sequence`; run `scripts/assemble_video.py` for final MP4, subtitles, and optional dub tracks | Deliver & archive |

## Hard rules

- **Style lock**: Apply only `"3d_stylized"` or `"2d_drawn"` from `config/styles.json`; never mix shaders across shots in one episode.
- **Coordinate lock**: `+Z` up; characters face `-Y` at `rotation_z_deg = 0`; cameras live on `-Y` looking `+Y`.
- **Original cast only**: Generate fresh proportions, hair, outfit, and palettes in `characters.json`; never imitate trademarked characters.
- **Preview before final**: Never launch `--profile final` until `renders/contact_sheet.png` has been visually inspected and approved.
- **Exact audio sync**: Drive shot lengths and lip-sync from `audio/timings.json`, never guessed word counts.

## Reference map

- Setup & hardware sizing: [README.md](README.md)
- Style & render configs: [config/styles.json](config/styles.json), [config/render_profiles.json](config/render_profiles.json)
- Story & pacing rules: [references/storytelling_formula.md](references/storytelling_formula.md)
- Camera, blocking & expressions: [references/camera_and_blocking.md](references/camera_and_blocking.md)
- Failure triage & fixes: [references/troubleshooting_checklist.md](references/troubleshooting_checklist.md)
- Complete 1-minute reference episode: [examples/the_lie_bell/README.md](examples/the_lie_bell/README.md)
