"""Optional PNG cards (Pillow). Without Pillow or a TTF font every function returns None."""
import io
import os

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    Image = ImageDraw = ImageFont = None

FONT_DIRS = [
    "/usr/share/fonts/truetype/dejavu",
    "/usr/share/fonts/TTF",
    "/usr/share/fonts/dejavu",
    "/usr/share/fonts/dejavu-sans-fonts",
    "/usr/share/fonts/liberation",
    "/usr/share/fonts/truetype/liberation",
]
REG = ["DejaVuSans.ttf", "LiberationSans-Regular.ttf"]
BOLD = ["DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf"]
BG, FG, MUTED = (17, 24, 39), (243, 244, 246), (156, 163, 175)


def available():
    return Image is not None and _font_path(REG) is not None


def _font_path(names):
    extra = os.environ.get("STUDY_FONT_DIR") or os.environ.get("RHCSA_FONT_DIR")
    for directory in ([extra] if extra else []) + FONT_DIRS:
        for name in names:
            path = os.path.join(directory, name)
            if os.path.exists(path):
                return path
    return None


def _font(bold, size):
    return ImageFont.truetype(_font_path(BOLD if bold else REG) or _font_path(REG), size)


def _wrap(draw, text, font, width, max_lines):
    words, lines, cur = str(text).split(), [], ""
    for w in words:
        cand = (cur + " " + w).strip()
        if draw.textlength(cand, font=font) <= width:
            cur = cand
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = lines[-1].rstrip(" .,;") + "…"
    return lines


def _png(img):
    buf = io.BytesIO()
    img.save(buf, "PNG", optimize=True)
    return buf.getvalue()


def card(title, domain_label, color, difficulty_n, minutes, subtitle="", header="STUDY LAB · DAILY CHALLENGE"):
    """800x420 PNG bytes or None when Pillow/fonts are unavailable."""
    if not available():
        return None
    w, h = 800, 420
    img = Image.new("RGB", (w, h), BG)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, 18, h], fill=color)
    d.rectangle([0, 0, w, 8], fill=color)
    d.text((56, 40), str(header)[:60], font=_font(True, 22), fill=MUTED)
    tf = _font(True, 40)
    y = 96
    for line in _wrap(d, title, tf, w - 112, 3):
        d.text((56, y), line, font=tf, fill=FG)
        y += 54
    pf = _font(True, 24)
    tw = d.textlength(domain_label, font=pf)
    d.rounded_rectangle([56, 300, 56 + tw + 40, 348], radius=24, fill=color)
    d.text((76, 308), domain_label, font=pf, fill=(255, 255, 255))
    sf = _font(False, 30)
    n = max(0, min(3, int(difficulty_n or 0)))
    stars = "★" * n + "☆" * (3 - n)
    d.text((56, 366), stars, font=sf, fill=color)
    d.text((170, 370), f"~{minutes} min" + (f"  ·  {subtitle}" if subtitle else ""), font=_font(False, 24), fill=MUTED)
    return _png(img)


def weekly_chart(rows, title="STUDY LAB · Objectives covered"):
    """rows: [(label, covered, total, (r, g, b))]. Returns PNG bytes or None."""
    if not available() or not rows:
        return None
    w, row_h, top = 800, 44, 90
    h = top + row_h * len(rows) + 30
    img = Image.new("RGB", (w, h), BG)
    d = ImageDraw.Draw(img)
    d.text((32, 28), str(title)[:64], font=_font(True, 24), fill=FG)
    lf, vf = _font(False, 20), _font(True, 20)
    x0, x1 = 260, w - 110
    for i, (label, cov, total, color) in enumerate(rows):
        y = top + i * row_h
        d.text((32, y + 6), str(label)[:26], font=lf, fill=FG)
        d.rounded_rectangle([x0, y + 4, x1, y + 32], radius=8, fill=(31, 41, 55))
        pct = cov / total if total else 0
        if pct > 0:
            d.rounded_rectangle([x0, y + 4, x0 + max(16, int((x1 - x0) * pct)), y + 32], radius=8, fill=color)
        d.text((x1 + 14, y + 6), f"{cov}/{total}", font=vf, fill=MUTED)
    return _png(img)
