"""Overlay Huawei Notes text boxes and inserted images onto the ink-only PDF.

hinote2pdf draws the imported PDF background and the handwriting; the note's
text boxes (elementType 0) and inserted pictures (elementType 1) are skipped.
This script adds them back.

Text geometry in a .hinote is stored as a normalised box (positionX/Y, width,
height) plus a "scale" factor, and the on-device renderer does not map those to
a font size in any way that is documented.  Instead of guessing, every text box
is fitted to the page preview that the note itself stores: the text is rendered
with Microsoft YaHei at a few candidate sizes and slid over the preview image,
keeping the position and size with the best correlation.

Usage:
    python overlay.py NOTE.hinote IN.pdf OUT.pdf [--preview DIR]
"""

import argparse
import io
import os
import re
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from pypdf import PdfReader, PdfWriter
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas as rl_canvas

from hinote2pdf import container

FONT_FILE = r"C:\Windows\Fonts\msyh.ttc"
PX_ADV = 16.6        # preview px per (hw_font_size * scale), measured on the sample
TEXT_INSET = 22.0    # left inset of a text frame at scale 1, preview px
LINE_RATIO = 1.35    # line advance / font size for single-line boxes
SEARCH = 28          # +/- px of correlation search around the computed position
SEARCH_Y = 24
MAX_IMAGE_PX = 1400  # inserted pictures are downscaled to this long side


# ------------------------------------------------------------------ elements

def parse_html(html):
    """(rgb, hw_font_size) of the first styled run in a text element."""
    html = html or ""
    colors = re.findall(r'color ="(#[0-9a-fA-F]{8})"', html)
    sizes = re.findall(r'hw_font size ="([0-9.]+)"', html)
    c = int(colors[0][1:], 16) if colors else 0xFF000000
    return ((c >> 16) & 255, (c >> 8) & 255, c & 255), (float(sizes[0]) if sizes else 0.85)


def text_lines(element):
    raw = (element.get("contentText") or "").replace("\r", "")
    lines = raw.split("\n")
    while lines and not lines[-1].strip():
        lines.pop()
    return lines


class PageGeometry(object):
    """Maps the 675x1080 preview space onto a PDF page."""

    def __init__(self, preview_w, preview_h, page_w, page_h):
        self.pw, self.ph = float(preview_w), float(preview_h)
        self.W, self.H = float(page_w), float(page_h)
        self.sx = self.W / self.pw
        self.sy = self.H / self.ph


def wrap_lines(lines, font, max_w):
    """Break lines that do not fit the text frame, as the note editor does."""
    if not max_w or max_w <= 0:
        return lines
    out = []
    for line in lines:
        if font.getlength(line) <= max_w:
            out.append(line)
            continue
        cur = ""
        for ch in line:
            if cur and font.getlength(cur + ch) > max_w:
                out.append(cur)
                cur = ch
            else:
                cur += ch
        if cur:
            out.append(cur)
    return out


