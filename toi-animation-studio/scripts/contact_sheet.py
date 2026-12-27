#!/usr/bin/env python3
"""Combine rendered shot preview stills into a labeled PNG QA contact sheet."""

from __future__ import annotations

import argparse
import json
import math
import textwrap
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont


def load_font(size: int) -> ImageFont.ImageFont:
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size=size)
            except OSError:
                pass
    return ImageFont.load_default()


def check_frame_health(img: Image.Image) -> tuple[str, tuple[int, int, int]]:
    arr = np.asarray(img.convert("RGB"), dtype=np.float32)
    mean_luma = float(arr.mean())
    std_luma = float(arr.std())
    if mean_luma < 6.0 and std_luma < 5.0:
        return "WARN: NEAR BLACK", (235, 87, 87)
    if mean_luma > 248.0 and std_luma < 5.0:
        return "WARN: BLOWN OUT", (242, 153, 74)
    if std_luma < 8.0:
        return "WARN: LOW CONTRAST", (242, 201, 76)
    return "OK", (82, 196, 125)


def collect_cells(project_dir: Path, storyboard: dict, timings: dict | None, stills_dir: Path) -> list[dict]:
    shot_durations: dict[str, float] = {}
    shot_lines: dict[str, str] = {}
    if timings:
        for b in timings.get("beats", []):
            sid = b.get("shot_id", "")
            shot_durations[sid] = shot_durations.get(sid, 0.0) + float(b.get("duration_sec", 0.0)) + float(
                b.get("pause_after_sec", 0.0)
            )
            txt = b.get("text", "").strip()
            if txt:
                shot_lines[sid] = (shot_lines.get(sid, "") + " " + txt).strip()

    cells = []
    for shot in storyboard.get("shots", []):
        sid = shot["id"]
        dur = shot_durations.get(sid, float(shot.get("duration_sec", 0.0)))
        cam_type = shot.get("camera", {}).get("type", "ms").upper()
        place = shot.get("place", "?")
        tod = shot.get("time_of_day", "day")
        nchars = len(shot.get("characters", []))
        caption = shot.get("caption_override") or shot_lines.get(sid, shot.get("notes", ""))

        matches = sorted(stills_dir.glob(f"{sid}_*.png"))
        if not matches:
            single = stills_dir / f"{sid}.png"
            if single.exists():
                matches = [single]

        if not matches:
            cells.append(
                {
                    "shot_id": sid,
                    "tag": "MISSING",
                    "image_path": None,
                    "meta": f"{sid}  |  {place} ({tod})  |  {cam_type}  |  {dur:.1f}s  |  {nchars}ch",
                    "caption": caption,
                }
            )
        else:
            for p in matches:
                tag = p.stem.replace(f"{sid}_", "") if p.stem != sid else "mid"
                cells.append(
                    {
                        "shot_id": sid,
                        "tag": tag,
                        "image_path": p,
                        "meta": f"{sid} [{tag}]  |  {place} ({tod})  |  {cam_type}  |  {dur:.1f}s",
                        "caption": caption,
                    }
                )
    return cells


