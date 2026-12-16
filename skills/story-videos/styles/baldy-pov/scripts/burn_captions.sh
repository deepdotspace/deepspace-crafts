#!/usr/bin/env bash
# burn_captions.sh — burn CLEAN CAPS subtitles onto a finished video from an .srt.
# Explainer-style but PLATELESS: bold WHITE text, black OUTLINE + soft drop shadow,
# bottom-centre. No paper, NO background box.
# Text is forced to UPPERCASE (Unicode-aware via python3) unless --no-caps.
# Exact timing from the .srt, zero jitter.
#
# Each cue is drawn as a transparent PNG with Pillow and overlaid with ffmpeg for
# exactly its time window, so ffmpeg needs no libass or drawtext.
#
# Sizing keeps the old subtitle-grid units: values are fractions of 288 of the frame
# height, so fontsize 13 ≈ 4.5% of frame height (small) and marginv 34 ≈ bottom 12%.
# Do NOT pass marginv ≥ 90 — that parks captions mid-frame.
#
# Usage:
#   scripts/burn_captions.sh --in video.mp4 --srt caps.srt --out final_subbed.mp4
#     [--font /path/Bold.ttf] [--fontsdir DIR] [--fontsize 13] [--marginv 34]
#     [--outline 2] [--shadow 1] [--no-caps]
#
# Font: --font, else the first bold .ttf/.otf in --fontsdir or scripts/fonts/ (for
# example TikTokSans-Bold.ttf, SIL OFL), else a system bold sans (Arial Bold, DejaVu
# Sans Bold, Liberation Sans Bold).
# Requires: ffmpeg, ffprobe, python3 with Pillow.
set -euo pipefail

IN=""; SRT=""; OUT="final_subbed.mp4"; FONT=""; FONTSDIR=""; FSIZE=13; MV=34; OUTLINE=2; SHADOW=1; NOCAPS=0
while [[ $# -gt 0 ]]; do
  case "$1" in
    --in) IN="$2"; shift 2 ;;
    --srt) SRT="$2"; shift 2 ;;
    --out) OUT="$2"; shift 2 ;;
    --font) FONT="$2"; shift 2 ;;
    --fontsdir) FONTSDIR="$2"; shift 2 ;;
    --fontsize) FSIZE="$2"; shift 2 ;;
    --marginv) MV="$2"; shift 2 ;;
    --outline) OUTLINE="$2"; shift 2 ;;
    --shadow) SHADOW="$2"; shift 2 ;;
    --no-caps) NOCAPS=1; shift ;;
    -h|--help) grep '^#' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "unknown arg: $1" >&2; exit 1 ;;
  esac
done
[[ -n "$IN"  && -f "$IN"  ]] || { echo "ERROR: --in video not found" >&2; exit 1; }
[[ -n "$SRT" && -f "$SRT" ]] || { echo "ERROR: --srt file not found" >&2; exit 1; }
for b in ffmpeg ffprobe python3; do command -v "$b" >/dev/null 2>&1 || { echo "ERROR: '$b' not found" >&2; exit 1; }; done
python3 -c 'import PIL' 2>/dev/null || { echo "ERROR: Pillow is required (pip install Pillow)" >&2; exit 1; }

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
[[ -z "$FONTSDIR" && -d "$SCRIPT_DIR/fonts" ]] && FONTSDIR="$SCRIPT_DIR/fonts"
DIMS="$(ffprobe -v error -select_streams v:0 -show_entries stream=width,height -of csv=p=0 "$IN")"

TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
python3 - "$SRT" "$TMP" "${DIMS%%,*}" "${DIMS##*,}" "$FONT" "$FONTSDIR" "$FSIZE" "$MV" "$OUTLINE" "$SHADOW" "$NOCAPS" <<'PY'
import re
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

srt, tmp, W, H, font, fontsdir, fsize, mv, outline, shadow, nocaps = sys.argv[1:]
W, H = int(W), int(H)
unit = H / 288
size, margin = round(float(fsize) * unit), round(float(mv) * unit)
stroke, drop = max(1, round(float(outline) * unit)), round(float(shadow) * unit)

