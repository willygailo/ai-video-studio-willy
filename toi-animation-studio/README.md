# TOI Animation Studio

A complete, self-contained workflow and script suite for producing stylized **"What If..."** animated short videos (16:9 YouTube/widescreen or 9:16 Reels/Shorts/TikTok) with procedural 3D characters, modular environments, automated voiceover + SFX, contact-sheet QA, and FFmpeg assembly.

## Requirements

| Dependency | Recommended | Notes |
|------------|-------------|-------|
| **Blender** | 4.0–4.5 LTS (also compatible with 5.x) | Used headless (`blender -b --factory-startup --python ...`). Automatically selects `BLENDER_EEVEE_NEXT` (4.2+) or `BLENDER_EEVEE` (4.0–4.1 / 5.x). |
| **Python** | 3.10+ | Standard library plus `Pillow` and `numpy` (and optional `edge-tts`, `pyttsx3`, `requests`). |
| **FFmpeg** | 5.0+ (with `libx264`, `aac`, `libass`) | Video encoding, multi-track audio mixing, loudness normalization, and SRT/ASS subtitle burn-in or soft-muxing. |
| **Voice API** | Optional `ELEVENLABS_API_KEY` | Best quality. Without it, `voice_gen.py` falls back cleanly through `edge-tts` → `pyttsx3` → `espeak-ng` / `espeak` → silent placeholder WAV (so pipelines still test offline). |

## Recommended Hardware

- **Minimum (preview & short 9:16 reels):** 4 CPU cores, 8 GB RAM, SSD storage (~2 GB free per minute of 1080p PNG sequences).
- **Recommended (smooth 1080p 24fps production):** **8+ CPU cores, 16 GB RAM**, and a Vulkan/OpenGL 4.3+ GPU (or modern Apple Silicon / multi-core CPU with Mesa LLVMpipe for headless Linux nodes).
- **Memory tip:** On 8 GB hosts, render shots one at a time via `--shots s01` and switch `render_profile` to `draft` (`960x540`) before committing to `final` (`1920x1080`). Free PNG frame sequences after assembling the final MP4 if disk space is tight.

## Directory Layout

```text
toi-animation-studio/
├── SKILL.md                          # Master skill instructions + 8-step state machine
├── README.md                         # Setup guide & hardware guidance
├── config/
│   ├── styles.json                   # Locked looks: "3d_stylized" and "2d_drawn"
│   └── render_profiles.json          # "preview", "draft", and "final" render settings
├── references/
│   ├── storytelling_formula.md       # Second-person "What If..." narrative rules
│   ├── camera_and_blocking.md        # Shot grammar, 180° rule, expressions, camera moves
│   └── troubleshooting_checklist.md  # Common Blender/rig/clipping/sync fixes
├── scripts/
│   ├── project_init.py               # Episode scaffolder + project.json state tracker
│   ├── voice_gen.py                  # ElevenLabs / edge-tts / pyttsx3 / espeak + timings.json
│   ├── sfx_synth.py                  # Procedural WAV SFX + ambient bed generator
│   ├── blender_core/
│   │   ├── style_engine.py           # Applies locked 3d_stylized or 2d_drawn shader & lighting
│   │   ├── character_builder.py      # Procedural stylized character + armature + shape keys
│   │   ├── pose_and_act.py           # Reusable animation primitives + envelope lip-sync
│   │   ├── place_library.py          # 7 modular environments (bedroom..dark_void)
│   │   └── render_shot.py            # Headless Blender shot runner (stills or sequences)
│   ├── contact_sheet.py              # Labeled PNG QA grid generator
│   └── assemble_video.py             # FFmpeg muxer (video + voice + SFX + music + subs + dubs)
└── examples/
    └── the_lie_bell/                 # Complete 1-minute reference episode
```

## Quick Install & Optional Python Packages

```bash
# Python helpers (Pillow + numpy required for contact sheets; edge-tts recommended for free voices)
pip install pillow numpy edge-tts requests

# Optional ElevenLabs key (export in shell, never commit)
export ELEVENLABS_API_KEY="your_key_here"
```

Verify tools:

```bash
blender --version
ffmpeg -version
python3 --version
```

## Running the Reference Example (`the_lie_bell`)

```bash
# 1. Generate starter procedural SFX + gentle ambient music bed
python3 scripts/sfx_synth.py --out examples/the_lie_bell/audio/sfx --ambient examples/the_lie_bell/audio/music/ambient_bed.wav --duration 68

# 2. Generate voice lines + exact timings.json (auto picks ElevenLabs -> edge-tts -> pyttsx3 -> espeak)
python3 scripts/voice_gen.py examples/the_lie_bell --provider auto --lang en

# 3. Fast preview stills (start/mid/end keyframe per shot)
blender -b --factory-startup --python scripts/blender_core/render_shot.py -- \
  --project examples/the_lie_bell --profile preview --mode stills

# 4. Build visual QA contact sheet
python3 scripts/contact_sheet.py examples/the_lie_bell

# 5. Inspect examples/the_lie_bell/renders/contact_sheet.png, then render full frames & assemble
blender -b --factory-startup --python scripts/blender_core/render_shot.py -- \
  --project examples/the_lie_bell --profile final --mode sequence
python3 scripts/assemble_video.py examples/the_lie_bell --lang en --subtitles srt
```

## Multi-Language Dub Layout

`voice_gen.py` writes each language into `audio/voice/<lang>/` and `audio/timings_<lang>.json` (with `audio/timings.json` pointing to the default language). Pass `--lang es` (or `--languages en,es` in `assemble_video.py`) to produce separate dubbed MP4s (`output/<id>_es.mp4`) or a single multi-audio-track MKV/MP4 container.

## Coordinate Convention

All Blender modules share one locked coordinate system:
- **`+Z` up**, floor at `Z = 0.0`.
- Characters face **`-Y`** at `rotation_z_deg = 0` (character's left arm is `+X`, right arm is `-X`).
- Modular room backdrops sit around `Y = +2.2` to `+3.0`; cameras live on the **`-Y` side** looking `+Y`.

## Using as an Agent Skill

To install globally for an AI coding agent, copy or symlink `toi-animation-studio/` into your skills directory (for example `~/.agents/skills/toi-animation-studio`).