def fit_text(element, gray, preview_size, font_cache):
    """Placement of a text box in preview px: x left edge, first baseline, font size.

    The box in the note is the *unscaled* frame; the device renders the text
    centred vertically in the frame, inset horizontally and scaled by "scale".
    Those relations were measured against the previews of the sample note, and
    a short correlation search against the preview fixes what is left.
    """
    lines = text_lines(element)
    if not lines:
        return None
    color, hw = parse_html(element.get("html"))
    scale = float(element.get("scale") or 1.0)
    fs = PX_ADV * hw * scale
    if fs < 2:
        return None
    W, H = preview_size
    x0 = element["positionX"] * W
    y0 = element["positionY"] * H
    bw = element["width"] * W
    bh = element["height"] * H
    font = font_cache(fs)
    ascent, descent = font.getmetrics()
    lines = wrap_lines(lines, font, bw * scale - 2 * TEXT_INSET * scale)
    # scale-independent left inset of the text frame, in preview px
    x_left = x0 + bw * (1 - scale) / 2 + TEXT_INSET * scale
    lh_ratios = (LINE_RATIO,) if len(lines) == 1 else (1.25, 1.45, 1.7, 2.0)

    dark = (255.0 - np.asarray(gray, dtype=np.float32)) / 255.0
    dark = np.asarray(Image.fromarray((dark * 255).astype(np.uint8)).filter(
        ImageFilter.GaussianBlur(0.9)), dtype=np.float32) / 255.0
    pad = 120
    dark = np.pad(dark, pad)

    best = None
    for ratio in lh_ratios:
        lh = fs * ratio
        block_h = lh * (len(lines) - 1) + ascent + descent
        block_w = max(int(font.getlength(l)) for l in lines) + fs
        mask = Image.new("L", (max(1, int(block_w)), max(1, int(block_h))), 0)
        md = ImageDraw.Draw(mask)
        for i, line in enumerate(lines):
            md.text((0, ascent + i * lh), line, font=font, fill=255, anchor="ls")
        M = np.asarray(mask.filter(ImageFilter.GaussianBlur(0.7)), dtype=np.float32) / 255.0
        Mz = M - M.mean()
        norm_m = np.sqrt((Mz * Mz).sum()) + 1e-6

        base_x = x_left
        base_y = y0 + bh / 2 - block_h / 2

        def score_at(X, Y):
            ix, iy = int(round(X)) + pad, int(round(Y)) + pad
            if ix < 0 or iy < 0 or ix + M.shape[1] >= dark.shape[1] or iy + M.shape[0] >= dark.shape[0]:
                return -1.0
            sub = dark[iy:iy + M.shape[0], ix:ix + M.shape[1]]
            sz = sub - sub.mean()
            return float((Mz * sz).sum() / (norm_m * (np.sqrt((sz * sz).sum()) + 1e-6)))

        bscore, bpos = score_at(base_x, base_y), (base_x, base_y)
        for dx in range(-SEARCH, SEARCH + 1, 4):
            for dy in range(-SEARCH_Y, SEARCH_Y + 1, 4):
                sc = score_at(base_x + dx, base_y + dy)
                if sc > bscore:
                    bscore, bpos = sc, (base_x + dx, base_y + dy)
        for step in (2, 1):
            moved = True
            while moved:
                moved = False
                for ddx in (-step, 0, step):
                    for ddy in (-step, 0, step):
                        if not ddx and not ddy:
                            continue
                        sc = score_at(bpos[0] + ddx, bpos[1] + ddy)
                        if sc > bscore + 1e-4:
                            bscore, bpos, moved = sc, (bpos[0] + ddx, bpos[1] + ddy), True
        if best is None or bscore > best[0]:
            best = (bscore, bpos, lh, ratio)
    if best is None:
        return None
    score, (X, Y), lh, ratio = best
    return {"x": X, "y0": Y + ascent, "fs": fs, "lh": lh, "lines": lines,
            "color": color, "score": score}


def image_element(element, note):
    """(PIL image, angle) for an inserted picture, or None."""
    member = "files/" + os.path.basename(element.get("filePath") or "")
    try:
        data = note.read(member)
        im = Image.open(io.BytesIO(data))
        im.load()
    except Exception:
        return None
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA")
        base = Image.new("RGB", im.size, "white")
        base.paste(im, mask=im.split()[-1])
        im = base
    else:
        im = im.convert("RGB")
    return im, float(element.get("angle") or 0.0)


# ------------------------------------------------------------------ pdf side

def pdf_image(element, note):
    got = image_element(element, note)
    if not got:
        return None
    im, ang = got
    if max(im.size) > MAX_IMAGE_PX:
        k = MAX_IMAGE_PX / float(max(im.size))
        im = im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=90)
    buf.seek(0)
    return buf, im.size, ang


def build_overlay_pdf(note, layouts, page_sizes, pdf_path):
    c = rl_canvas.Canvas(pdf_path, pagesize=(page_sizes[0][0], page_sizes[0][1]))
    for idx, (page, (pw, ph)) in enumerate(zip(note.pages, page_sizes)):
        c.setPageSize((pw, ph))
        geo = layouts[idx]["geo"]
        for item in layouts[idx]["items"]:
            if item["kind"] == "text":
                t = item["fit"]
                c.setFillColorRGB(t["color"][0] / 255., t["color"][1] / 255., t["color"][2] / 255.)
                c.setFont("msyh", t["fs"] * geo.sy)
                for i, line in enumerate(t["lines"]):
                    c.drawString(t["x"] * geo.sx, ph - (t["y0"] + i * t["lh"]) * geo.sy, line)
            else:
                buf, size, ang = item["img"]
                w = item["w"] * geo.sx
                h = item["h"] * geo.sy
                cx, cy = item["cx"] * geo.sx, item["cy"] * geo.sy
                c.saveState()
                c.translate(cx, ph - cy)
                if ang:
                    c.rotate(-ang)
                    dw, dh = h, w
                else:
                    dw, dh = w, h
                c.drawImage(ImageReader(buf), -dw / 2, -dh / 2, dw, dh, mask="auto")
                c.restoreState()
        c.showPage()
    c.save()


# ------------------------------------------------------------------ driver