candidates = [font] if font else []
if fontsdir and Path(fontsdir).is_dir():
    files = sorted(p for p in Path(fontsdir).iterdir() if p.suffix.lower() in (".ttf", ".otf"))
    candidates += [str(p) for p in files if "bold" in p.name.lower()] + [str(p) for p in files]
candidates += ["/System/Library/Fonts/Supplemental/Arial Bold.ttf",
               "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
               "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
               "C:/Windows/Fonts/arialbd.ttf"]
path = next((c for c in candidates if c and Path(c).is_file()), None)
if path is None:
    sys.exit("ERROR: no bold font found; pass --font /path/to/Bold.ttf")
face = ImageFont.truetype(path, size)

def seconds(stamp):
    h, m, rest = stamp.strip().replace(",", ".").split(":")
    return int(h) * 3600 + int(m) * 60 + float(rest)

def wrap(text):
    draw = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    words, lines, line = text.split(), [], ""
    for word in words:
        trial = f"{line} {word}".strip()
        if line and draw.textlength(trial, font=face) > W * 0.88:
            lines.append(line)
            line = word
        else:
            line = trial
    return "\n".join(lines + [line])

blocks = re.split(r"\n\s*\n", Path(srt).read_text(encoding="utf-8", errors="replace").strip())
filters, last = [], "0:v"
for index, block in enumerate(blocks, start=1):
    rows = [r for r in block.splitlines() if r.strip()]
    timing = next((r for r in rows if "-->" in r), None)
    if timing is None:
        continue
    text = " ".join(rows[rows.index(timing) + 1:]).strip()
    if not text:
        continue
    text = wrap(text if nocaps == "1" else text.upper())
    start, end = (seconds(t) for t in timing.split("-->"))
    probe = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    left, top, right, bottom = probe.multiline_textbbox((0, 0), text, font=face, stroke_width=stroke, align="center")
    pad = stroke + drop * 2 + 4
    w, h = int(right - left) + pad * 2, int(bottom - top) + pad * 2
    cue = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    if drop:
        shade = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(shade).multiline_text((pad - left + drop, pad - top + drop), text, font=face, fill=(0, 0, 0, 150),
                                             stroke_width=stroke, stroke_fill=(0, 0, 0, 150), align="center")
        cue = Image.alpha_composite(cue, shade.filter(ImageFilter.GaussianBlur(max(1, drop))))
    ImageDraw.Draw(cue).multiline_text((pad - left, pad - top), text, font=face, fill=(255, 255, 255, 255),
                                       stroke_width=stroke, stroke_fill=(0, 0, 0, 255), align="center")
    png = Path(tmp) / f"cue{index:04d}.png"
    cue.save(png)
    label = f"v{index}"
    filters.append(f"[{last}][{len(filters) + 1}:v]overlay=x=(W-w)/2:y=H-h-{margin}:"
                   f"enable='between(t,{start:.3f},{end:.3f})'[{label}]")
    last = label
if not filters:
    sys.exit("ERROR: the .srt has no captions")
filters[-1] = filters[-1].rsplit("[", 1)[0] + "[out]"
(Path(tmp) / "graph.txt").write_text(";\n".join(filters))
PY
INPUTS=(); for png in "$TMP"/cue*.png; do INPUTS+=(-i "$png"); done
CANDIDATE="$TMP/captioned.mp4"
ffmpeg -y -loglevel error -i "$IN" "${INPUTS[@]}" -filter_complex "$(cat "$TMP/graph.txt")" -map "[out]" -map 0:a? \
  -c:v libx264 -preset veryfast -crf 20 -pix_fmt yuv420p -c:a copy -movflags +faststart "$CANDIDATE"
mv "$CANDIDATE" "$OUT"
echo "DONE -> $OUT  ($(ls "$TMP"/cue*.png 2>/dev/null | wc -l | tr -d ' ') captions, no plate)"
