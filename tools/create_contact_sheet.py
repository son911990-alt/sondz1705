"""Create the Step 5.5 contact sheet from rendered slide PNGs."""
from pathlib import Path
from PIL import Image, ImageOps, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
render_dir = ROOT / "output" / "step5_5_rendered"
files = sorted(render_dir.glob("slide-*.png"))
if len(files) != 15:
    raise SystemExit(f"Expected 15 rendered slide PNGs, found {len(files)}")
thumb_w, thumb_h, gap, label_h = 480, 270, 18, 28
cols, rows = 3, 5
canvas = Image.new("RGB", (cols * thumb_w + (cols + 1) * gap, rows * (thumb_h + label_h) + (rows + 1) * gap), "#e9eef0")
draw = ImageDraw.Draw(canvas)
for i, path in enumerate(files):
    with Image.open(path) as im:
        thumb = ImageOps.fit(im.convert("RGB"), (thumb_w, thumb_h))
    x = gap + (i % cols) * (thumb_w + gap)
    y = gap + (i // cols) * (thumb_h + label_h + gap)
    canvas.paste(thumb, (x, y))
    draw.text((x + 6, y + thumb_h + 6), f"SLIDE {i + 1:02d}", fill="#172b32")
out = render_dir / "STEP5_5_CONTACT_SHEET.jpg"
canvas.save(out, quality=92)
print(out)
