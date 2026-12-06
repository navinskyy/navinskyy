"""Turn a photo into the ASCII portrait used on the profile card.

Run once, locally, whenever the photo changes (the workflow never runs this):

    pip install pillow numpy opencv-python rembg onnxruntime
    python scripts/make_ascii.py path/to/photo.jpg --box 295 825 625 1165 --cols 80 --gamma 1.3

It writes assets/portrait_dark.txt (light glyphs on a dark card: bright = dense)
and assets/portrait_light.txt (dark glyphs on a light card: dark = dense).
The photo itself is not saved in the repo.
"""

import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"

# Characters to pick from, ordered automatically by how much ink each one has.
CANDIDATES = " .,:;'`-~^\"_!+=<>?|/\\()[]{}*ivxlrtcjzoaeusnLJYTCFIZOQ0XUVAKHDSPR#%&$@WMB"
LEVELS = 22
FLOOR = 0.14  # minimum ink inside the subject, so dark clothes still show as a silhouette

# Width / height of one monospace cell on the card (8px font, 4.8 x 9.25 cell).
CELL_ASPECT = 4.8 / 9.25


def ink_ramp(levels: int = LEVELS) -> str:
    """Measure each candidate's ink at 40px and keep `levels` evenly spaced ones."""
    font = ImageFont.truetype(FONT, 40)
    ink = {}
    for ch in CANDIDATES:
        im = Image.new("L", (26, 48), 0)
        ImageDraw.Draw(im).text((1, 0), ch, font=font, fill=255)
        ink[ch] = np.asarray(im, dtype=float).mean()
    ordered = sorted(ink, key=ink.get)
    top = ink[ordered[-1]]
    ramp, used = [], set()
    for i in range(levels):
        target = top * i / (levels - 1)
        ch = min((c for c in ordered if c not in used), key=lambda c: abs(ink[c] - target))
        used.add(ch)
        ramp.append(ch)
    return "".join(sorted(ramp, key=ink.get))


def subject_mask(photo: Image.Image) -> np.ndarray:
    from rembg import new_session, remove

    mask = remove(photo, session=new_session("u2net_human_seg"), only_mask=True)
    return np.asarray(mask, dtype=float) / 255


def tone(gray: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """Stretch the subject's own brightness range to 0..1 and sharpen a little."""
    import cv2

    inside = gray[mask > 0.5]
    lo, hi = np.percentile(inside, 2), np.percentile(inside, 99)
    g = np.clip((gray - lo) / (hi - lo), 0, 1)
    blur = cv2.GaussianBlur(g, (0, 0), 3)
    return np.clip(g + 0.6 * (g - blur), 0, 1)


def to_ascii(values: np.ndarray, inside: np.ndarray, ramp: str, floor: float) -> list[str]:
    """values: 0..1 ink wanted per cell. Cells inside the subject get at least `floor`."""
    v = np.where(inside > 0.5, floor + (1 - floor) * values, 0.0)
    idx = np.clip(np.rint(v * (len(ramp) - 1)), 0, len(ramp) - 1).astype(int)
    lines = ["".join(ramp[i] for i in row).rstrip() for row in idx]
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    pad = min(len(l) - len(l.lstrip()) for l in lines if l.strip())
    return [l[pad:] for l in lines]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("photo")
    ap.add_argument("--box", type=int, nargs=4, metavar=("L", "T", "R", "B"),
                    help="crop box in photo pixels, applied after background removal")
    ap.add_argument("--cols", type=int, default=70)
    ap.add_argument("--gamma", type=float, default=0.85)
    args = ap.parse_args()

    photo = Image.open(args.photo).convert("RGB")
    mask = subject_mask(photo)
    gray = np.asarray(photo.convert("L"), dtype=float) / 255
    if args.box:
        l, t, r, b = args.box
        gray, mask = gray[t:b, l:r], mask[t:b, l:r]

    rows = max(1, round(args.cols * gray.shape[0] / gray.shape[1] * CELL_ASPECT))
    small = lambda a: np.asarray(Image.fromarray((a * 255).astype(np.uint8)).resize(
        (args.cols, rows), Image.LANCZOS), dtype=float) / 255
    toned = small(tone(gray, mask)) ** args.gamma
    inside = small(mask)

    ramp = ink_ramp()
    out = ROOT / "assets"
    out.mkdir(exist_ok=True)
    (out / "portrait_dark.txt").write_text("\n".join(to_ascii(toned, inside, ramp, FLOOR)) + "\n")
    (out / "portrait_light.txt").write_text("\n".join(to_ascii(0.85 * (1 - toned), inside, ramp, FLOOR)) + "\n")
    print(f"ramp {ramp!r}  ->  {args.cols} x {rows}")


if __name__ == "__main__":
    main()
