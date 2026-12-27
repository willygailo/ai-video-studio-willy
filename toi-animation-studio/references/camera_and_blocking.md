# Camera, Blocking & Expression Grammar

All shots in `toi-animation-studio` follow one locked coordinate system: **`+Z` up**, ground at `Z = 0`, characters face **`-Y`** at `rotation_z_deg = 0`, backdrops sit behind at `Y = +2.2..+3.0`, and cameras live on the **`-Y` side** looking `+Y`.

## 1. Shot Types & Lens Guide

| Type | Code | Framing | Typical Lens (mm) | Typical Distance | Best For |
|------|------|---------|-------------------|------------------|----------|
| Extreme Close-Up | `ecu` | Prop/eye/bell filling frame | 70–85 | 0.55–0.9 m | Hook object, bell chime, tear/pupil |
| Close-Up | `cu` | Head & shoulders | 55–70 | 1.1–1.5 m | Emotional reaction, quiet line |
| Medium Close-Up | `mcu` | Chest up | 45–55 | 1.5–2.1 m | Narration beats, dialogue |
| Medium Shot | `ms` | Waist/hips up | 35–45 | 2.2–3.0 m | Gestures, holding props, walk-ins |
| Two-Shot | `two_shot` | Two characters framed together | 32–42 | 2.5–3.4 m | Conversations, tension, contrast |
| Over-the-Shoulder | `ots` | Foreground shoulder, focused speaker | 45–55 | 1.8–2.4 m | Confrontations, revealing a lie |
| Wide Shot | `ws` | Full body + environment | 24–32 | 3.4–4.8 m | Establishing place, lonely void finale |

For **9:16 vertical** output, pull camera distance back by **1.25×–1.4×** (or widen lens by ~8 mm) so shoulders and props don't crop off the left/right edges.

## 2. The 180-Degree Rule & Eye-Line

- In a two-character conversation, draw an imaginary line between Character A (left, `-X`) and Character B (right, `+X`).
- Keep **every camera on the `-Y` side** of that line so Character A always looks right (`+X` / `rotation_z_deg ≈ +55°..+75°`) and Character B always looks left (`-X` / `rotation_z_deg ≈ -55°..-75°`).
- Never jump to the `+Y` side mid-scene without a neutral establishing cut or moving camera visibly across.
- Set `look_at` on each character to either the other character's name (eye-line lock!), `"camera"` (for direct second-person narration / mirror endings), or an `[x, y, z]` world point (e.g., looking down at the brass bell pendant).

## 3. Camera Moves (`camera.move.kind`)

Match move energy to emotional state:
- `static`: deadpan comedy, awkward silence, heartbreak pause.
- `push_in`: growing dread, realization, secret reveal (move 0.2–0.5 m closer smoothly with ease-in-out).
- `pull_out`: isolation, loneliness, final twist (great for `dark_void` ending).
- `pan`: reveal a second character or ringing prop just off-frame.
- `orbit_slow`: magical hero object intro (keep arc ≤ 18° so walls never clip).
- `handheld_subtle`: panic, lie-storm climax (small sinusoidal drift, amplitude ≤ 0.02 m — never nauseating).

## 4. Safe Headroom & Rule of Thirds

- Place eyes near the **upper third** of the frame (`Z ≈ 1.45–1.55 m` for standing hero of height `1.65 m`).
- In `mcu`/`cu` shots, leave 10–15% headroom above the top of hair (`+0.20 m` above head center); don't slice hair tufts at the top border.
- When `hold_prop` is raised (bell, mug, phone), keep it off-center so it never hides the eyes or mouth during lip-sync.

## 5. Expression Keys (`pose_and_act.py`)

| Expression | Brows | Eyes / Lids | Mouth Shape Key | Best Paired Action |
|------------|-------|-------------|-----------------|--------------------|
| `neutral` | Level | Open | Neutral closed | `idle_breathe`, `blink` |
| `curious` | One slightly raised, tilted | Slightly wide | Slight soft line | `head_turn` (±8° tilt) |
| `happy` | Gently lifted | Soft lower squint | `smile` (0.85) | `wave`, `idle_breathe` |
| `shock` | High & arched | Wide + smaller pupils | `o_shape` (0.8) + `jaw_open` (0.3) | `shock` recoil |
| `worried` | Inner corners up | Slightly narrowed | `frown` (0.45) | `head_turn` downward |
| `sad` | Drooped inward | Half-lidded | `frown` (0.8) | `sad_slump` |
| `angry` | Steep V downward | Narrowed | `wide` (0.4) + `frown` (0.6) | `point` |
| `smirk` | One brow lifted | Relaxed | `smirk` (0.9) | slight yaw away |

Layer **idle breathing** + **natural blinks** (every 2.5–4.0 s) on every shot, and never trigger a blink on the exact peak frame of a `shock` beat.
