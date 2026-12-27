# Reference Example: *The Lie Bell* (~60s)

> *"What if every time someone lied to you, a tiny brass bell rang?"*

This complete 12-beat, 3-character, 6-location episode demonstrates the full **TOI Animation Studio** pipeline—including multi-language subtitle/dub layout (`en` + `es`), hero story props (`bell_hero`, `lie_ripple`), lip-sync driven from `audio/timings.json`, and the mandatory **contact-sheet QA review gate** before final rendering.

## Quick Run (from `toi-animation-studio/`)

```bash
# 1. Procedural SFX library + gentle ambient pad
python3 scripts/sfx_synth.py \
  --out examples/the_lie_bell/audio/sfx \
  --ambient examples/the_lie_bell/audio/music/ambient_bed.wav \
  --duration 68

# 2. Voiceover + exact timings.json + 24fps amplitude envelopes
python3 scripts/voice_gen.py examples/the_lie_bell --provider auto --lang en

# 3. Fast preview stills (3 frames per shot: start / mid / end)
blender -b --factory-startup --python scripts/blender_core/render_shot.py -- \
  --project examples/the_lie_bell --profile preview --mode stills

# 4. Generate labeled contact sheet PNG & inspect it visually
python3 scripts/contact_sheet.py examples/the_lie_bell

# 5. Quick preview animatic MP4 with full audio mix & SRT/ASS subtitles
python3 scripts/assemble_video.py examples/the_lie_bell --mode stills --profile preview --subtitles ass --burn-subtitles

# 6. Full 1080p 24fps render & final assembly (after approving contact sheet!)
blender -b --factory-startup --python scripts/blender_core/render_shot.py -- \
  --project examples/the_lie_bell --profile final --mode sequence
python3 scripts/assemble_video.py examples/the_lie_bell --mode sequence --profile final --subtitles srt
```

For the Spanish dub layout (`audio/voice/es/` + `audio/timings_es.json`):

```bash
python3 scripts/voice_gen.py examples/the_lie_bell --provider auto --lang es
python3 scripts/assemble_video.py examples/the_lie_bell --mode stills --profile preview --languages en,es --multi-audio
```

## Mistakes Caught & Fixed During Contact-Sheet Review (Step 7)

This is why `renders/contact_sheet.png` is a **mandatory gate** before committing to a long 1080p sequence render:

| Shot | Defect Found on First Preview | Root Cause | Fix Applied |
|------|-------------------------------|------------|-------------|
| **s04** (`city_street`) | Top of protagonist's messy hair tuft cropped at frame top during walk-in. | Camera too close (`Y = -2.2`) with 48 mm lens. | Pulled camera back to `Y = -3.25` and widened lens to `36 mm` for comfortable headroom. |
| **s06** (`city_street`) | Eye-line jump between `s03` (`classroom`) and `s06` — characters looked swapped left/right. | Flipped `position.x` and `rotation_z_deg` accidentally broke the 180° rule. | Locked `you` on `-X` (`+56°`) and `maya` on `+X` (`-56°`) matching `s03`. |
| **s09** (`park_bench`) | Mom's held coffee mug partially masked her mouth on peak lip-sync frames. | `hold_prop` was placed on raised right hand crossing in front of face. | Moved mug to chest-level left hand (`pose: "chest"`) angled outward so mouth shape keys read clearly. |
| **s12** (`dark_void`) | Silhouette blended slightly into backdrop on the wide pull-out. | Low rim separation on `void` time-of-day preset. | Enabled warm amber `rim_color` (`[1.0, 0.78, 0.36]`) plus glowing floor rings and golden `lie_ripple`. |
| **Rig / Blender 5.x** | `AttributeError: 'Action' object has no attribute 'fcurves'` & `BLENDER_EEVEE_NEXT` missing on Blender 5.2. | Blender 5.0 replaced legacy `action.fcurves` with layered channelbags and reverted engine ID to `BLENDER_EEVEE`. | Added `iter_action_fcurves()` in `pose_and_act.py` and `select_render_engine()` fallback in `style_engine.py`. |

## Story Architecture Breakdown

- **Hook (`b01`)**: Second-person premise + hero brass bell ringing & rippling in `dark_void`.
- **Fun/Benefit (`b02–b04`)**: Relatable perks in bright `morning` bedroom, `classroom`, and `city_street`.
- **Escalation (`b05–b07`)**: Polite white lies (`maya`'s haircut) crack the illusion; `lie_ripple` shifts from warm gold to sharp crimson-orange.
- **Emotional Turn (`b08–b10`)**: Quiet `park_bench` scene with `mom`; minimal dialogue followed by a `0.85s` pause + `bell_cracked` + `heartbreak_chord`.
- **Mirror Ending (`b11–b12`)**: The final lie comes from *"you"* in `bedroom` night, echoed by a lonely pull-out in `dark_void`.