def main() -> int:
    parser = argparse.ArgumentParser(description="Build a labeled visual review contact sheet PNG.")
    parser.add_argument("project_dir", help="Episode folder path.")
    parser.add_argument("--stills-dir", default=None, help="Directory with rendered preview stills.")
    parser.add_argument("--out", default=None, help="Output PNG path (default: renders/contact_sheet.png).")
    parser.add_argument("--cols", type=int, default=3, help="Number of grid columns (default: 3).")
    parser.add_argument("--tile-width", type=int, default=480, help="Preview tile width in pixels.")
    parser.add_argument("--only-mid", action="store_true", help="Show only one representative frame per shot.")
    args = parser.parse_args()

    project_dir = Path(args.project_dir).resolve()
    project = json.loads((project_dir / "project.json").read_text(encoding="utf-8"))
    storyboard = json.loads((project_dir / project["paths"]["storyboard"]).read_text(encoding="utf-8"))
    timings_path = project_dir / project["paths"].get("timings", "audio/timings.json")
    timings = json.loads(timings_path.read_text(encoding="utf-8")) if timings_path.exists() else None

    stills_dir = Path(args.stills_dir) if args.stills_dir else project_dir / "renders" / "stills"
    out_path = Path(args.out) if args.out else project_dir / project["paths"].get("contact_sheet", "renders/contact_sheet.png")
    out_path.parent.mkdir(parents=True, exist_ok=True)

    cells = collect_cells(project_dir, storyboard, timings, stills_dir)
    if args.only_mid:
        seen: dict[str, dict] = {}
        for c in cells:
            sid = c["shot_id"]
            if sid not in seen or "mid" in c["tag"] or "050" in c["tag"]:
                seen[sid] = c
        cells = list(seen.values())

    if not cells:
        print("ERROR: No shots found in storyboard.json.")
        return 1

    aspect = project.get("aspect_ratio", "16:9")
    aw, ah = (16, 9) if aspect == "16:9" else (9, 16) if aspect == "9:16" else (1, 1)
    tile_w = args.tile_width
    tile_h = int(round(tile_w * ah / aw))
    tile_h = min(tile_h, 520) if aspect == "9:16" else tile_h
    label_h = 68
    pad = 18
    header_h = 74
    cols = max(1, min(args.cols, len(cells)))
    rows = int(math.ceil(len(cells) / float(cols)))

    canvas_w = pad + cols * (tile_w + pad)
    canvas_h = header_h + pad + rows * (tile_h + label_h + pad)
    canvas = Image.new("RGB", (canvas_w, canvas_h), (20, 22, 28))
    draw = ImageDraw.Draw(canvas)

    font_title = load_font(24)
    font_meta = load_font(13)
    font_cap = load_font(12)
    font_badge = load_font(11)

    title = project.get("title", project_dir.name)
    style = project.get("style", "?")
    total_dur = timings.get("total_duration_sec", 0.0) if timings else sum(
        float(s.get("duration_sec", 0.0)) for s in storyboard.get("shots", [])
    )
    draw.rectangle([0, 0, canvas_w, header_h], fill=(28, 32, 42))
    draw.text(
        (pad, 16),
        f"CONTACT SHEET  —  {title}",
        fill=(244, 245, 247),
        font=font_title,
    )
    draw.text(
        (pad, 46),
        f"Style: {style}  |  Aspect: {aspect}  |  Shots: {len(storyboard.get('shots', []))}  |  Panels: {len(cells)}  |  Runtime: {total_dur:.1f}s",
        fill=(170, 178, 194),
        font=font_meta,
    )

    warnings = 0
    for idx, cell in enumerate(cells):
        r = idx // cols
        c = idx % cols
        x0 = pad + c * (tile_w + pad)
        y0 = header_h + pad + r * (tile_h + label_h + pad)

        draw.rectangle([x0 - 1, y0 - 1, x0 + tile_w + 1, y0 + tile_h + label_h + 1], fill=(32, 36, 46), outline=(56, 62, 78))

        if cell["image_path"] and cell["image_path"].exists():
            img = Image.open(cell["image_path"]).convert("RGB")
            status_text, badge_color = check_frame_health(img)
            if status_text != "OK":
                warnings += 1
            # Fit cleanly preserving aspect ratio
            img.thumbnail((tile_w, tile_h), Image.Resampling.LANCZOS)
            ix = x0 + (tile_w - img.width) // 2
            iy = y0 + (tile_h - img.height) // 2
            draw.rectangle([x0, y0, x0 + tile_w, y0 + tile_h], fill=(10, 11, 15))
            canvas.paste(img, (ix, iy))
        else:
            warnings += 1
            status_text, badge_color = "MISSING", (235, 87, 87)
            draw.rectangle([x0, y0, x0 + tile_w, y0 + tile_h], fill=(40, 24, 28))
            draw.text((x0 + 18, y0 + tile_h // 2 - 10), f"MISSING: {cell['shot_id']}", fill=(245, 130, 130), font=font_title)

        # Status badge top-right
        bw = 112 if "WARN" in status_text else 68 if status_text == "MISSING" else 36
        bx0 = x0 + tile_w - bw - 8
        by0 = y0 + 8
        draw.rounded_rectangle([bx0, by0, bx0 + bw, by0 + 20], radius=4, fill=badge_color)
        draw.text((bx0 + 7, by0 + 4), status_text, fill=(14, 16, 20), font=font_badge)

        # Metadata strip
        ly = y0 + tile_h + 7
        draw.text((x0 + 8, ly), cell["meta"], fill=(240, 204, 116), font=font_meta)
        wrapped = textwrap.wrap(cell["caption"] or "", width=max(24, tile_w // 7))[:2]
        for li, line in enumerate(wrapped):
            draw.text((x0 + 8, ly + 20 + li * 16), line, fill=(214, 220, 232), font=font_cap)

    canvas.save(out_path, format="PNG")
    print(f"Saved contact sheet: {out_path} ({canvas_w}x{canvas_h}, {len(cells)} panels, {warnings} warnings)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