def collect(note, font_cache, verbose=False):
    layouts = []
    for page in note.pages:
        if not page.thumbnail_file:
            layouts.append({"geo": None, "items": []})
            continue
        thumb = Image.open(io.BytesIO(note.read(page.thumbnail_file)))
        thumb = thumb.convert("RGB")
        gray = thumb.convert("L")
        W, H = thumb.size
        geo = PageGeometry(W, H, 0, 0)      # page size filled in later
        items = []
        for e in page.elements:
            if e.get("elementType") == 0:
                fit = fit_text(e, gray, (W, H), font_cache)
                if fit:
                    items.append({"kind": "text", "fit": fit})
                    if verbose:
                        print("page %d text  score=%.2f fs=%.1f  %r" % (
                            page.number, fit["score"], fit["fs"], fit["lines"][0][:24]))
            elif e.get("elementType") == 1:
                got = pdf_image(e, note)
                if got:
                    buf, size, ang = got
                    items.append({
                        "kind": "image", "img": (buf, size, ang),
                        "w": e["width"] * W, "h": e["height"] * H,
                        "cx": e["positionX"] * W + e["width"] * W / 2,
                        "cy": e["positionY"] * H + e["height"] * H / 2})
        layouts.append({"geo": geo, "items": items, "thumb": thumb, "size": (W, H)})
    return layouts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("note")
    ap.add_argument("pdf")
    ap.add_argument("out")
    ap.add_argument("--preview", help="directory for side-by-side preview PNGs")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args()

    pdfmetrics.registerFont(TTFont("msyh", FONT_FILE, subfontIndex=0))
    cache = {}

    def font_cache(fs):
        key = max(1, int(round(fs)))
        if key not in cache:
            cache[key] = ImageFont.truetype(FONT_FILE, key)
        return cache[key]

    note = container.open_hinote(args.note)
    layouts = collect(note, font_cache, args.verbose)

    reader = PdfReader(args.pdf)
    page_sizes = [(float(p.mediabox.width), float(p.mediabox.height)) for p in reader.pages]
    if len(page_sizes) != len(note.pages):
        print("page count mismatch: pdf=%d note=%d" % (len(page_sizes), len(note.pages)))
        return 1
    for lay, (pw, ph) in zip(layouts, page_sizes):
        lay["geo"].W, lay["geo"].H = pw, ph
        lay["geo"].sx = pw / lay["geo"].pw
        lay["geo"].sy = ph / lay["geo"].ph

    if args.preview:
        os.makedirs(args.preview, exist_ok=True)
    overlay_path = args.out + ".overlay.pdf"
    build_overlay_pdf(note, layouts, page_sizes, overlay_path)

    ov = PdfReader(overlay_path)
    writer = PdfWriter()
    for i, page in enumerate(reader.pages):
        page.merge_page(ov.pages[i])
        writer.add_page(page)
    writer.add_metadata({"/Producer": "hinote2pdf + overlay"})
    with open(args.out, "wb") as f:
        writer.write(f)

    if args.preview:
        for i, lay in enumerate(layouts):
            thumb = lay.get("thumb")
            if thumb is None:
                continue
            W, H = lay["size"]
            layer = Image.new("RGBA", thumb.size, (0, 0, 0, 0))
            d = ImageDraw.Draw(layer)
            for item in lay["items"]:
                if item["kind"] == "text":
                    t = item["fit"]
                    font = font_cache(t["fs"])
                    for j, line in enumerate(t["lines"]):
                        d.text((t["x"], t["y0"] + j * t["lh"]), line, font=font,
                               fill=t["color"] + (255,), anchor="ls")
                else:
                    im = Image.open(io.BytesIO(item["img"][0].getvalue())).convert("RGB")
                    if item["img"][2]:
                        im = im.rotate(-item["img"][2], expand=True, resample=Image.BICUBIC)
                    w = item["w"] if not item["img"][2] else item["h"]
                    h = item["h"] if not item["img"][2] else item["w"]
                    im = im.resize((max(1, int(w)), max(1, int(h))), Image.LANCZOS)
                    layer.alpha_composite(im.convert("RGBA"), (int(item["cx"] - im.width / 2),
                                                               int(item["cy"] - im.height / 2)))
            merged = Image.alpha_composite(thumb.convert("RGBA"), layer).convert("RGB")
            side = Image.new("RGB", (thumb.width * 2 + 8, thumb.height), "white")
            side.paste(thumb, (0, 0))
            side.paste(merged, (thumb.width + 8, 0))
            side.save(os.path.join(args.preview, "page%02d.png" % (i + 1)))

    os.remove(overlay_path)
    print("wrote", args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
