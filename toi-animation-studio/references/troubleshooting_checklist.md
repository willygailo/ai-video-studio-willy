# Troubleshooting Checklist

Inspect every panel of `renders/contact_sheet.png` before running a full `--profile final` sequence. Use this table to catch and fix issues quickly.

## 1. Visual Framing & Camera

| Symptom | Likely Cause | Fix |
|---------|--------------|-----|
| Character clipped off top/side | Lens too long or camera too close (common on `9:16`) | Widen `lens_mm` by 6–12 mm or move `location.y` further negative (e.g., `-2.0` → `-2.8`). |
| Camera shows solid black or wall back-face | Camera placed behind a wall (`Y > +2.2` or `|X| > 3.6`) | Keep camera inside stage bounds: `X ∈ [-3.2, 3.2]`, `Y ∈ [-4.8, -0.5]`, `Z ∈ [0.3, 2.8]`. |
| Character faces away from camera | Wrong `rotation_z_deg` sign | Remember: `0°` faces `-Y` (toward camera); `+90°` faces `+X`; `-90°` faces `-X`; `180°` faces `+Y`. |
| Two characters look the wrong way (crossed eye-line) | 180° rule broken between shots | Keep character A on `-X` looking `+X` (`+60°`) and character B on `+X` looking `-X` (`-60°`) across the whole scene. |
| Prop covers mouth during dialogue | `hold_prop` pose set too high/central | Lower prop height or move character arm slightly outward; shift camera 10–15° laterally. |

## 2. Geometry, Rigging & Clipping

| Symptom | Likely Cause | Fix |
|---------|--------------|-----|
| Floating character or sunk feet | Character `position.z` mismatch or seat height wrong | Keep standing `position.z = 0.0`; for `sit`, match `seat_height` to furniture (`park_bench`: `0.45`, `office`: `0.46`, `kitchen`: `0.45`, `classroom`: `0.44`). |
| Hand passes through torso during `sad_slump` or `hold_prop` | Upper arm rotated inward past shoulder width | Reduce inward yaw or add slight outward abduction (`±12°` around Y). |
| Hair or collar clips into chin on pitch-down | Excess `pitch_deg` or oversized collar/accessory | Clamp head pitch to `[-22°, +25°]` and keep scarf/collar seated below `head_bottom`. |
| Missing face / blank head | Eyes/brows placed behind head surface radius | Ensure `face_builder` offsets eyes/brows/mouth forward along local `-Y` beyond the head radius (`head_radius + 0.008`). |
| Environment feels empty or dark | Missing rim light or `void` preset used unintentionally | Verify `time_of_day` matches shot mood; raise `rim_energy` or switch `place` to a furnished module. |

## 3. Style Lock & Blender 4.x / 5.x API Quirks

| Symptom | Likely Cause | Fix |
|---------|--------------|-----|
| `AttributeError: 'Action' object has no attribute 'fcurves'` | Blender 5.0 removed legacy `action.fcurves` | Use `pose_and_act.py`'s `iter_action_fcurves()` helper (handles both 4.x legacy actions and 5.x layered channelbags). |
| `TypeError: ... 'BLENDER_EEVEE_NEXT' not found` | Blender 4.0–4.1 or 5.x uses `BLENDER_EEVEE` | Use `style_engine.py`'s `select_render_engine()` (auto-detects `BLENDER_EEVEE_NEXT` vs `BLENDER_EEVEE`). |
| `2d_drawn` colors look washed out or gray | `AgX`/`Filmic` applied instead of `Standard` | Let `style_engine.apply_style(..., "2d_drawn")` lock `view_transform = "Standard"` and `look = "None"`. |
| `2d_drawn` outlines too thick on low-res previews | Fixed pixel line thickness scales heavily at 360p | Use `freestyle_thickness_scale` in `config/render_profiles.json` (`0.65` for preview, `1.0` for final). |
| `ShaderNodeShaderToRGB` ignored in Cycles | `ShaderNodeShaderToRGB` is EEVEE-only | Keep `2d_drawn` on EEVEE (`BLENDER_EEVEE_NEXT` / `BLENDER_EEVEE`). |
| Render runs out of RAM | Too many high-res samples or cached frames | Render one shot at a time (`--shots s03`), drop `samples` to `16` or `draft` profile, close other apps. |

## 4. Audio, Lip-Sync & FFmpeg Assembly

| Symptom | Likely Cause | Fix |
|---------|--------------|-----|
| Lip-sync drifts ahead or behind voice | Shot durations edited in `storyboard.json` without regenerating `timings.json` | Always re-run `voice_gen.py` when script lines change, then re-render affected shots. |
| Mouth stays flat on speaking shots | `lip_sync.beat_id` typo or `timings.json` missing | Confirm `beat_id` matches `timings.json` entry and `amplitude_envelope` has non-zero peak > 0.05. |
| SFX too loud or clipping | High `gain_db` or stacked SFX on same millisecond | Keep voice at `0 dB`, hero SFX at `-8` to `-2 dB`, ambient bed at `-24` to `-18 dB`; `assemble_video.py` applies soft `alimiter`. |
| Subtitles overlap chin or vertical UI buttons | Wrong bottom margin for `9:16` | Use `assemble_video.py` aspect-aware margins (`16:9` bottom margin ~55 px; `9:16` bottom margin ~340 px above Shorts/Reels UI). |
| Final MP4 won't play on mobile/QuickTime | Non-yuv420p pixel format | `assemble_video.py` enforces `-pix_fmt yuv420p` and `-movflags +faststart`. |
| `edge-tts` fails offline | No internet connectivity | Pass `--provider espeak` (or `--provider auto`, which falls back cleanly to `pyttsx3` → `espeak` → silent placeholder WAV). |
