# Storytelling Formula: Second-Person "What If..." Shorts

Great 45–90 second animated "What If..." stories feel immediately personal, escalate in clear visual beats, and end on an emotional echo rather than a generic punchline.

## 1. The 5-Beat Arc (60-Second Template)

| Window | Act | Purpose | Viewer Feeling |
|--------|-----|---------|----------------|
| **0:00 – 0:06** | **Hook** | Second-person premise + one unforgettable object/rule ("What if...") | Curiosity & instant recognition |
| **0:06 – 0:18** | **Fun / Benefit** | Show the small, relatable perks first so the viewer thinks *"I'd want that!"* | Amusement, delight |
| **0:18 – 0:34** | **Escalation / Crack** | The rule turns inconvenient—friends, school, work, polite white lies start triggering it | Unease, growing tension |
| **0:34 – 0:49** | **Emotional Turn** | One quiet, high-stakes moment with someone the hero loves. Minimal words; let the sound cue do the work | Heartbreak / dread |
| **0:49 – 1:00** | **Mirror Ending** | Flip the premise back onto *"you"* (a self-lie, a choice, or a quiet silence) and leave a resonant final line | Lingering thought (comment/replay trigger) |

## 2. Rule of the Hook (First 3 Seconds)

- Start in **second person ("you" / "your")** within the first 5 words.
- Name **one concrete, sensory trigger** you can both *see* and *hear*: a brass bell chime, a shadow that lags behind, a floating number, a red thread.
- Pair the opening sentence with **visual proof** before second 4 (e.g., macro close-up of the bell ringing right as the narrator finishes the word *"rings"*).
- Cut throat-clearing intros (*"Hey guys, imagine this..."* kills retention immediately).

## 3. Pacing & Word Budget

- Target **2.3–2.6 words/second** for emotional storytelling (slower than hype voiceovers; leaves space for SFX chimes and pauses!).
  - 60 seconds ≈ **135–155 spoken words** plus **3–5 seconds of intentional silence/SFX beats**.
- Alternate **sentence length**:
  - Fast montage beats: 6–10 words per line.
  - Emotional turn: short, blunt fragments (3–6 words) followed by a `0.5s–0.9s` pause (`pause_after_sec`).
- One **new visual state every 3.5–5.5 seconds** (cut, location shift, prop reveal, or clear expression change). Never hold one static frame for 10 seconds.

## 4. Writing for Animation (Show, Don't Explain)

- Give every lie, rule, or consequence a **physical beat**: a slumped shoulder, a trembling coffee mug, a ring ripple, a turned head, a widening pupil.
- Use **dialogue sparingly** (1–3 crisp spoken lines from side characters) to break up narration and add contrast in voice timbre.
- **Echo motif**: reuse the *exact same SFX* three times with different meaning:
  1. First ring → magical novelty (bright chime).
  2. Second/third ring → social awkwardness (rapid double ring in public).
  3. Final ring → emotional gut punch (same bell, followed immediately by silence + `heartbreak_chord`).

## 5. Multi-Language Adaptation Tip

When filling `line_i18n`, preserve **beat intent and emotional pause** rather than translating word-for-word. Re-run `voice_gen.py --lang <code>` so every shot automatically adjusts to the dubbed track's exact duration—never squeeze fast speech into fixed English timings.

## 6. Script Checklist Before Step 4

- [ ] Does the first line name a concrete visual/audio rule in second person?
- [ ] Is there an obvious *"Oh cool"* moment before the *"Oh no"* turn?
- [ ] Are there at least two **distinct places** so the world feels lived in?
- [ ] Is there one **quiet pause** where SFX + facial expression carry the emotion?
- [ ] Does the last line twist or mirror the premise so viewers rewatch or comment?
