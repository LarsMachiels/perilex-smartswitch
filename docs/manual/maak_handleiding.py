"""Maakt de gebruiksaanwijzing van de MoreSense Smart Ventilatie Switch als PDF (reportlab).

Gebruik:  python maak_handleiding.py
Uitvoer:  ../MoreSense_SmartSwitch_Gebruiksaanwijzing_v<FIRMWARE>.pdf

Schermafbeeldingen staan in source/shots/. Pas de teksten hieronder aan als de firmware
verandert; ze horen bij firmware/smartswitch/smartswitch.ino (FIRMWARE_VERSION).
Benodigd: pip install reportlab. Lettertype: DejaVu Sans (C:\\Windows\\Fonts of ./fonts).
"""
import os

from reportlab.graphics.shapes import (Circle, Drawing, Group, Image as GImage, Line, Path, Polygon, Rect,
                                       String)
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Frame, Image, KeepTogether, NextPageTemplate,
                                PageBreak, PageTemplate, Paragraph, Preformatted, Spacer, Table,
                                TableStyle)
from reportlab.platypus.tableofcontents import TableOfContents

FIRMWARE = "1.1.83"
DATUM = "december 2026"
HERE = os.path.dirname(os.path.abspath(__file__))
SHOTS = os.path.join(HERE, "source", "shots")
OUT = os.path.join(HERE, "..", f"MoreSense_SmartSwitch_Gebruiksaanwijzing_v{FIRMWARE}.pdf")
HA_YAML = os.path.join(HERE, "..", "homeassistant", "smartswitch_rest.yaml")   # ook als bijlage in de PDF

# ---------- lettertypen ----------
FONT_DIRS = [os.path.join(HERE, "fonts"), os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts"),
             "/usr/share/fonts/truetype/dejavu"]


def font(name):
    for d in FONT_DIRS:
        p = os.path.join(d, name)
        if os.path.exists(p):
            return p
    raise FileNotFoundError(f"Lettertype {name} niet gevonden in {FONT_DIRS}")


pdfmetrics.registerFont(TTFont("Body", font("DejaVuSans.ttf")))
pdfmetrics.registerFont(TTFont("Body-Bold", font("DejaVuSans-Bold.ttf")))
pdfmetrics.registerFont(TTFont("Body-Italic", font("DejaVuSans-Oblique.ttf")))
pdfmetrics.registerFont(TTFont("Body-BoldItalic", font("DejaVuSans-BoldOblique.ttf")))
pdfmetrics.registerFont(TTFont("Mono", font("DejaVuSansMono.ttf")))
pdfmetrics.registerFontFamily("Body", normal="Body", bold="Body-Bold", italic="Body-Italic",
                              boldItalic="Body-BoldItalic")

# ---------- kleuren ----------
ACCENT = colors.HexColor("#1E5F74")       # petrol
ACCENT_LIGHT = colors.HexColor("#E8F1F4")
INK = colors.HexColor("#222222")
MUTED = colors.HexColor("#5F6B73")
LINE = colors.HexColor("#D5DBE0")
ROW_ALT = colors.HexColor("#F3F7F8")
CODE_BG = colors.HexColor("#F4F5F7")
BOX = {
    "warn": (colors.HexColor("#FDECEC"), colors.HexColor("#C0392B")),
    "info": (colors.HexColor("#FFF8E1"), colors.HexColor("#E0A100")),
    "tip": (colors.HexColor("#E8F4EC"), colors.HexColor("#2E8B57")),
}
SPEED_COL = {"UIT": colors.HexColor("#BDC3C7"), "Laag": colors.HexColor("#A9DFBF"),
             "Midden": colors.HexColor("#52BE80"), "Hoog": colors.HexColor("#1E8449")}

# ---------- stijlen ----------
body = ParagraphStyle("body", fontName="Body", fontSize=9.6, leading=14, textColor=INK, spaceAfter=6)
small = ParagraphStyle("small", parent=body, fontSize=8.8, leading=12, textColor=MUTED)
caption = ParagraphStyle("caption", parent=body, fontName="Body-Italic", fontSize=8, leading=10.5,
                         textColor=MUTED, alignment=1, spaceAfter=0)
cell = ParagraphStyle("cell", parent=body, fontSize=8.8, leading=12, spaceAfter=0)
cellh = ParagraphStyle("cellh", parent=cell, fontName="Body-Bold", textColor=colors.white)
h1 = ParagraphStyle("h1", fontName="Body-Bold", fontSize=17, leading=21, textColor=ACCENT,
                    spaceBefore=12, spaceAfter=8, keepWithNext=1)
h2 = ParagraphStyle("h2", fontName="Body-Bold", fontSize=12.5, leading=16, textColor=ACCENT,
                    spaceBefore=10, spaceAfter=5, keepWithNext=1)
h3 = ParagraphStyle("h3", fontName="Body-Bold", fontSize=9.8, leading=13, textColor=INK,
                    spaceBefore=6, spaceAfter=3, keepWithNext=1)
bullet = ParagraphStyle("bullet", parent=body, leftIndent=12, bulletIndent=2, spaceAfter=3)
step = ParagraphStyle("step", parent=body, leftIndent=18, bulletIndent=0, spaceAfter=4)
code = ParagraphStyle("code", fontName="Mono", fontSize=8.2, leading=11, textColor=colors.black)
toc1 = ParagraphStyle("toc1", parent=body, fontName="Body-Bold", fontSize=9.6, leading=13, spaceBefore=4,
                      spaceAfter=0)
toc2 = ParagraphStyle("toc2", parent=body, fontSize=8.8, leading=12, leftIndent=14, spaceAfter=0)

PAGE_W, PAGE_H = A4
MARGIN_L = MARGIN_R = 22 * mm
CONTENT_W = PAGE_W - MARGIN_L - MARGIN_R


def C(t, size=8.6):
    """Inline code (topics, adressen, waarden)."""
    return f"<font name='Mono' size='{size}'>{t}</font>"


def E(name, entity):
    """Naam + entiteit-ID in de entiteitentabel."""
    return f"{name}<br/>{C(entity, 6.6)}"


def P(t, s=body):
    return Paragraph(t, s)


def bullets(items):
    return [Paragraph(t, bullet, bulletText="\u2022") for t in items]


def steps(items, start=1):
    return [Paragraph(t, step, bulletText=f"{i}.") for i, t in enumerate(items, start)]


def box(title, text, kind="tip"):
    bg, fg = BOX[kind]
    t = Table([[Paragraph(f"<b>{title}</b> {text}", cell)]], colWidths=[CONTENT_W])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), bg),
        ("LINEBEFORE", (0, 0), (0, -1), 3, fg),
        ("LEFTPADDING", (0, 0), (-1, -1), 9), ("RIGHTPADDING", (0, 0), (-1, -1), 9),
        ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    return KeepTogether([Spacer(1, 3), t, Spacer(1, 6)])


def table(rows, widths, header=True):
    data = [[Paragraph(str(c), cellh if (header and r == 0) else cell) for c in row]
            for r, row in enumerate(rows)]
    total = sum(widths)
    t = Table(data, colWidths=[w / total * CONTENT_W for w in widths], repeatRows=1 if header else 0)
    style = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LINEBELOW", (0, 0), (-1, -1), 0.5, LINE),
        ("LEFTPADDING", (0, 0), (-1, -1), 6), ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]
    if header:
        style += [("BACKGROUND", (0, 0), (-1, 0), ACCENT)]
        for r in range(2, len(rows), 2):
            style.append(("BACKGROUND", (0, r), (-1, r), ROW_ALT))
    t.setStyle(TableStyle(style))
    return KeepTogether([t, Spacer(1, 8)]) if len(rows) <= 8 else t


def codeblock(text):
    t = Table([[Preformatted(text.strip("\n"), code)]], colWidths=[CONTENT_W])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), CODE_BG),
        ("LEFTPADDING", (0, 0), (-1, -1), 9), ("RIGHTPADDING", (0, 0), (-1, -1), 9),
        ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    return KeepTogether([t, Spacer(1, 8)])


_fig = [0]


def _img(name, width_mm):
    path = os.path.join(SHOTS, name)
    img = Image(path)
    ratio = img.imageHeight / img.imageWidth
    img.drawWidth = width_mm * mm
    img.drawHeight = width_mm * mm * ratio
    return img


def figs(*items):
    """Eén of meer schermafbeeldingen naast elkaar: (bestand, breedte_mm, bijschrift)."""
    imgs, caps = [], []
    for name, w, cap in items:
        _fig[0] += 1
        imgs.append(_img(name, w))
        caps.append(Paragraph(f"Afb. {_fig[0]} \u2013 {cap}", caption))
    colw = [max(w * mm + 8 * mm, 60 * mm) for _, w, _ in items]
    t = Table([imgs, caps], colWidths=colw)
    t.setStyle(TableStyle([
        ("ALIGN", (0, 0), (-1, -1), "CENTER"), ("VALIGN", (0, 0), (-1, 0), "BOTTOM"),
        ("VALIGN", (0, 1), (-1, 1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 1), (-1, 1), 4),
    ]))
    return KeepTogether([Spacer(1, 4), t, Spacer(1, 8)])


class H1(Paragraph):
    def __init__(self, text):
        super().__init__(text, h1)
        self.toc = (0, text)


class H2(Paragraph):
    def __init__(self, text):
        super().__init__(text, h2)
        self.toc = (1, text)


# ---------- tekeningen ----------
def week_chart():
    """Voorbeeld-weekprogramma: balken van 0 tot 24 uur, gestreept = loopt door van vorige dag."""
    W, row_h, gap, x0, label_w = CONTENT_W, 11, 7, 0, 32
    bar_x, bar_w = label_w, W - label_w - 6
    werkdag = [(6.5, "Midden"), (8.5, "Laag"), (17.5, "Hoog"), (18.5, "Midden"), (23.0, "Laag")]
    days = [("Ma", "Laag", werkdag), ("Di", "Laag", werkdag),
            ("Za", "Laag", [(8.0, "Midden"), (18.0, "Hoog"), (19.0, "Laag")]), ("Zo", "Laag", [])]
    n = len(days)
    H = n * (row_h + gap) + 40
    d = Drawing(W, H)
    for i, (name, carry, pts) in enumerate(days):
        y = H - (i + 1) * (row_h + gap)
        d.add(String(x0 + 2, y + 3, name, fontName="Body-Bold", fontSize=8.5, fillColor=INK))
        first = pts[0][0] if pts else 24.0
        # gestreept deel: stand van de vorige dag
        sx = bar_x + first / 24 * bar_w
        g = Group()
        step_px = 4.2
        k = bar_x - row_h
        while k < sx:
            x1, x2 = max(k, bar_x), min(k + row_h, sx)
            if x2 > x1:
                ya, yb = y + (x1 - k), y + (x2 - k)
                g.add(Line(x1, ya, x2, yb, strokeColor=SPEED_COL[carry], strokeWidth=2.2))
            k += step_px
        d.add(g)
        bounds = pts + [(24.0, None)]
        for (t0, sp), (t1, _) in zip(bounds, bounds[1:]):
            d.add(Rect(bar_x + t0 / 24 * bar_w, y, (t1 - t0) / 24 * bar_w, row_h,
                       fillColor=SPEED_COL[sp], strokeColor=None))
    ya = H - n * (row_h + gap) - 9
    for h in (0, 6, 12, 18, 24):
        d.add(String(bar_x + h / 24 * bar_w, ya, str(h), fontName="Body", fontSize=7, fillColor=MUTED,
                     textAnchor="middle"))
    yl = ya - 20
    lx = bar_x
    for nm in ("UIT", "Laag", "Midden", "Hoog"):
        d.add(Rect(lx, yl, 14, 8, fillColor=SPEED_COL[nm], strokeColor=None))
        d.add(String(lx + 18, yl + 1, nm, fontName="Body", fontSize=7.5, fillColor=INK))
        lx += 52
    d.add(String(lx + 6, yl + 1, "gestreept = loopt door van vorige dag", fontName="Body-Italic",
                 fontSize=7.2, fillColor=MUTED))
    return d


def mqtt_diagram():
    """SmartSwitch -> MQTT-server (Mosquitto) <- Home Assistant."""
    W, H = CONTENT_W, 128
    d = Drawing(W, H)
    bw, bh, by = 106, 74, 34
    xs = [0, (W - bw) / 2, W - bw]
    titles = [("SmartSwitch", "MQTT-client", "stuurt zijn stand,", "voert opdrachten uit"),
              ("Mosquitto broker", "MQTT-server", "het \u2018postkantoor\u2019:", "geeft berichten door"),
              ("Home Assistant", "MQTT-client", "toont de stand,", "stuurt opdrachten")]
    fills = [ACCENT_LIGHT, colors.HexColor("#FFF8E1"), ACCENT_LIGHT]
    for x, (t, sub, l1, l2), f in zip(xs, titles, fills):
        d.add(Rect(x, by, bw, bh, rx=8, ry=8, fillColor=f, strokeColor=ACCENT, strokeWidth=1))
        d.add(String(x + bw / 2, by + bh - 17, t, fontName="Body-Bold", fontSize=9.5, fillColor=ACCENT,
                     textAnchor="middle"))
        d.add(String(x + bw / 2, by + bh - 30, sub, fontName="Body-Italic", fontSize=7.5, fillColor=MUTED,
                     textAnchor="middle"))
        d.add(String(x + bw / 2, by + 22, l1, fontName="Body", fontSize=7.5, fillColor=INK, textAnchor="middle"))
        d.add(String(x + bw / 2, by + 11, l2, fontName="Body", fontSize=7.5, fillColor=INK, textAnchor="middle"))

    def arrow(x1, x2, y, label, color):
        d.add(Line(x1, y, x2, y, strokeColor=color, strokeWidth=1.6))
        s = 1 if x2 > x1 else -1
        d.add(Polygon([x2, y, x2 - s * 7, y + 3.5, x2 - s * 7, y - 3.5], fillColor=color, strokeColor=None))
        d.add(String((x1 + x2) / 2, y + 4, label, fontName="Mono", fontSize=6.4, fillColor=color,
                     textAnchor="middle"))

    a1, a2 = xs[0] + bw + 3, xs[1] - 3
    b1, b2 = xs[1] + bw + 3, xs[2] - 3
    green, blue = colors.HexColor("#1E8449"), colors.HexColor("#2471A3")
    arrow(a1, a2, by + 48, "ventilatie/state", green)     # switch -> server: stand
    arrow(a2, a1, by + 18, "ventilatie/command", blue)    # server -> switch: opdracht
    arrow(b1, b2, by + 48, "ventilatie/state", green)     # server -> Home Assistant: stand
    arrow(b2, b1, by + 18, "ventilatie/command", blue)    # Home Assistant -> server: opdracht
    d.add(String(W / 2, by + bh + 8, "groen = stand (status)     blauw = opdracht", fontName="Body",
                 fontSize=7, fillColor=MUTED, textAnchor="middle"))
    d.add(String(W / 2, 12, "Alles loopt via uw eigen netwerk (WiFi/LAN), poort 1883. Er is geen internet of cloud nodig.",
                 fontName="Body-Italic", fontSize=7.5, fillColor=MUTED, textAnchor="middle"))
    return d


def fan(c, cx, cy, s):
    """Ventilatorlogo van de voorpagina (paden uit de originele huisstijl), midden op (cx, cy)."""
    ox, oy = 297.6, 218.9

    def P_(x, y):
        return cx + (x - ox) * s, cy - (y - oy) * s

    blades = [
        [(297.6, 218.9), (315.6, 211.9), (343.8, 134.3), (297.6, 122.5), (274.5, 155.5), (281.3, 195.0), (297.6, 218.9)],
        [(297.6, 218.9), (282.6, 206.8), (201.3, 221.2), (214.2, 267.1), (254.3, 270.6), (285.1, 245.0), (297.6, 218.9)],
        [(297.6, 218.9), (294.7, 237.9), (347.8, 301.2), (381.1, 267.1), (364.1, 230.5), (326.5, 216.7), (297.6, 218.9)],
    ]
    c.setFillColor(colors.white)
    for b in blades:
        p = c.beginPath()
        p.moveTo(*P_(*b[0]))
        p.curveTo(*P_(*b[1]), *P_(*b[2]), *P_(*b[3]))
        p.curveTo(*P_(*b[4]), *P_(*b[5]), *P_(*b[6]))
        p.close()
        c.drawPath(p, stroke=0, fill=1)
    c.setFillColor(ACCENT)
    c.circle(cx, cy, 17 * s, stroke=0, fill=1)
    c.setFillColor(colors.white)
    c.circle(cx, cy, 9.95 * s, stroke=0, fill=1)


# ---------- installatietekeningen ----------
WALL = colors.HexColor("#EEF1F3")
BODY = colors.white
PART = colors.HexColor("#F6F7F8")
EDGE = colors.HexColor("#4A5560")
HOLE = colors.HexColor("#2B2F33")
ARROW = colors.HexColor("#D35400")


def _txt(d, x, y, t, size=7, color=INK, anchor="middle", font="Body"):
    d.add(String(x, y, t, fontName=font, fontSize=size, fillColor=color, textAnchor=anchor))


def _arrow(d, x1, y1, x2, y2, color=ARROW, width=2.2, head=8):
    import math
    d.add(Line(x1, y1, x2, y2, strokeColor=color, strokeWidth=width))
    a = math.atan2(y2 - y1, x2 - x1)
    p1 = (x2 - head * math.cos(a - 0.45), y2 - head * math.sin(a - 0.45))
    p2 = (x2 - head * math.cos(a + 0.45), y2 - head * math.sin(a + 0.45))
    d.add(Polygon([x2, y2, p1[0], p1[1], p2[0], p2[1]], fillColor=color, strokeColor=None))


def _wall(d, x, y, w, h, label=True):
    d.add(Rect(x, y, w, h, fillColor=WALL, strokeColor=None))
    if label:
        _txt(d, x + 6, y + h - 11, "muur", 6.5, MUTED, "start", "Body-Italic")


def _perilex_face(d, cx, cy, s, plate=True):
    """Perilex-contactdoos van voren: plaatje, ronde opening met 4 gaten en de sleuf."""
    if plate:
        d.add(Rect(cx - s / 2, cy - s / 2, s, s, rx=s * 0.06, ry=s * 0.06, fillColor=PART, strokeColor=EDGE,
                   strokeWidth=0.8))
    r = s * 0.36
    d.add(Circle(cx, cy, r, fillColor=colors.white, strokeColor=EDGE, strokeWidth=0.8))
    for dx, dy in ((-0.45, 0.45), (0.45, 0.45), (-0.45, -0.45), (0.45, -0.45)):
        d.add(Circle(cx + dx * r, cy + dy * r, r * 0.13, fillColor=HOLE, strokeColor=None))
    d.add(Rect(cx - r * 0.22, cy - r * 0.06, r * 0.44, r * 0.12, fillColor=HOLE, strokeColor=None))


def _plug(d, cx, cy, r, cable_to=None):
    """Perilex-stekker van voren gezien (ronde greep) met kabel naar cable_to (x, y)."""
    if cable_to:
        p = Path(strokeColor=colors.HexColor("#B8BEC4"), strokeWidth=r * 0.45, fillColor=None, strokeLineCap=1)
        p.moveTo(cx, cy)
        p.curveTo(cx, cy - r * 2.5, cable_to[0], cable_to[1] + r * 2.5, cable_to[0], cable_to[1])
        d.add(p)
    d.add(Circle(cx, cy, r, fillColor=colors.HexColor("#E4E7EA"), strokeColor=EDGE, strokeWidth=0.9))
    d.add(Circle(cx, cy, r * 0.72, fillColor=colors.HexColor("#F4F5F6"), strokeColor=EDGE, strokeWidth=0.5))


def _switch(d, x, y, w, tabs=True, screws=False, plug_in_output=False, cable=None):
    """SmartSwitch van voren (zoals aan de muur): kabel boven, uitgang onder, lippen links en rechts.
    Geeft de belangrijkste punten terug (gaten van de lippen, uitgang, kabelwartel)."""
    h = w * 1.29
    pts = {"holes": []}
    if tabs:
        tw, th = w * 0.10, w * 0.13
        for side in (-1, 1):
            for fy in (0.20, 0.80):
                ty = y + h * (1 - fy)
                tx = x - tw if side < 0 else x + w
                d.add(Rect(tx - (2 if side > 0 else -2), ty - th / 2, tw + 2, th, rx=th * 0.35, ry=th * 0.35,
                           fillColor=BODY, strokeColor=EDGE, strokeWidth=0.8))
                hx = tx + tw * (0.45 if side < 0 else 0.55)
                d.add(Circle(hx, ty, th * 0.16, fillColor=HOLE if not screws else colors.white,
                             strokeColor=EDGE, strokeWidth=0.6))
                pts["holes"].append((hx, ty))
                if screws:
                    d.add(Circle(hx, ty, th * 0.24, fillColor=colors.HexColor("#C9CED3"), strokeColor=EDGE,
                                 strokeWidth=0.6))
                    d.add(Line(hx - th * 0.13, ty, hx + th * 0.13, ty, strokeColor=EDGE, strokeWidth=0.6))
                    d.add(Line(hx, ty - th * 0.13, hx, ty + th * 0.13, strokeColor=EDGE, strokeWidth=0.6))
    # kabel uit de wartel aan de bovenkant
    gx, gy = x + w * 0.47, y + h
    pts["gland"] = (gx, gy)
    if cable:
        p = Path(strokeColor=colors.HexColor("#B8BEC4"), strokeWidth=w * 0.06, fillColor=None, strokeLineCap=1)
        p.moveTo(gx, gy)
        p.curveTo(gx, gy + w * 0.35, cable[0], cable[1] - w * 0.35, cable[0], cable[1])
        d.add(p)
    d.add(Rect(gx - w * 0.07, gy - 1, w * 0.14, w * 0.09, rx=2, ry=2, fillColor=PART, strokeColor=EDGE,
               strokeWidth=0.7))
    # keuzeschakelaar en zekering op de bovenkant (van voren net zichtbaar)
    d.add(Rect(x + w * 0.16, gy - 1, w * 0.12, w * 0.035, fillColor=colors.HexColor("#DDE1E4"), strokeColor=EDGE,
               strokeWidth=0.5))
    d.add(Rect(x + w * 0.20, gy + w * 0.035 - 1, w * 0.05, w * 0.045, fillColor=HOLE, strokeColor=None))
    # behuizing
    d.add(Rect(x, y, w, h, rx=w * 0.03, ry=w * 0.03, fillColor=BODY, strokeColor=EDGE, strokeWidth=1.1))
    for fx, fy in ((0.05, 0.04), (0.95, 0.04), (0.05, 0.96), (0.95, 0.96), (0.05, 0.5), (0.95, 0.5)):
        d.add(Circle(x + w * fx, y + h * fy, w * 0.015, fillColor=colors.HexColor("#9AA3AB"), strokeColor=None))
    # opdruk links boven (als grijze streepjes) en de drie Input-leds
    for i, (fx, fl) in enumerate(((0.12, 0.3), (0.10, 0.34), (0.18, 0.18), (0.12, 0.3), (0.2, 0.15), (0.18, 0.2))):
        yy = y + h * (0.87 - i * 0.055 - (0.03 if i > 2 else 0))
        d.add(Line(x + w * fx, yy, x + w * (fx + fl), yy, strokeColor=colors.HexColor("#B5BCC3"), strokeWidth=1.1))
    for i, lbl in enumerate(("L1", "L2", "L3")):
        ly = y + h * (0.78 - i * 0.09)
        d.add(Circle(x + w * 0.63, ly, w * 0.022, fillColor=colors.HexColor("#7D868E"), strokeColor=None))
        _txt(d, x + w * 0.70, ly - w * 0.03, lbl, max(w * 0.075, 4), EDGE, "start")
    # uitgang (Perilex-contactdoos) en statusleds
    ox, oy, os_ = x + w * 0.47, y + h * 0.28, w * 0.40
    pts["output"] = (ox, oy)
    _perilex_face(d, ox, oy, os_)
    d.add(Rect(x + w * 0.74, y + h * 0.27, w * 0.035, w * 0.07, fillColor=HOLE, strokeColor=None))
    for i in range(4):
        d.add(Line(x + w * 0.83, y + h * (0.34 - i * 0.04), x + w * 0.9, y + h * (0.34 - i * 0.04),
                   strokeColor=colors.HexColor("#B5BCC3"), strokeWidth=1))
    if plug_in_output:
        _plug(d, ox, oy, os_ * 0.42, cable_to=plug_in_output)
    pts["h"] = h
    return pts


def mounting_drawing():
    """Stap 1: de switch met 4 schroeven door de lippen aan de muur."""
    W, H = CONTENT_W, 250
    d = Drawing(W, H)
    _wall(d, 0, 0, W, H)
    # bestaande wandcontactdoos (stippellijn) en de switch eronder
    wx, wy = W * 0.30, H - 48
    d.add(Rect(wx - 27, wy - 27, 54, 54, rx=4, ry=4, fillColor=PART, strokeColor=EDGE, strokeWidth=0.8,
               strokeDashArray=[3, 2]))
    _perilex_face(d, wx, wy, 54, plate=False)
    _txt(d, wx - 36, wy + 2, "bestaande Perilex-", 6.5, MUTED, "end", "Body-Italic")
    _txt(d, wx - 36, wy - 7, "wandcontactdoos", 6.5, MUTED, "end", "Body-Italic")
    sw = 118
    sx, sy = W * 0.50 - sw / 2, 22
    pts = _switch(d, sx, sy, sw, screws=False, cable=(wx + 70, wy + 8))
    d.add(Circle(wx + 70, wy + 8, 7, fillColor=colors.HexColor("#E4E7EA"), strokeColor=EDGE, strokeWidth=0.8))
    _txt(d, wx + 82, wy + 5, "stekker van de switch (nog niet insteken)", 6.5, MUTED, "start", "Body-Italic")
    # schroeven met pijlen naar de gaten
    for i, (hx, hy) in enumerate(pts["holes"]):
        side = -1 if hx < sx + sw / 2 else 1
        sx2 = hx + side * 46
        # schroef (zijaanzicht)
        d.add(Rect(sx2 - 5 if side < 0 else sx2, hy - 4, 5, 8, fillColor=colors.HexColor("#9AA3AB"),
                   strokeColor=EDGE, strokeWidth=0.5))
        shaft_x1 = sx2 if side < 0 else sx2 - 16
        d.add(Rect(shaft_x1, hy - 1.6, 16, 3.2, fillColor=colors.HexColor("#C9CED3"), strokeColor=EDGE,
                   strokeWidth=0.5))
        _arrow(d, sx2 - side * 18, hy, hx + side * 7, hy, ARROW, 1.6, 6)
    for side, xx in (("links", sx - 70), ("rechts", sx + sw + 70)):
        _txt(d, xx, sy + pts["h"] * 0.5, f"2 schroeven {side}", 7.5, ARROW, "middle", "Body-Bold")
        _txt(d, xx, sy + pts["h"] * 0.5 - 10, "door de lippen", 7, INK)
    return d


def connect_drawing():
    """Stappen A, B en C van het aansluiten, naast elkaar."""
    pw, H, gap = (CONTENT_W - 16) / 3, 215, 8
    d = Drawing(CONTENT_W, H)
    titles = ["A. Stekker box eruit", "B. Switch insteken", "C. Box in de switch"]
    for i, t in enumerate(titles):
        x0 = i * (pw + gap)
        _wall(d, x0, 0, pw, H - 18, label=False)
        _txt(d, x0 + pw / 2, H - 11, t, 7.6, ACCENT, "middle", "Body-Bold")
    # A: stekker van de box uit de wandcontactdoos
    x0 = 0
    wcx, wcy = x0 + pw * 0.40, H - 70
    _perilex_face(d, wcx, wcy, 58)
    _plug(d, x0 + pw * 0.70, H - 135, 17, cable_to=(x0 + pw * 0.70, 8))
    _arrow(d, wcx + 12, wcy - 14, x0 + pw * 0.70 - 12, H - 135 + 15)
    _txt(d, x0 + pw * 0.70 + 22, 24, "naar de", 6.5, MUTED, "start", "Body-Italic")
    _txt(d, x0 + pw * 0.70 + 22, 15, "ventilatiebox", 6.5, MUTED, "start", "Body-Italic")
    # B: stekker van de switch in de wandcontactdoos
    x0 = pw + gap
    wcx, wcy = x0 + pw * 0.38, H - 62
    _perilex_face(d, wcx, wcy, 54)
    sw = 62
    _switch(d, x0 + pw * 0.40, 14, sw, cable=(x0 + pw * 0.76, H - 108))
    _plug(d, x0 + pw * 0.76, H - 108, 13)
    _arrow(d, x0 + pw * 0.76 - 6, H - 98, wcx + 14, wcy - 12)
    # C: stekker van de box in de uitgang van de switch
    x0 = 2 * (pw + gap)
    wcx, wcy = x0 + pw * 0.30, H - 52
    _perilex_face(d, wcx, wcy, 46)
    _plug(d, wcx, wcy, 14)
    pts = _switch(d, x0 + pw * 0.14, 26, 70, cable=None)
    p = Path(strokeColor=colors.HexColor("#B8BEC4"), strokeWidth=70 * 0.06, fillColor=None, strokeLineCap=1)
    gx, gy = pts["gland"]
    p.moveTo(gx, gy)
    p.curveTo(gx, gy + 20, wcx, wcy - 30, wcx, wcy - 14)
    d.add(p)
    _plug(d, wcx, wcy, 14)
    ox, oy = pts["output"]
    _plug(d, x0 + pw * 0.86, oy + 40, 14, cable_to=(x0 + pw * 0.86, 8))
    _arrow(d, x0 + pw * 0.86 - 11, oy + 34, ox + 10, oy + 6)
    return d


def _flat(name):
    """PNG met doorzichtige achtergrond als witte versie (reportlab-tekeningen tonen geen alfakanaal)."""
    from PIL import Image as PILImage
    src = os.path.join(SHOTS, name)
    dst = os.path.join(SHOTS, "_wit_" + os.path.splitext(name)[0] + ".jpg")
    if not os.path.exists(dst) or os.path.getmtime(dst) < os.path.getmtime(src):
        im = PILImage.open(src).convert("RGBA")
        bg = PILImage.new("RGBA", im.size, (255, 255, 255, 255))
        bg.alpha_composite(im)
        bg.convert("RGB").save(dst, quality=90)
    return dst


def callout_photo(name, width_mm, marks, pad=34):
    """Foto met genummerde aanwijzingen naast de foto.
    marks = [(label, fx, fy, kant, ly)]: doelpunt (fx, fy) in fracties van de foto (0,0 = linksboven),
    kant 'l' of 'r' voor het nummer, ly = hoogte van het nummer (fractie)."""
    from PIL import Image as PILImage
    path = _flat(name)
    iw, ih = PILImage.open(path).size
    w = width_mm * mm
    h = w * ih / iw
    d = Drawing(w + 2 * pad, h)
    d.add(GImage(pad, 0, w, h, path))
    for lbl, fx, fy, side, ly in marks:
        tx, ty = pad + fx * w, (1 - fy) * h
        lx = pad - 16 if side == "l" else pad + w + 16
        lyy = (1 - ly) * h
        d.add(Line(lx, lyy, tx, ty, strokeColor=ACCENT, strokeWidth=0.9))
        d.add(Circle(tx, ty, 2.2, fillColor=ACCENT, strokeColor=colors.white, strokeWidth=0.8))
        d.add(Circle(lx, lyy, 8, fillColor=ACCENT, strokeColor=colors.white, strokeWidth=1.2))
        d.add(String(lx, lyy - 3, str(lbl), fontName="Body-Bold", fontSize=8, fillColor=colors.white,
                     textAnchor="middle"))
    return d


def drawing_fig(drawing, cap):
    _fig[0] += 1
    return KeepTogether([Spacer(1, 4), drawing, Spacer(1, 3),
                         Paragraph(f"Afb. {_fig[0]} – {cap}", caption), Spacer(1, 8)])


def legend(items):
    rows = [[Paragraph(f"<font color='#1E5F74'><b>{n}</b></font>", cell), Paragraph(t, cell)] for n, t in items]
    t = Table(rows, colWidths=[8 * mm, CONTENT_W - 8 * mm])
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 2),
                           ("TOPPADDING", (0, 0), (-1, -1), 1.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5)]))
    return t


# ---------- pagina-opmaak ----------
def cover(c, doc):
    c.saveState()
    band = 485                                  # hoogte van het petrolkleurige vlak (pt)
    c.setFillColor(ACCENT)
    c.rect(0, PAGE_H - band, PAGE_W, band, stroke=0, fill=1)
    fan(c, PAGE_W / 2, PAGE_H - 218.9, 1.0)
    c.setFillColor(colors.white)
    c.setFont("Body-Bold", 13)
    c.drawCentredString(PAGE_W / 2, PAGE_H - 383, "MoreSense")
    c.setFont("Body-Bold", 25)
    c.drawCentredString(PAGE_W / 2, PAGE_H - 420, "Smart Ventilatie Switch")
    c.setFillColor(ACCENT)
    c.setFont("Body-Bold", 20)
    c.drawCentredString(PAGE_W / 2, PAGE_H - 548, "Gebruiksaanwijzing")
    c.setFillColor(MUTED)
    c.setFont("Body", 9.5)
    c.drawCentredString(PAGE_W / 2, PAGE_H - 582,
                        "Installatie \u00b7 Bediening \u00b7 Weekprogramma \u00b7 Smart home")
    c.drawCentredString(PAGE_W / 2, PAGE_H - 600, "Inclusief MoreSense Remote")
    c.drawCentredString(PAGE_W / 2, PAGE_H - 618, "Met stappenplannen voor Home Assistant (MQTT en REST)")
    c.setFont("Body", 8)
    c.drawCentredString(PAGE_W / 2, 72, f"Firmwareversie {FIRMWARE}  \u00b7  {DATUM}")
    c.restoreState()


def page(c, doc):
    c.saveState()
    c.setFont("Body", 7.8)
    c.setFillColor(MUTED)
    c.drawString(MARGIN_L, PAGE_H - 14 * mm, "MoreSense Smart Ventilatie Switch")
    c.drawRightString(PAGE_W - MARGIN_R, PAGE_H - 14 * mm, f"Gebruiksaanwijzing \u00b7 firmware {FIRMWARE}")
    c.setStrokeColor(LINE)
    c.setLineWidth(0.5)
    c.line(MARGIN_L, PAGE_H - 15.8 * mm, PAGE_W - MARGIN_R, PAGE_H - 15.8 * mm)
    c.line(MARGIN_L, 15 * mm, PAGE_W - MARGIN_R, 15 * mm)
    c.drawRightString(PAGE_W - MARGIN_R, 10.5 * mm, f"Pagina {doc.page}")
    c.restoreState()


class Doc(BaseDocTemplate):
    def __init__(self, path):
        super().__init__(path, pagesize=A4, leftMargin=MARGIN_L, rightMargin=MARGIN_R,
                         topMargin=22 * mm, bottomMargin=20 * mm,
                         title="MoreSense Smart Ventilatie Switch \u2013 Gebruiksaanwijzing",
                         author="MoreSense", subject=f"Gebruiksaanwijzing firmware {FIRMWARE}")
        frame = Frame(MARGIN_L, 20 * mm, CONTENT_W, PAGE_H - 42 * mm, id="f", leftPadding=0, rightPadding=0,
                      topPadding=0, bottomPadding=0)
        self.addPageTemplates([PageTemplate("cover", [Frame(0, 0, PAGE_W, PAGE_H)], onPage=cover),
                               PageTemplate("normal", [frame], onPage=page)])
        self._n = 0

    def beforeDocument(self):
        self._n = 0          # multiBuild bouwt meerdere keren: sleutels per ronde gelijk houden

    def afterFlowable(self, f):
        if hasattr(f, "toc"):
            level, text = f.toc
            self._n += 1
            key = f"h{self._n}"
            self.canv.bookmarkPage(key)
            self.canv.addOutlineEntry(text, key, level=level, closed=level > 0)
            self.notify("TOCEntry", (level, text, self.page, key))


# ---------- inhoud ----------
def content():
    s = []
    s += [NextPageTemplate("normal"), PageBreak()]
    toc = TableOfContents(levelStyles=[toc1, toc2], dotsMinLevel=0)
    s += [Paragraph("Inhoud", h1), toc, PageBreak()]

    # 1. Welkom
    s += [H1("1. Welkom"),
          P("Met de MoreSense Smart Ventilatie Switch maakt u een bestaande mechanische ventilatiebox met "
            "Perilex-stekker slim, zonder kabels te knippen of de box te openen. U plaatst de switch eenvoudig "
            "tussen de stekker van de ventilatiebox en de wandcontactdoos."),
          P("Daarna kunt u de ventilatie bedienen met:")]
    s += bullets(["de bestaande <b>muurschakelaar</b> (die blijft altijd werken en heeft voorrang);",
                  "de draadloze <b>MoreSense Remote</b> (afstandsbediening op batterijen);",
                  "de <b>webinterface</b> op uw telefoon, tablet of computer;",
                  "een <b>weekprogramma</b> dat u zelf instelt;",
                  "uw <b>smart home</b>: <b>Home Assistant</b> (de switch meldt zich daar automatisch aan via "
                  "MQTT, zie hoofdstuk 11, of via de HTTP-API, zie hoofdstuk 12), Homey Pro, andere MQTT-systemen of HTTP."])
    s += [P(f"Deze gebruiksaanwijzing hoort bij firmwareversie <b>{FIRMWARE}</b>. De versie van uw switch ziet u "
            "onderaan de startpagina van de webinterface."),
          H2("1.1 Veiligheid"),
          box("Veiligheidswaarschuwing:", "De switch schakelt 230 V wisselspanning. Open de behuizing nooit terwijl "
              "de stekker in het stopcontact zit. Gebruik de switch alleen droog en binnenshuis, en alleen met een "
              "ventilatiebox die met een Perilex-stekker is aangesloten op een ventilatiegroep.", "warn")]
    s += bullets(["Sluit de switch <b>nooit</b> aan op een kookgroep (een Perilex-aansluiting voor een kookplaat met "
                  "meerdere fasen). De switch herkent dit en schakelt zichzelf dan veilig uit (zie hoofdstuk 9).",
                  "Schakel tijdens het installeren de ventilatiegroep in de meterkast uit.",
                  "Laat bij twijfel over uw elektrische installatie een erkend installateur meekijken."])

    # 2. Ventilatiesysteem
    s += [H1("2. Hoe uw ventilatiesysteem werkt"),
          P("De meeste ventilatieboxen in Nederland zijn aangesloten met een 5-polige <b>Perilex</b>-stekker. Daarin "
            "zitten een nuldraad (N), een aardedraad (PE) en drie fasedraden (L1, L2 en L3). De standenschakelaar aan "
            "de muur zet spanning op \u00e9\u00e9n of meer van die fasedraden; de box kiest daarmee zijn snelheid."),
          H2("2.1 De permanente fase"),
          P("E\u00e9n fasedraad moet altijd spanning hebben zolang de ventilator draait: de <b>permanente fase</b> "
            "(laagstand). Bij de meeste boxen (bijvoorbeeld Itho) is dat <b>L1</b>, bij sommige typen <b>L3</b>. Voor "
            "de hogere standen wordt er een fase bij geschakeld."),
          table([["Stand", "Box met L1 permanent", "Box met L3 permanent"],
                 ["Merken (voorbeelden)", "Itho Daalderop, Duco", "Orcon, Zehnder"],
                 ["Keuzeschakelaar op de switch", "Stand I (Switch pos 1)", "Stand II (Switch pos 2)"],
                 ["UIT", "geen spanning", "geen spanning"],
                 ["Laag (1)", "L1", "L3"],
                 ["Midden (2)", "L1 + L2", "L3 + L2"],
                 ["Hoog (3)", "L1 + L3", "L3 + L1"]], [30, 35, 35]),
          box("Tip:", "Bij twijfel: kijk in de handleiding van uw ventilatiebox naar het Perilex-aansluitschema. Daar "
              "staat welke fase (L1 of L3) altijd spanning moet hebben.", "tip"),
          H2("2.2 Permanent Phase Guard"),
          P("Gewone slimme relais schakelen vaak alle fasen even uit en weer aan. Daardoor herstart de elektronica in "
            "de ventilatiebox steeds, wat de levensduur verkort. De MoreSense Switch houdt de permanente fase tijdens "
            "het wisselen van stand altijd onder spanning en schakelt alleen de extra fase bij of af. Daarbij wordt "
            "eerst de oude fase uitgeschakeld en pas daarna (na 20 milliseconden) de nieuwe ingeschakeld, zodat nooit "
            "twee standen tegelijk actief zijn.")]

    # 3. Installatie
    s += [H1("3. Installatie"),
          P("In dit hoofdstuk leert u eerst de switch kennen. Daarna bevestigt u hem aan de muur, zet u de "
            "keuzeschakelaar in de juiste stand en sluit u hem aan. Reken op ongeveer een kwartier."),
          box("Voorbereiding:", "Zet de muurschakelaar v\u00f3\u00f3r het installeren op stand 1 (Laag). De switch "
              "meet dan bij de eerste start automatisch of uw box L1 of L3 als permanente fase gebruikt.", "info"),
          H2("3.1 De switch in \u00e9\u00e9n oogopslag"),
          figs(("foto_overzicht.png", 76, "De MoreSense Smart Ventilatie Switch met aansluitkabel en "
                                           "Perilex-stekker.")),
          drawing_fig(callout_photo("foto_voorkant.png", 66,
                                    [(1, 0.47, 0.02, "r", 0.03), (2, 0.63, 0.26, "r", 0.24),
                                     (3, 0.55, 0.62, "r", 0.50), (4, 0.78, 0.70, "r", 0.70),
                                     (5, 0.62, 0.915, "r", 0.92)]),
                      "De voorkant."),
          legend([("1", "<b>Aansluitkabel</b> met Perilex-stekker. Deze gaat in de Perilex-wandcontactdoos aan de "
                        "muur."),
                  ("2", "<b>Input-leds L1, L2, L3</b>: laten zien op welke fasen de muurschakelaar spanning zet."),
                  ("3", "<b>Uitgang</b>: Perilex-contactdoos voor de stekker van uw ventilatiebox."),
                  ("4", "<b>Statusleds</b>: voeding (Pwr), WiFi en de uitgangen (Output L1, L2, L3). Zie "
                        "hoofdstuk 13."),
                  ("5", "<b>Reset</b>: herstart de switch (instellingen blijven bewaard). <b>Test</b>: loopt "
                        "door de standen UIT \u2192 Laag \u2192 Midden \u2192 Hoog; lang indrukken wist de WiFi of "
                        "voert een fabrieksreset uit (zie 5.3)."),
                  ]),
          Spacer(1, 8),
          drawing_fig(callout_photo("foto_zijkant.png", 100,
                                    [(6, 0.36, 0.22, "l", 0.22), (7, 0.33, 0.53, "l", 0.55),
                                     (8, 0.80, 0.30, "r", 0.30), (9, 0.09, 0.33, "l", 0.38)]),
                      "De bovenkant, van voren gezien."),
          legend([("6", "<b>Zekeringhouder</b> (FUSE) met een zekering van 4 A (zie 3.4)."),
                  ("7", "<b>Keuzeschakelaar</b> I / 0 / II: permanente fase L1 of L3, of helemaal uit (zie 3.3)."),
                  ("8", "<b>Kabelwartel</b> waar de aansluitkabel de behuizing in gaat."),
                  ("9", "<b>Bevestigingslip</b>: aan de linker- en rechterkant zitten er elk twee (zie 3.2)."),
                  ]),
          Spacer(1, 6),

          H2("3.2 Stap 1 \u2013 De switch aan de muur bevestigen"),
          P("Bevestig de switch <b>eerst</b> aan de muur, v\u00f3\u00f3rdat u stekkers verwisselt. Zo hangt hij "
            "niet aan de kabels en blijven de stekkers goed in de contactdozen zitten. Gebruik de vier "
            "bevestigingslippen: twee aan de linkerkant en twee aan de rechterkant."),
          ]
    s += steps([
        "Kies een plek naast of onder de Perilex-wandcontactdoos, zo dicht erbij dat de aansluitkabel de "
        "wandcontactdoos <b>ontspannen</b> bereikt: zonder trekken en zonder scherpe knik.",
        "Houd de switch rechtop tegen de muur, met de kabel naar boven en de uitgang onderaan, en teken de vier "
        "gaten van de lippen af.",
        "Boor de gaten en zet er pluggen in die bij uw muur passen (bijv. 5 mm in steen). Let op leidingen in de "
        "muur.",
        "Schroef de switch vast met <b>vier schroeven</b> door de lippen. Draai ze aan tot de switch stevig vastzit, "
        "maar niet zo vast dat de lippen vervormen.",
    ])
    s += [drawing_fig(mounting_drawing(), "Bevestig de switch met twee schroeven links en twee schroeven rechts "
                                          "door de bevestigingslippen."),
          figs(("foto_lippen.png", 60, "De bevestigingslippen aan de zijkant.")),

          H2("3.3 Stap 2 \u2013 De keuzeschakelaar instellen"),
          P("Op de bovenkant zit de keuzeschakelaar (7 in afb. 3) voor de permanente fase. Op de voorkant van de "
            "switch staat welke stand bij welk merk hoort:"),
          table([["Stand keuzeschakelaar", "Op de voorkant", "Permanente fase", "Merken (voorbeelden)"],
                 ["I", "Switch pos 1", "L1", "Itho Daalderop, Duco"],
                 ["II", "Switch pos 2", "L3", "Orcon, Zehnder"],
                 ["0 (midden)", "\u2013", "\u2013", "Uit: de switch en de ventilatiebox krijgen geen stroom"]],
                [22, 22, 22, 34]),
          P("Met deze schakelaar kiest u op welke fase de switch zelf zijn voeding neemt. Zo is de switch altijd van "
            "stroom voorzien, ook als de muurschakelaar op 0 staat, en kunnen er nooit twee fasen met elkaar in "
            "contact komen."),
          P("In de middelste stand <b>0</b> staat de switch helemaal uit: de switch krijgt geen voeding en de "
            "ventilatiebox draait niet. Zet de keuzeschakelaar daarna weer in stand I of II, de stand die bij uw "
            "box hoort."),
          box("Let op:", "Zet de keuzeschakelaar in de juiste stand v\u00f3\u00f3rdat u de switch in de "
              "wandcontactdoos steekt. Staat hij verkeerd, dan krijgt de switch mogelijk geen voeding of werkt de "
              "box niet goed. Wilt u hem later verzetten, haal dan eerst de stekker van de switch uit de "
              "wandcontactdoos.", "warn"),

          H2("3.4 De zekering"),
          P("Naast de keuzeschakelaar zit de zekeringhouder met het opschrift FUSE (6 in afb. 3). Hierin zit een "
            "zekering van het type <b>F4AL250V</b>: 4 ampere, snel (F), 250 volt. De zekering beschermt de switch "
            "en de aangesloten ventilatiebox bij kortsluiting of overbelasting."),
          P("<b>Is de zekering doorgebrand</b>, dan doet de switch niets meer: alle leds blijven uit, de webinterface "
            "is niet bereikbaar en de ventilatiebox draait niet. Controleer eerst of de groep in de meterkast aan "
            "staat en of de keuzeschakelaar in de juiste stand staat (zie 3.3)."),
          Paragraph("De zekering vervangen", h3)]
    s += steps([
        "Trek de stekker van de switch uit de wandcontactdoos. Werk <b>nooit</b> aan de zekering terwijl de switch "
        "onder spanning staat.",
        "Draai het kapje van de zekeringhouder linksom los. Let op dat u niet de hele zekeringhouder meedraait: "
        "houd de houder zo nodig met een tangetje vast.",
        "Haal de oude zekering uit het kapje en plaats een nieuwe van <b>hetzelfde type en dezelfde waarde</b> "
        "(F4AL250V).",
        "Draai het kapje rechtsom weer vast, met de hand en niet te vast.",
        "Steek de stekker weer in de wandcontactdoos. Gaat de nieuwe zekering meteen weer kapot, gebruik de switch "
        "dan niet meer en neem contact op met de leverancier.",
    ])
    s += [box("Let op:", "Vervang de zekering nooit door een zwaardere (meer ampere) en overbrug hem nooit. Dan is "
              "de switch niet meer beveiligd.", "warn"),

          H2("3.5 Stap 3 \u2013 Aansluiten"),
          P("Schakel eerst de <b>ventilatiegroep in de meterkast uit</b>. Sluit daarna aan in deze volgorde:"),
          ]
    s += steps([
        "<b>A.</b> Trek de Perilex-stekker van de ventilatiebox uit de wandcontactdoos.",
        "<b>B.</b> Steek de Perilex-stekker van de switch in de wandcontactdoos.",
        "<b>C.</b> Steek de Perilex-stekker van de ventilatiebox in de uitgang van de switch.",
        "Zet de muurschakelaar op stand 1 en schakel de groep in de meterkast weer in.",
    ])
    s += [drawing_fig(connect_drawing(), "Aansluiten in drie stappen: A. stekker van de ventilatiebox uit de "
                                         "wandcontactdoos, B. switch in de wandcontactdoos, C. stekker van de "
                                         "ventilatiebox in de switch."),
          P("De ventilatiebox gaat direct draaien in de stand van de muurschakelaar, ook als de WiFi nog niet is "
            "ingesteld. Staat de muurschakelaar op 0, dan draait de box in stand Laag (zie 5.1)."),
          box("Tip:", "Duw de stekkers er helemaal in, tot ze vlak tegen de contactdoos zitten. Een Perilex-stekker "
              "past maar op \u00e9\u00e9n manier: de nok aan de rand moet in de uitsparing vallen.", "tip"),
          H2("3.6 Automatische herkenning L1/L3"),
          P("Bij de eerste start kijkt de switch op welke fasedraad spanning staat terwijl de muurschakelaar op "
            "stand 1 staat. Komt de spanning alleen op L1, dan wordt de box als L1-box ingesteld; alleen op L3 "
            "betekent een L3-box. De uitkomst wordt opgeslagen. U kunt dit later altijd controleren of wijzigen "
            "onder <b>Instellingen \u2192 Type Box</b> (zie 8.6)."),
          box("Belangrijk:", "Type Box in de webinterface moet altijd overeenkomen met de stand van de keuzeschakelaar "
              "bovenop de switch: stand I = L1 Permanent (Itho Daalderop, Duco), stand II = L3 Permanent (Orcon, "
              "Zehnder). De keuzeschakelaar regelt de voeding van de switch; Type Box bepaalt welke fasen de switch "
              "voor Midden en Hoog schakelt.", "warn"),
          box("Goed om te weten:", "Zolang de herkenning nog niet heeft plaatsgevonden (bijvoorbeeld omdat de "
              "muurschakelaar op een andere stand stond), gaat de switch uit van L1. Zet de muurschakelaar even op "
              "stand 1 om de herkenning alsnog te laten plaatsvinden.", "info")]

    # 4. WiFi
    s += [H1("4. WiFi instellen"),
          P("Na de eerste installatie of na een reset moet de switch met uw WiFi-netwerk worden verbonden. De switch "
            "werkt op <b>2,4 GHz</b> WiFi.")]
    s += steps(["De WiFi-led op de switch knippert snel: het instelportaal is actief.",
                f"Verbind uw telefoon of laptop met het WiFi-netwerk <b>Ventilatie_Config_AP</b>.",
                f"Er opent automatisch een venster. Gebeurt dat niet, ga dan in uw browser naar {C('http://192.168.4.1')}.",
                "Kies uw eigen WiFi-netwerk, vul het wachtwoord in en klik op <b>Save/Opslaan</b>.",
                "De switch maakt verbinding. Brandt de led constant, dan is de verbinding geslaagd."])
    s += [P(f"Daarna is de switch in uw netwerk bereikbaar via {C('http://ventilatiebox.local')} (de naam kunt u "
            "wijzigen, zie 8.2). Werkt die naam niet op uw apparaat, gebruik dan het IP-adres van de switch. Dat "
            "vindt u in de app of webpagina van uw router, en daarna ook onderaan de startpagina van de switch."),
          box("Tip:", "Geef de switch in uw router een <b>vast IP-adres</b>. Dan blijft hij altijd op hetzelfde adres "
              "bereikbaar, ook op telefoons die .local-namen niet ondersteunen.", "tip"),
          H2("4.1 De webinterface als app op uw telefoon"),
          P("U kunt de webinterface als icoon op het startscherm van uw telefoon zetten:")]
    s += bullets(["<b>Android (Chrome):</b> open de pagina, tik op het menu \u22ee en kies <b>Toevoegen aan "
                  "startscherm</b> (in nieuwere versies: <b>Installeren</b> en <b>snelkoppeling maken</b>).",
                  "<b>Samsung Internet:</b> menu \u2261 \u2192 <b>Pagina toevoegen aan</b> \u2192 <b>Startscherm</b>.",
                  "<b>iPhone/iPad (Safari):</b> tik op de deelknop en kies <b>Zet op beginscherm</b>."])

    # 5. Bediening
    s += [H1("5. Bediening"), H2("5.1 Muurschakelaar"),
          P("De bestaande muurschakelaar blijft altijd werken. Zodra u eraan draait, volgt de ventilatiebox direct "
            "de gekozen stand.")]
    s += bullets(["<b>Voorrang (Manual Override):</b> na het draaien aan de muurschakelaar worden opdrachten van "
                  "Home Assistant, Homey, MQTT en HTTP een instelbare tijd genegeerd (bijv. 30 minuten, zie 8.6). Zo "
                  "overschrijft uw automatisering niet direct een handmatige keuze.",
                  "<b>Stand 0:</b> staat de muurschakelaar op 0, dan houdt de switch de box op stand Laag om de box "
                  "te beschermen. Helemaal uitzetten kan via de webinterface, de Remote, Home Assistant of het "
                  "weekprogramma.",
                  "<b>Weekprogramma:</b> de stand van de muurschakelaar geldt tot het volgende schakelmoment van het "
                  "weekprogramma (zie 6)."])
    s += [H2("5.2 Webinterface"),
          P(f"Ga naar {C('http://ventilatiebox.local')}. De startpagina toont:")]
    s += bullets(["vier grote knoppen: <b>UIT</b>, <b>Laag</b>, <b>Midden</b> en <b>Hoog</b> (de actieve stand heeft "
                  "een donkere rand);",
                  "de huidige status en, als die loopt, de resterende tijd van de Manual Override;",
                  "de status van het weekprogramma met het volgende schakelmoment; tik erop om het programma te "
                  "openen;",
                  "informatie: datum en tijd in de switch, WiFi-netwerk en signaalsterkte, MQTT-status, IP- en "
                  "MAC-adres, de laatste actie van een Remote en de firmwareversie;",
                  "de link <b>Instellingen</b>."])
    s += [P("Een stand kiezen via de webinterface heft een lopende Manual Override direct op. De gekozen stand geldt "
            "tot het volgende schakelmoment van het weekprogramma."),
          figs(("startpagina.png", 52, "De startpagina: de actieve stand (Midden) heeft een donkere rand."),
               ("override.png", 52, "Na bediening met de muurschakelaar of Remote loopt de Manual Override "
                                     "(in seconden).")),
          H2("5.3 Knoppen Test en Reset"),
          P("Onder de uitgang zitten twee knopjes (5 in afb. 2). Met de knop <b>Test</b> bedient u de switch zonder "
            "telefoon en stelt u de WiFi opnieuw in:"),
          table([["Test indrukken", "Wat er gebeurt", "Led tijdens indrukken"],
                 ["Kort (minder dan 2 s)", "Volgende stand: UIT \u2192 Laag \u2192 Midden \u2192 Hoog \u2192 UIT",
                  "\u2013"],
                 ["10 tot 20 seconden, dan loslaten", "WiFi-gegevens wissen; de switch herstart in het "
                  "instelportaal. Overige instellingen blijven bewaard.", "Knippert (0,2 s) na 10 s"],
                 ["Langer dan 20 seconden, dan loslaten", "Fabrieksreset: WiFi, MQTT, tijd- en overige instellingen "
                  "en gekoppelde Remotes worden gewist.", "Knippert zeer snel na 20 s"]], [25, 50, 25]),
          P("Met de knop <b>Reset</b> herstart u de switch, bijvoorbeeld als hij niet meer reageert. Alle "
            "instellingen, gekoppelde Remotes en het weekprogramma blijven bewaard. Na de herstart volgt de "
            "ventilatiebox direct weer de muurschakelaar."),
          H2("5.4 MoreSense Remote"),
          P("De Remote werkt op batterijen en communiceert rechtstreeks met de switch via ESP-NOW. Dat is sneller en "
            "zuiniger dan gewone WiFi. Een actie via de Remote telt als handmatige bediening: hij geldt tot het "
            "volgende schakelmoment en start de Manual Override, net als de muurschakelaar."),
          Paragraph("Led bij het plaatsen van batterijen of na een reset", h3),
          table([["Led", "Betekenis"],
                 ["10 seconden constant aan", "De Remote is gekoppeld en heeft verbinding met de switch."],
                 ["10 seconden knipperen", "De Remote is niet gekoppeld of de switch is buiten bereik. Daarna gaat de "
                  "led uit om de batterij te sparen."]], [30, 70]),
          Paragraph("Koppelen", h3)]
    s += steps(["Open de webinterface en ga naar <b>Instellingen</b>.",
                "Klik op <b>Nieuwe AB Koppelen</b>. Er verschijnt een zwart scherm met een teller van 120 seconden.",
                "Houd op de Remote de bovenste knop (stand UIT) minimaal <b>5 seconden</b> ingedrukt. De led gaat snel "
                "knipperen (zoeken).",
                "Is het koppelen gelukt, dan verschijnt er een melding in uw browser en brandt de led van de Remote "
                "5 seconden constant."])
    s += [figs(("koppelen_ab.png", 48, "Koppelscherm met aftellende teller (120 seconden).")),
          P("U kunt maximaal <b>20 Remotes</b> koppelen. In Instellingen kunt u elke Remote een eigen naam geven "
            "(bijv. <i>Badkamer</i>) of een Remote wissen."),
          Paragraph("Bediening en terugmelding", h3)]
    s += bullets(["Druk kort op een knop: de led gaat direct aan en de Remote verstuurt de opdracht.",
                  "Knippert de led daarna nog een keer kort, dan heeft de switch de opdracht ontvangen en uitgevoerd.",
                  "Blijft die tweede knipper uit, dan is de opdracht niet aangekomen (bijv. buiten bereik) of is de "
                  "switch vergrendeld (zie 9.1)."])

    # 6. Weekprogramma
    s += [H1("6. Weekprogramma"),
          P("Met het weekprogramma laat u de ventilatie automatisch op vaste tijden van stand wisselen, bijvoorbeeld "
            "hoger tijdens het douchen in de ochtend en tijdens het koken, en laag 's nachts. Het werkt vergelijkbaar "
            "met een programmeerbare thermostaat."),
          H2("6.1 Hoe het werkt")]
    s += bullets(["Per dag stelt u maximaal <b>8 schakelmomenten</b> in. Elk schakelmoment bestaat uit een tijd en een "
                  "stand (UIT, Laag, Midden of Hoog).",
                  "Een stand geldt <b>tot het volgende schakelmoment</b>, ook over middernacht heen. Heeft een dag geen "
                  "schakelmomenten, dan loopt de laatste stand van de vorige dag de hele dag door.",
                  "Bedient iemand de ventilatie handmatig (muurschakelaar, Remote, webinterface, Home Assistant, Homey, "
                  "MQTT of HTTP), dan geldt die keuze tot het volgende schakelmoment. Daarna neemt het programma het "
                  "weer over.",
                  "Bij een nieuw schakelmoment vervalt ook een lopende Manual Override.",
                  "Na een stroomstoring of herstart past de switch de stand van het programma toe zodra de tijd "
                  "bekend is."])
    s += [KeepTogether([Spacer(1, 4), week_chart(),
                        P("<i>Voorbeeld: op werkdagen om 06:30 Midden, 08:30 Laag, 17:30 Hoog, 18:30 Midden en 23:00 "
                          "Laag; op zaterdag later op; op zondag geen schakelmomenten (de stand Laag van "
                          "zaterdagavond loopt door).</i>", small)]),
          H2("6.2 Het programma instellen")]
    s += steps(["Tik op de startpagina op <b>Weekprogramma</b>.",
                "Bovenaan ziet u een weekoverzicht met zeven gekleurde balken van 0 tot 24 uur. Tik op een dag om die "
                "te bewerken.",
                "Tik op <b>+ Schakelmoment</b> en stel de tijd en de stand in. Met <b>\u2715</b> verwijdert u een "
                "schakelmoment.",
                "Zet bovenaan <b>Programma actief</b> aan.",
                "Tik op <b>Opslaan</b>. De knop meldt kort <i>Opgeslagen</i>. Zolang er niet-opgeslagen wijzigingen "
                "zijn, staat er een sterretje achter Opslaan."])
    s += [figs(("weekprogramma_aan.png", 72, "Programma aan/uit, datum en tijd in de switch en het volgende "
                                              "schakelmoment.")),
          figs(("weekprogramma_overzicht.png", 66, "Het weekoverzicht. Tik op een dag om die te bewerken."),
               ("weekprogramma_dag.png", 60, "Een dag bewerken: schakelmomenten, kopi\u00ebren naar andere dagen en "
                                             "wissen.")),
          box("Goed om te weten:", "Bij het opslaan of aanzetten van het programma past de switch direct de stand toe "
              "die op dat moment volgens het programma hoort. Een handmatige keuze van dat moment vervalt dan.", "info"),
          H2("6.3 Dagen kopi\u00ebren en wissen")]
    s += bullets(["<b>Kopi\u00ebren:</b> stel \u00e9\u00e9n dag in, vink onder <b>Kopieer deze dag naar</b> de gewenste "
                  "dagen aan (of <b>Alle</b>) en tik op <b>Kopieer</b>. Handig om bijvoorbeeld maandag naar dinsdag "
                  "t/m vrijdag te kopi\u00ebren.",
                  "<b>Wissen:</b> met <b>Wis deze dag</b> verwijdert u alle schakelmomenten van de gekozen dag.",
                  "Vergeet niet daarna op <b>Opslaan</b> te tikken."])
    s += [H2("6.4 Kleuren in het weekoverzicht"),
          table([["Kleur", "Stand"], ["Grijs", "UIT"], ["Lichtgroen", "Laag"], ["Groen", "Midden"],
                 ["Donkergroen", "Hoog"],
                 ["Gestreept", "Deel van de dag v\u00f3\u00f3r het eerste schakelmoment: hier loopt de laatste stand "
                  "van de vorige dag door. Wijzigt u de laatste stand van een dag, dan verandert dit gestreepte deel "
                  "van de volgende dag(en) dus mee."]], [20, 80]),
          H2("6.5 Programma tijdelijk uitzetten"),
          P("Zet <b>Programma actief</b> uit en tik op <b>Opslaan</b>, bijvoorbeeld tijdens een vakantie. Het "
            "programma blijft bewaard. Aan- en uitzetten kan ook vanuit Home Assistant (schakelaar "
            "<i>Weekprogramma</i>, zie 11.9) of een ander smart home-systeem (zie 10)."),
          box("Tijd nodig:", "Het weekprogramma heeft de juiste tijd nodig. Die haalt de switch op bij een tijdserver "
              "(zie 8.5). Is de tijd onbekend, dan meldt de pagina dat en voert de switch geen schakelmomenten uit.",
              "info")]

    # 7. Voorrang
    s += [H1("7. Wie heeft voorrang?"),
          P("De switch kan vanuit veel kanten bediend worden. Deze regels bepalen wat er gebeurt:"),
          table([["Bron", "Geldt tot", "Start Manual Override?", "Geblokkeerd tijdens Override?"],
                 ["Muurschakelaar", "volgende schakelmoment", "Ja", "Nee (heeft altijd voorrang)"],
                 ["Remote", "volgende schakelmoment", "Ja", "Nee"],
                 ["Webinterface / Test-knop", "volgende schakelmoment", "Nee, heft hem op", "Nee"],
                 ["Home Assistant / MQTT", "volgende schakelmoment", "Nee", "Ja"],
                 ["Homey", "volgende schakelmoment", "Nee", "Ja"],
                 ["HTTP (zonder source=web)", "volgende schakelmoment", "Nee", "Ja"],
                 ["HTTP met &amp;source=web", "volgende schakelmoment", "Nee, heft hem op", "Nee"],
                 ["Weekprogramma", "volgende schakelmoment", "Nee, heft hem op", "Nee"]], [28, 24, 22, 26]),
          P("<b>Kortom:</b> de fysieke bediening (muurschakelaar en Remote) is leidend. Automatiseringen kunnen de "
            "ventilatie pas weer aansturen als de Manual Override is verlopen of als het volgende schakelmoment is "
            "bereikt.")]

    # 8. Instellingen
    s += [H1("8. Instellingen"),
          P("Tik onderaan de startpagina op <b>Instellingen</b>. De meeste instellingen worden na <b>Opslaan</b> direct "
            "bewaard, waarna de switch herstart."),
          H2("8.1 Afstandsbedieningen"),
          P("Hier koppelt u nieuwe Remotes (zie 5.4), geeft u ze een naam (maximaal 30 tekens, bevestigen met "
            "<b>OK</b>) of verwijdert u ze met <b>Wis</b>."),
          figs(("afstandsbedieningen.png", 66, "Gekoppelde Remotes met eigen naam.")),
          H2("8.2 Netwerk"),
          P(f"<b>Hostname:</b> de naam waarmee de switch in uw netwerk bereikbaar is. Standaard is dat "
            f"{C('ventilatiebox')}, dus {C('http://ventilatiebox.local')}. Heeft u meerdere switches, geef ze dan elk "
            f"een eigen naam, bijv. {C('ventilatie-boven')}. Home Assistant gebruikt deze naam ook als naam van het "
            "apparaat."),
          H2("8.3 MQTT"),
          P(f"Vink <b>MQTT Actief</b> aan en vul de gegevens van uw MQTT-server (broker) in: server, poort (standaard "
            f"{C('1883')}), gebruikersnaam en wachtwoord, en de topics (standaard {C('ventilatie/state')} en "
            f"{C('ventilatie/command')}). Met het vinkje <b>Home Assistant discovery</b> (standaard aan) meldt de "
            "switch zich automatisch aan bij Home Assistant. Hoofdstuk 11 legt stap voor stap uit wat u waar invult."),
          figs(("mqtt.png", 52, "MQTT-instellingen met het vinkje Home Assistant discovery."),
               ("netwerk.png", 52, "Hostname van de switch.")),
          box("Goed om te weten:", "Het wachtwoordveld blijft om veiligheidsredenen leeg. Laat het leeg om het "
              "bestaande wachtwoord te behouden; vul het alleen in als u het wilt wijzigen.", "info"),
          H2("8.4 WiFi wijzigen"),
          P("Kies een ander netwerk uit de lijst, vul het wachtwoord in en tik op <b>Verbinden</b>. Lukt de verbinding "
            "niet binnen 15 seconden, dan keert de switch automatisch terug naar het vorige netwerk."),
          H2("8.5 Tijd"),
          P("De switch haalt de datum en tijd op bij een <b>tijdserver</b> (NTP). Hier ziet u de huidige datum en tijd "
            "in de switch en hoe lang geleden de laatste synchronisatie was."),
          table([["Instelling", "Uitleg"],
                 ["Tijdserver 1", f"Standaard {C('nl.pool.ntp.org')}."],
                 ["Tijdserver 2", f"Reserve, standaard {C('time.cloudflare.com')}. Mag leeg blijven."],
                 ["Land / tijdzone", "Kies uw land. Zomer- en wintertijd worden daarna automatisch toegepast. Alle "
                  "Europese landen staan in de lijst; met <b>Aangepast</b> kunt u een eigen tijdzone in POSIX-notatie "
                  "invullen."]], [25, 75]),
          figs(("tijd.png", 54, "Tijdservers en land/tijdzone."), ("wifi.png", 54, "Ander WiFi-netwerk kiezen "
                                                                                     "(zie 8.4).")),
          box("Tip:", "Heeft uw netwerk geen internet? Vul dan bij Tijdserver 1 het IP-adres in van een apparaat in uw "
              "eigen netwerk dat als tijdserver werkt, zoals veel routers, een NAS of Home Assistant met een "
              "NTP-add-on.", "tip"),
          H2("8.6 Algemene instellingen"),
          table([["Instelling", "Uitleg"],
                 ["Override (minuten)", "Hoe lang Home Assistant, Homey, MQTT en HTTP genegeerd worden nadat iemand de "
                  "muurschakelaar of Remote heeft gebruikt (0 tot 1440 minuten). Bij 0 is er geen blokkade."],
                 ["Type Box", "L1 Permanent (Itho Daalderop, Duco) of L3 Permanent (Orcon, Zehnder): welke fasedraad "
                  "uw box altijd nodig heeft (zie 2.1). Wordt bij installatie automatisch herkend. Moet overeenkomen "
                  "met de keuzeschakelaar bovenop de switch (zie 3.3)."],
                 ["Muurschakelaar: Midden en Hoog omwisselen", "Aanvinken als stand 2 van de muurschakelaar Hoog geeft "
                  "en stand 3 Midden (zie 8.7)."],
                 ["Homey Actief", "Zet de koppeling met Homey Pro (Homeyduino) aan of uit."]], [25, 75]),
          figs(("instellingen.png", 54, "Algemene instellingen, met het vinkje voor de muurschakelaar (zie 8.7).")),
          H2("8.7 Muurschakelaar: Midden en Hoog omwisselen"),
          P("Soms is de muurschakelaar verkeerd bedraad: stand 2 geeft dan Hoog en stand 3 Midden. Dat corrigeert u "
            "met \u00e9\u00e9n vinkje, zonder de bedrading aan te passen.")]
    s += steps(["Open <b>Instellingen</b>.", "Vink <b>Muurschakelaar: Midden en Hoog omwisselen</b> aan.",
                "Tik op <b>Opslaan</b>. De switch herstart.",
                "Controleer het resultaat: stand 2 van de muurschakelaar moet nu Midden geven en stand 3 Hoog."])
    s += [box("Goed om te weten:", "Het vinkje verandert alleen hoe de switch de muurschakelaar leest. De bediening via "
              "de webinterface, de Remote, Home Assistant, Homey, MQTT en het weekprogramma verandert niet.", "info"),
          H2("8.8 Systeem")]
    s += bullets(["<b>Firmware-update:</b> kies een nieuw .bin-bestand en tik op <b>Update</b>. Een groene balk toont de "
                  "voortgang. Na een geslaagde update herstart de switch automatisch; mislukt de update, dan krijgt u "
                  "een melding en blijft de oude firmware actief. Uw instellingen en weekprogramma blijven bewaard.",
                  "<b>Herstarten:</b> start de switch opnieuw op.",
                  "<b>Factory Reset:</b> wist alle instellingen, WiFi-gegevens en gekoppelde Remotes."])
    s += [figs(("systeem.png", 54, "Firmware-update, herstarten en fabrieksreset.")),
          box("Let op:", "Schakel tijdens een firmware-update de stroom niet uit en sluit de pagina niet.", "warn")]

    # 9. Beveiligingen
    s += [H1("9. Beveiligingen"), H2("9.1 Kookgroep-beveiliging (Emergency Lock)"),
          P("Een Perilex-aansluiting voor een kookplaat ziet er hetzelfde uit als die voor een ventilatiebox, maar "
            "heeft spanning op meerdere fasen tegelijk. Aansluiten op zo'n kookgroep kan schade veroorzaken.")]
    s += bullets(["<b>Detectie:</b> staat er langer dan een fractie van een seconde spanning op L1, L2 \u00e9n L3 "
                  "tegelijk, dan gaat de switch in de beveiligingsstand.",
                  "<b>Actie:</b> alle uitgangen worden uitgeschakeld en blijven uit. Opdrachten van de webinterface, "
                  "Remote, Home Assistant, Homey, MQTT, HTTP en het weekprogramma worden niet uitgevoerd.",
                  "<b>Melding:</b> de led knippert snel, de webinterface toont een rode gevarenmelding en Home "
                  "Assistant/MQTT/Homey krijgen de vergrendeling door (in Home Assistant: <i>Noodvergrendeling</i> "
                  "staat op <i>Probleem</i>).",
                  "<b>Opheffen:</b> haal de switch uit het stopcontact, sluit hem aan op de juiste "
                  "ventilatie-aansluiting en steek hem weer in."])
    s += [figs(("gevaar.png", 54, "Gevarenmelding bij aansluiting op een kookgroep.")),
          H2("9.2 Overige beveiligingen")]
    s += bullets(["<b>Permanent Phase Guard:</b> de permanente fase blijft tijdens het wisselen van stand altijd "
                  "ingeschakeld (zie 2.2).",
                  "<b>Ventilatie altijd aan bij installatie:</b> ook zonder WiFi volgt de box de muurschakelaar.",
                  "<b>Ontstoorde schakelaar-ingangen:</b> de muurschakelaar wordt pas gevolgd als de stand 150 ms "
                  "stabiel is, zodat tussenstanden tijdens het draaien geen effect hebben.",
                  "<b>Veilige WiFi-wijziging:</b> mislukt het verbinden met een nieuw netwerk, dan keert de switch "
                  "terug naar het vorige."])

    # 10. Smart home
    s += [H1("10. Smart home-koppelingen"),
          P("De switch werkt met verschillende smart home-systemen. Gebruikt u <b>Home Assistant</b>, lees dan eerst "
            "10.2: daar kiest u tussen twee manieren van koppelen, elk met een eigen stappenplan voor beginners."),
          H2("10.1 Homey Pro")]
    s += steps(["Zet in Instellingen <b>Homey Actief</b> aan en tik op <b>Opslaan</b>.",
                "Installeer de app <b>Homeyduino</b> op uw Homey Pro.",
                "Voeg in Homey een apparaat toe: <b>Homeyduino</b> \u2192 kies de MoreSense Switch. Het apparaat "
                "verschijnt als ventilator."])
    s += [P("De stand wordt bediend met de dim-schuif:"),
          table([["Dim-waarde", "Stand"], ["0%", "UIT"], ["1% \u2013 33%", "Laag"], ["34% \u2013 66%", "Midden"],
                 ["67% \u2013 100%", "Hoog"]], [30, 70]),
          P("In flows gebruikt u de DAN-kaart <b>Dim naar</b> om de stand te wijzigen en de ALS-kaart <b>Dim-waarde is "
            "veranderd</b> om op een standwijziging te reageren."),
          H2("10.2 Home Assistant: welke manier kiest u?"),
          P("U kunt de switch op twee manieren aan Home Assistant koppelen. Beide werken binnen uw eigen netwerk, "
            "zonder internet of cloud. Kies er één; gebruik ze niet allebei tegelijk, dan krijgt u alles "
            "dubbel."),
          table([["", "A. MQTT (hoofdstuk 11)", "B. REST / HTTP-API (hoofdstuk 12)"],
                 ["Wat installeert u?", "De Mosquitto broker (MQTT-server) als add-on", "Niets extra; alleen een "
                  "stuk YAML in de configuratie"],
                 ["Configuratiebestanden aanpassen?", "Nee, alles met de muis", "Ja: configuration.yaml en "
                  "één YAML-bestand (kopiëren uit deze handleiding)"],
                 ["Apparaat in Home Assistant", "Wordt automatisch aangemaakt", "Losse entiteiten die u zelf "
                  "toevoegt"],
                 ["Snelheid van terugmelding", "Direct (binnen een seconde)", "Binnen 10 seconden (instelbaar)"],
                 ["Belasting netwerk", "Alleen berichten bij een wijziging (en elke minuut)", "Home Assistant vraagt "
                  "elke 10 seconden de status op"],
                 ["Geschikt voor", "Vrijwel iedereen: <b>aanbevolen</b>", "Wie geen MQTT-server wil, of Home "
                  "Assistant Container/Core zonder add-ons gebruikt"]], [24, 38, 38]),
          H2("10.3 MQTT-berichten (voor gevorderden)"),
          P(f"Deze paragraaf is bedoeld voor wie zelf met MQTT werkt (bijv. Node-RED of een ander systeem). Voor Home "
            "Assistant hoeft u hier niets mee: de switch regelt dat zelf (zie 11)."),
          P(f"De switch publiceert zijn status naar het state-topic (standaard {C('ventilatie/state')}) bij elke "
            "wijziging, bij het verbinden en daarnaast elke minuut. Het bericht wordt als <i>retained</i> verstuurd: "
            "de MQTT-server bewaart het laatste bericht, zodat een nieuwe luisteraar direct de actuele stand kent."),
          codeblock('{\n  "speed": 2,\n  "lx_perm": 1,\n  "lock": false,\n  "last_change": "2026-12-13 14:30:05",\n'
                    '  "override_remaining": 0,\n  "schedule": true\n}'),
          table([["Veld", "Betekenis"],
                 ["speed", "Huidige stand: 0 = UIT, 1 = Laag, 2 = Midden, 3 = Hoog"],
                 ["lx_perm", "Permanente fase: 1 (L1) of 3 (L3); 0 = nog niet herkend"],
                 ["lock", "true als de kookgroep-beveiliging actief is"],
                 ["last_change", "Datum en tijd van de laatste standwijziging"],
                 ["override_remaining", "Resterende seconden van de Manual Override"],
                 ["schedule", "true als het weekprogramma actief is"]], [25, 75]),
          P(f"Opdrachten stuurt u als JSON naar het command-topic (standaard {C('ventilatie/command')}):"),
          codeblock('{"speed": 3}          stand instellen (0-3); genegeerd tijdens een Manual Override\n'
                    '{"state": "ON"}       aanzetten in de laatst gebruikte stand (als de stand UIT is)\n'
                    '{"state": "OFF"}      uitzetten (stand 0)\n'
                    '{"schedule": true}    weekprogramma aanzetten\n'
                    '{"schedule": false}   weekprogramma uitzetten'),
          Paragraph("Beschikbaarheid en Home Assistant discovery", h3),
          P(f"De switch meldt op {C('smartswitch/&lt;id&gt;/status')} of hij {C('online')} of {C('offline')} is "
            f"(&lt;id&gt; = het MAC-adres zonder dubbele punten, in kleine letters, bijv. {C('48aff3c603c8')}). Valt "
            f"de verbinding weg, dan zet de MQTT-server dit zelf op {C('offline')} (<i>Last Will</i>). Met het vinkje "
            f"<b>Home Assistant discovery</b> aan publiceert de switch bovendien de configuratie van zijn entiteiten "
            f"op {C('homeassistant/&lt;type&gt;/&lt;id&gt;/&lt;object&gt;/config')}. Start Home Assistant opnieuw "
            f"(bericht {C('online')} op {C('homeassistant/status')}), dan stuurt de switch die configuratie "
            "opnieuw."),
          H2("10.4 HTTP-API"),
          P(f"Alle adressen beginnen met {C('http://ventilatiebox.local')} (of het IP-adres van de switch)."),
          table([["Adres", "Functie", "Antwoord"],
                 [C("/set?speed=X"), "Stand instellen (X = 0, 1, 2 of 3). Wordt geweigerd tijdens een Manual "
                  "Override.", "OK, Override active, 400 bij een ongeldige stand, 423 bij Emergency Lock"],
                 [C("/set?speed=X&amp;source=web"), "Stand instellen en een lopende Manual Override opheffen.", "OK"],
                 [C("/status_api"), "Volledige status als JSON (zie hieronder).", "JSON"],
                 [C("/last_change"), "Seconden sinds de laatste handmatige bediening (muurschakelaar of Remote).",
                  "getal"],
                 [C("/schedule_api"), "Weekprogramma en tijdstatus als JSON.", "JSON"],
                 [C("/schedule_api?enable=1"), "Weekprogramma aanzetten (enable=0 = uitzetten).", "JSON"]],
                [34, 42, 24]),
          Paragraph("Velden van /status_api", h3),
          table([["Veld", "Betekenis"],
                 ["speed", "Huidige stand (0\u20133)"],
                 ["lx_perm", "Permanente fase (1 of 3; 0 = nog niet herkend)"],
                 ["lock", "1 als de kookgroep-beveiliging actief is, anders 0"],
                 ["ssid / rssi", "WiFi-netwerk en signaalsterkte (procent en dBm)"],
                 ["ip / mac", "IP- en MAC-adres van de switch"],
                 ["last_remote", "Laatste actie van een Remote, bijv. Badkamer (HOOG)"],
                 ["last_change", "Seconden sinds de laatste handmatige bediening"],
                 ["override_remaining", "Resterende seconden van de Manual Override"],
                 ["mqtt_conn", "1 als de switch met de MQTT-server verbonden is"],
                 ["schedule / next", "Weekprogramma aan (1) of uit (0) en het volgende schakelmoment, bijv. vandaag "
                  "17:30 Hoog"],
                 ["switch_in / switch_pos", "Fases die de muurschakelaar nu doorgeeft (bijv. L1 + L3) en de "
                  "bijbehorende stand (0\u20133; 99 = spanning op alle fasen)"],
                 ["time_ok / time", "1 als de tijd bekend is; datum en tijd in de switch, bijv. zo 13-12-2026 "
                  "10:24:05"],
                 ["version", "Firmwareversie"]], [25, 75])]

    s += home_assistant()
    s += home_assistant_rest()

    # 12. Leds
    s += [H1("13. Led-indicaties"), H2("13.1 Switch (WiFi-led)"),
          table([["Led", "Betekenis"],
                 ["Constant aan", "Verbonden met WiFi"],
                 ["Traag knipperen", "Geen WiFi-verbinding; de switch probeert elke minuut opnieuw te verbinden"],
                 ["Snel knipperen", "WiFi-instelportaal actief (netwerk Ventilatie_Config_AP)"],
                 ["Knipperen tijdens indrukken Test-knop (na 10 s)", "Loslaten wist de WiFi-gegevens"],
                 ["Zeer snel knipperen tijdens indrukken Test-knop (na 20 s)", "Loslaten voert een fabrieksreset uit"],
                 ["Snel knipperen + rode melding in webinterface", "Kookgroep-beveiliging actief (zie 9.1)"]],
                [40, 60]),
          H2("13.2 Remote"),
          table([["Led", "Betekenis"],
                 ["10 s constant aan na plaatsen batterijen", "Gekoppeld en verbinding met de switch"],
                 ["10 s knipperen na plaatsen batterijen", "Niet gekoppeld of switch buiten bereik"],
                 ["Snel knipperen", "Zoeken tijdens het koppelen"],
                 ["5 s constant aan tijdens koppelen", "Koppelen gelukt"],
                 ["Aan bij indrukken, daarna een tweede korte knipper", "Opdracht ontvangen en uitgevoerd"],
                 ["Geen tweede knipper", "Opdracht niet aangekomen of switch vergrendeld"]], [40, 60])]

    # 13. Problemen
    problems = [
        ("De ventilatiebox draait niet.", "Controleer of de ventilatiegroep in de meterkast aan staat en of beide "
         "stekkers goed vastzitten. Kijk in de webinterface of de stand niet op UIT staat (bijvoorbeeld door het "
         "weekprogramma) en of er geen rode gevarenmelding staat."),
        ("Aan de muur geeft stand 2 Hoog en stand 3 Midden.", "De muurschakelaar is verkeerd bedraad. Vink onder "
         "Instellingen het vakje <b>Muurschakelaar: Midden en Hoog omwisselen</b> aan (zie 8.7)."),
        ("De switch reageert niet en de leds blijven uit.", "Controleer de stand van de keuzeschakelaar bovenop de "
         "switch (zie 3.3). Staat die in het midden (0) of verkeerd voor uw installatie, dan krijgt de switch geen "
         "voeding. Haal de switch "
         "eerst uit het stopcontact voordat u de keuzeschakelaar verzet. Staat de keuzeschakelaar goed, dan is "
         "waarschijnlijk de zekering doorgebrand (zie 3.4)."),
        ("De box draait verkeerd: Laag is te hard of Hoog doet niets.", "Waarschijnlijk is het type box verkeerd "
         "ingesteld. Controleer of de keuzeschakelaar bovenop de switch en <b>Instellingen \u2192 Type Box</b> allebei "
         "bij het merk van uw box passen (stand I / L1 voor Itho Daalderop en Duco, stand II / L3 voor Orcon en "
         "Zehnder)."),
        ("http://ventilatiebox.local werkt niet.", "Niet alle apparaten (vooral sommige Android-telefoons) "
         "ondersteunen .local-namen. Gebruik het IP-adres van de switch en geef hem een vast IP-adres in uw router."),
        ("Mijn automatisering (Home Assistant/Homey/MQTT/HTTP) doet niets.", "Waarschijnlijk loopt er een Manual "
         "Override omdat iemand de muurschakelaar of Remote heeft gebruikt. De resterende tijd staat op de "
         "startpagina (en in Home Assistant bij <i>Override resterend</i>). Wacht tot die verlopen is, of verkort de "
         "override-tijd in Instellingen."),
        ("De switch verschijnt niet in Home Assistant.", "Zie de tabel in paragraaf 11.15 (MQTT) of 12.12 (REST)."),
        ("Het weekprogramma schakelt niet.", "Controleer of <b>Programma actief</b> aan staat en is opgeslagen, en of "
         "de datum en tijd in de switch kloppen. Staat er <i>Tijd onbekend</i>, controleer dan de tijdservers onder "
         "<b>Instellingen \u2192 Tijd</b>."),
        ("De tijd klopt niet (een uur verschil).", "Kies onder <b>Instellingen \u2192 Tijd</b> het juiste land. Zomer- "
         "en wintertijd worden dan automatisch goed toegepast."),
        ("Mijn handmatige keuze werd overschreven.", "Een handmatige keuze geldt tot het volgende schakelmoment van "
         "het weekprogramma. Ook bij het opslaan of aanzetten van het programma wordt direct de stand van het "
         "programma toegepast."),
        ("De Remote reageert niet (geen tweede knipper).", "Controleer de batterijen en kom dichter bij de switch. "
         "Knippert de led 10 seconden na het plaatsen van de batterijen, koppel de Remote dan opnieuw (zie 5.4)."),
        ("De switch heeft geen WiFi meer na het wijzigen van het netwerk.", "Na 15 seconden keert hij terug naar het "
         "vorige netwerk. Lukt ook dat niet, houd dan de knop Test 10 tot 20 seconden ingedrukt om de WiFi opnieuw in te "
         "stellen (zie 4)."),
        ("Er staat een rode gevarenmelding en de box staat uit.", "De switch is aangesloten op een aansluiting met "
         "spanning op alle drie de fasen (zoals een kookgroep). Haal hem direct uit het stopcontact en sluit hem aan "
         "op de ventilatie-aansluiting."),
    ]
    s += [H1("14. Problemen oplossen")]
    for q, a in problems:
        s += [KeepTogether([Paragraph(q, h3), P(a)])]

    # 14. Technische gegevens
    s += [H1("15. Technische gegevens"),
          table([["Onderdeel", "Specificatie"],
                 ["Aansluiting", "Perilex 5-polig (N, PE, L1, L2, L3), 230 V wisselspanning"],
                 ["Standen", "UIT, Laag, Midden, Hoog"],
                 ["Draadloos", "WiFi 2,4 GHz; ESP-NOW voor de Remote"],
                 ["Remotes", "Maximaal 20 per switch"],
                 ["Weekprogramma", "7 dagen, maximaal 8 schakelmomenten per dag"],
                 ["Tijd", "NTP (2 instelbare servers), tijdzones voor heel Europa met automatische "
                  "zomer-/wintertijd"],
                 ["Koppelingen", "Webinterface, Home Assistant (MQTT discovery of REST), Homey Pro (Homeyduino), MQTT (JSON), "
                  "HTTP-API"],
                 ["MQTT", "MQTT 3.1.1, poort instelbaar (standaard 1883), zonder TLS; retained status, Last Will "
                  "(online/offline)"],
                 ["Updates", "Firmware-update via de webinterface (.bin-bestand)"],
                 ["Firmware", FIRMWARE]], [25, 75]),
          Spacer(1, 10),
          P("<i>MoreSense \u2013 Smart Control for Traditional Systems.</i>", small)]
    return s


def home_assistant():
    s = [PageBreak(), H1("11. Home Assistant koppelen via MQTT (aanbevolen)"),
         P("In dit hoofdstuk koppelt u de switch aan <b>Home Assistant</b>, ook als u nog nooit met MQTT heeft "
           "gewerkt. U installeert eerst een MQTT-server in Home Assistant, daarna zet u de MQTT-koppeling van Home "
           "Assistant aan en tot slot vertelt u de switch waar die server staat. De switch verschijnt daarna "
           "<b>vanzelf</b> als apparaat in Home Assistant: u hoeft geen YAML of configuratiebestanden te schrijven."),
         P("Reken op ongeveer 15 tot 20 minuten. Volg de stappen in deze volgorde. Wilt u liever geen MQTT-server "
           "installeren, gebruik dan de REST-koppeling uit hoofdstuk 12."),
         H2("11.1 Eerst even uitleg: wat is MQTT?"),
         P("MQTT is een eenvoudige \u2018taal\u2019 waarmee slimme apparaten berichten uitwisselen. Het werkt als een "
           "<b>postkantoor</b>:"),
         ]
    s += bullets([
        "De <b>MQTT-server</b> (ook wel <i>broker</i> genoemd) is het postkantoor. Hij ontvangt berichten en geeft ze "
        "door aan iedereen die daarom heeft gevraagd. In Home Assistant heet deze server <b>Mosquitto broker</b>.",
        "Een <b>MQTT-client</b> is een apparaat of programma dat berichten verstuurt of ontvangt. In deze koppeling "
        "zijn er twee clients: de <b>SmartSwitch</b> en <b>Home Assistant</b> zelf (via de MQTT-integratie).",
        f"Elk bericht heeft een <b>topic</b>: een soort adres op de envelop, bijvoorbeeld {C('ventilatie/state')}. "
        "Wie zich op een topic <i>abonneert</i>, krijgt alle berichten met dat adres.",
    ])
    s += [P("De switch stuurt zijn stand naar de MQTT-server; Home Assistant leest die mee en toont hem. Kiest u in "
            "Home Assistant een andere stand, dan stuurt Home Assistant een opdracht via de server naar de switch."),
          KeepTogether([Spacer(1, 4), mqtt_diagram(), Spacer(1, 6)]),
          box("Goed om te weten:", "Met <b>Home Assistant discovery</b> stuurt de switch bovendien een "
              "\u2018visitekaartje\u2019 naar Home Assistant met daarop welke knoppen en sensoren hij heeft. Daardoor "
              "maakt Home Assistant het apparaat automatisch aan.", "info"),
          H2("11.2 Wat heeft u nodig?")]
    s += bullets([
        "Een werkende <b>Home Assistant</b>-installatie (bijv. Home Assistant Green, Yellow, een Raspberry Pi of een "
        "virtuele machine) met <b>Home Assistant OS</b>. Daarmee kunt u add-ons zoals de MQTT-server met \u00e9\u00e9n "
        "klik installeren. Gebruikt u Home Assistant <i>Container</i> of <i>Core</i> (zonder add-ons), lees dan "
        "eerst 11.14.",
        "Een account in Home Assistant met <b>beheerdersrechten</b> (het eerste account dat u ooit heeft aangemaakt "
        "is dat altijd).",
        "De SmartSwitch is al met uw WiFi verbonden en u kunt de webinterface openen (zie hoofdstuk 4).",
        "De switch en Home Assistant zitten in <b>hetzelfde netwerk</b> (meestal: aan dezelfde router).",
        "Pen en papier, of een notitie op uw telefoon, voor het IP-adres, de gebruikersnaam en het wachtwoord die u "
        "onderweg tegenkomt.",
    ])
    s += [box("Tip:", "De namen van menu's en knoppen kunnen per versie van Home Assistant net iets anders zijn. Staat "
              "de taal van Home Assistant op Engels, dan heet bijvoorbeeld <i>Instellingen</i> \u201cSettings\u201d en "
              "<i>Apparaten &amp; diensten</i> \u201cDevices &amp; services\u201d. In de stappen hieronder staat de "
              "Engelse naam soms tussen haakjes.", "tip"),

          H2("11.3 Stap 1 \u2013 Geavanceerde modus aanzetten"),
          P("Een aantal menu's die u straks nodig heeft (zoals het beheer van gebruikers) zijn pas zichtbaar in de "
            "geavanceerde modus.")]
    s += steps([
        "Open Home Assistant in uw browser of in de app.",
        "Klik linksonder op uw <b>naam</b> (of uw initialen). U komt in uw <b>Profiel</b>.",
        "Zet de schakelaar <b>Geavanceerde modus</b> (<i>Advanced mode</i>) aan.",
    ])
    s += [H2("11.4 Stap 2 \u2013 De MQTT-server installeren (Mosquitto broker)"),
          P("Nu installeert u het \u2018postkantoor\u2019. Dat gaat via de add-on-winkel van Home Assistant.")]
    s += steps([
        "Ga naar <b>Instellingen</b> (<i>Settings</i>) \u2192 <b>Add-ons</b>.",
        "Klik rechtsonder op <b>Add-on winkel</b> (<i>Add-on store</i>).",
        "Typ in het zoekveld <b>Mosquitto</b> en klik op <b>Mosquitto broker</b> (de offici\u00eble add-on van Home "
        "Assistant).",
        "Klik op <b>Installeren</b> (<i>Install</i>). Dit kan een paar minuten duren.",
        "Zet na de installatie <b>Starten bij opstarten</b> (<i>Start on boot</i>) en <b>Watchdog</b> aan. Dan start "
        "de MQTT-server vanzelf na een herstart of storing.",
        "Klik op <b>Starten</b> (<i>Start</i>).",
        "Controleer op het tabblad <b>Logboek</b> (<i>Log</i>) dat er geen rode foutmeldingen staan. U ziet onder meer "
        "een regel met <i>mosquitto version \u2026 running</i>.",
    ])
    s += [box("Goed om te weten:", "U hoeft in de configuratie van de Mosquitto-add-on niets te veranderen. Hij "
              f"luistert standaard op poort {C('1883')}, en dat is precies wat de switch gebruikt.", "info"),

          H2("11.5 Stap 3 \u2013 Een gebruiker voor de switch aanmaken"),
          P("De MQTT-server laat alleen apparaten toe die een geldige gebruikersnaam en wachtwoord opgeven. U maakt "
            "daarom in Home Assistant een aparte gebruiker aan voor de switch. Die gebruiker heeft verder geen "
            "rechten in Home Assistant nodig.")]
    s += steps([
        "Ga naar <b>Instellingen</b> \u2192 <b>Personen</b> (<i>People</i>) en open het tabblad <b>Gebruikers</b> "
        "(<i>Users</i>). Ziet u dat tabblad niet, controleer dan of de geavanceerde modus aan staat (stap 1).",
        "Klik op <b>Gebruiker toevoegen</b> (<i>Add user</i>).",
        f"Vul bij <b>Weergavenaam</b> bijvoorbeeld {C('SmartSwitch')} in en bij <b>Gebruikersnaam</b> "
        f"{C('smartswitch')} (alleen kleine letters, geen spaties).",
        "Bedenk een <b>wachtwoord</b> en vul het twee keer in. Schrijf de gebruikersnaam en het wachtwoord op: u "
        "heeft ze straks nodig in de switch. Gebruik maximaal 39 tekens.",
        "Laat <b>Beheerder</b> (<i>Administrator</i>) <b>uit</b> staan.",
        "Klik op <b>Aanmaken</b> (<i>Create</i>).",
    ])
    s += [box("Let op:", f"Gebruik niet de namen {C('homeassistant')} of {C('addons')}: die zijn gereserveerd voor "
              "Home Assistant zelf en worden door de MQTT-server geweigerd.", "warn"),

          H2("11.6 Stap 4 \u2013 De MQTT-integratie toevoegen (de client van Home Assistant)"),
          P("De MQTT-server draait nu, maar Home Assistant zelf luistert er nog niet naar. Daarvoor voegt u de "
            "<b>MQTT-integratie</b> toe. Meestal heeft Home Assistant de nieuwe server al zelf gevonden.")]
    s += steps([
        "Ga naar <b>Instellingen</b> \u2192 <b>Apparaten &amp; diensten</b> (<i>Devices &amp; services</i>).",
        "Bovenaan, onder <b>Ontdekt</b> (<i>Discovered</i>), staat <b>MQTT</b> met de tekst <i>Mosquitto broker</i>. "
        "Klik op <b>Toevoegen</b> of <b>Configureren</b>.",
        "Bevestig met <b>Verzenden</b> (<i>Submit</i>) en klik daarna op <b>Voltooien</b> (<i>Finish</i>).",
    ])
    s += [P("Ziet u MQTT niet onder <i>Ontdekt</i>? Klik dan rechtsonder op <b>+ Integratie toevoegen</b>, zoek op "
            "<b>MQTT</b> en kies de optie voor de <b>Mosquitto broker</b>-add-on. Home Assistant vult de gegevens dan "
            "zelf in."),
          box("Goed om te weten:", "Home Assistant regelt de verbinding tussen de MQTT-integratie en de Mosquitto-add-on "
              "zelf, met een eigen interne gebruiker. U hoeft hier dus geen gebruikersnaam of wachtwoord in te vullen. "
              "Automatisch ontdekken van MQTT-apparaten (<i>discovery</i>) staat standaard aan; laat dat zo.", "info"),

          H2("11.7 Stap 5 \u2013 Het IP-adres van Home Assistant opzoeken"),
          P("De switch moet weten op welk adres de MQTT-server te vinden is. Omdat de server in Home Assistant draait, "
            "is dat het <b>IP-adres van Home Assistant</b>.")]
    s += steps([
        "Ga naar <b>Instellingen</b> \u2192 <b>Systeem</b> \u2192 <b>Netwerk</b> (<i>System \u2192 Network</i>).",
        f"Bij <b>Netwerkadapter</b> staat het <b>IPv4</b>-adres, bijvoorbeeld {C('192.168.1.20/24')}. Noteer alleen "
        f"het deel v\u00f3\u00f3r de schuine streep: {C('192.168.1.20')}.",
    ])
    s += [box("Tip:", "Geef Home Assistant in uw router een <b>vast IP-adres</b> (vaak \u2018DHCP-reservering\u2019 "
              "genoemd). Verandert het adres van Home Assistant later, dan kan de switch de MQTT-server niet meer "
              "vinden. Vul in de switch bij voorkeur het IP-adres in en niet <i>homeassistant.local</i>.", "tip"),

          H2("11.8 Stap 6 \u2013 De switch met de MQTT-server verbinden"),
          P("Nu vertelt u de switch waar de MQTT-server staat en met welke gebruiker hij moet inloggen.")]
    s += steps([
        f"Open de webinterface van de switch ({C('http://ventilatiebox.local')} of het IP-adres van de switch) en tik "
        "onderaan op <b>Instellingen</b>.",
        "Scrol naar het blok <b>MQTT</b> en vul het in zoals in de tabel hieronder.",
        "Tik op <b>MQTT Opslaan</b>. De switch slaat de gegevens op en herstart (dat duurt een paar seconden; de "
        "ventilatie blijft gewoon draaien).",
        "Open opnieuw de startpagina van de switch. Onderaan staat bij <b>MQTT Status</b> nu <b>Verbonden</b> "
        "(groen). Staat er <i>Niet verbonden</i>, kijk dan in 11.15.",
    ])
    s += [table([["Veld", "Wat vult u in?", "Voorbeeld"],
                 ["MQTT Actief", "Aanvinken", "\u2611"],
                 ["Server", "Het IP-adres van Home Assistant uit stap 5", C("192.168.1.20")],
                 ["Poort", "Laat staan op 1883", C("1883")],
                 ["User", "De gebruikersnaam uit stap 3", C("smartswitch")],
                 ["Pass", "Het wachtwoord uit stap 3", "\u2022\u2022\u2022\u2022\u2022\u2022\u2022\u2022"],
                 ["State Topic", "Laat staan (bij \u00e9\u00e9n switch)", C("ventilatie/state")],
                 ["Command Topic", "Laat staan (bij \u00e9\u00e9n switch)", C("ventilatie/command")],
                 ["Home Assistant discovery", "Aangevinkt laten", "\u2611"]], [24, 46, 30]),
          figs(("mqtt.png", 56, "Het MQTT-blok in de instellingen van de switch, ingevuld voor Home Assistant.")),
          box("Let op:", "Het wachtwoordveld blijft na het opslaan leeg; dat is normaal. Laat het leeg als u later iets "
              "anders wijzigt, dan blijft het opgeslagen wachtwoord bewaard.", "info"),

          H2("11.9 Stap 7 \u2013 De switch verschijnt in Home Assistant"),
          P("Binnen enkele seconden na het verbinden meldt de switch zich bij Home Assistant aan.")]
    s += steps([
        "Ga in Home Assistant naar <b>Instellingen</b> \u2192 <b>Apparaten &amp; diensten</b> en klik op de "
        "integratie <b>MQTT</b>.",
        "Klik op <b>1 apparaat</b> (of het aantal dat er staat). U ziet een apparaat met de hostname van de switch, "
        f"standaard <b>ventilatiebox</b>, fabrikant <i>MoreSense</i> en model <i>SmartSwitch</i>.",
        "Klik op het apparaat. U ziet nu de bediening, de sensoren en de diagnosegegevens.",
    ])
    s += [P("De switch maakt in Home Assistant deze entiteiten aan (de entiteit-ID's gelden voor de standaard "
            "hostname <i>ventilatiebox</i>):"),
          table([["Naam in Home Assistant", "Soort", "Wat doet het?"],
                 [E("ventilatiebox", "fan.ventilatiebox"), "Ventilator",
                  "Aan/uit en snelheid. De schuif heeft drie stappen: 33% = Laag, 66% = Midden, 100% = Hoog. "
                  "Aanzetten zonder snelheid kiest de laatst gebruikte stand."],
                 [E("Stand", "select.ventilatiebox_stand"), "Keuzelijst",
                  "Kies UIT, Laag, Midden of Hoog. Handig in automatiseringen."],
                 [E("Weekprogramma", "switch.ventilatiebox_weekprogramma"), "Schakelaar",
                  "Zet het weekprogramma van de switch aan of uit (zie 6.5)."],
                 [E("Override resterend", "sensor.ventilatiebox_override_resterend"), "Sensor",
                  "Hoe lang opdrachten van Home Assistant nog genegeerd worden na bediening met de muurschakelaar "
                  "of Remote (wordt elke minuut bijgewerkt)."],
                 [E("Noodvergrendeling", "binary_sensor.ventilatiebox_noodvergrendeling"), "Diagnose",
                  "Staat op <i>Probleem</i> als de kookgroep-beveiliging actief is (zie 9.1)."],
                 [E("Laatste wijziging", "sensor.ventilatiebox_laatste_wijziging"), "Diagnose",
                  "Datum en tijd van de laatste standwijziging."]], [42, 15, 43]),
          box("Goed om te weten:", "Is de switch uitgeschakeld of heeft hij geen WiFi, dan toont Home Assistant alle "
              "entiteiten als <i>Niet beschikbaar</i>. Zodra de switch weer verbonden is, verdwijnt die melding "
              "vanzelf.", "info"),

          H2("11.10 De ventilatie op uw dashboard zetten")]
    s += steps([
        "Open het apparaat (zie stap 7) en klik bij <b>Bediening</b> (<i>Controls</i>) op <b>Toevoegen aan "
        "dashboard</b> (<i>Add to dashboard</i>).",
        "Kies het dashboard en klik op <b>Toevoegen</b>. Home Assistant maakt zelf een kaart met de ventilator, de "
        "stand en het weekprogramma.",
    ])
    s += [P("Liever zelf een kaart maken? Bewerk het dashboard, kies <b>+ Kaart toevoegen</b> \u2192 <b>Tegel</b> "
            "(<i>Tile</i>) en selecteer de entiteit <b>ventilatiebox</b>. Voeg bij <i>Functies</i> "
            "(<i>Features</i>) <b>Ventilatorsnelheid</b> toe voor drie snelheidsknoppen direct op de tegel."),

          H2("11.11 Zo werkt de bediening vanuit Home Assistant")]
    s += bullets([
        "Een stand die u in Home Assistant kiest, geldt <b>tot het volgende schakelmoment</b> van het weekprogramma "
        "(als dat aan staat), net als bij de andere bedieningen (zie hoofdstuk 7).",
        "Heeft iemand net aan de <b>muurschakelaar</b> gedraaid of de <b>Remote</b> gebruikt, dan negeert de switch "
        "opdrachten van Home Assistant zolang de Manual Override loopt. De knop in Home Assistant springt dan terug "
        "naar de echte stand. Bij <i>Override resterend</i> ziet u hoe lang dat nog duurt.",
        "Wijzigt iemand de stand met de muurschakelaar, Remote, webinterface of het weekprogramma, dan ziet u dat "
        "direct in Home Assistant.",
        "Staat de muurschakelaar op 0, dan kunt u de box via Home Assistant wel helemaal uitzetten.",
    ])

    s += [H2("11.12 Voorbeelden van automatiseringen"),
          Paragraph("Voorbeeld 1: na het douchen hoog ventileren (met de muis)", h3),
          P("Heeft u een vochtigheidssensor in de badkamer? Dan kan de ventilatie automatisch hoog gaan als het daar "
            "vochtig wordt.")]
    s += steps([
        "Ga naar <b>Instellingen</b> \u2192 <b>Automatiseringen &amp; sc\u00e8nes</b> en klik op <b>+ Automatisering "
        "maken</b> \u2192 <b>Nieuwe automatisering maken</b>.",
        "Bij <b>Wanneer</b> (<i>When</i>): <b>+ Trigger toevoegen</b> \u2192 <b>Entiteit</b> \u2192 <b>Numerieke "
        "status</b>. Kies uw vochtigheidssensor en vul bij <b>Boven</b> bijvoorbeeld <b>70</b> in.",
        "Bij <b>Dan doen</b> (<i>Then do</i>): <b>+ Actie toevoegen</b>, zoek op <b>Optie selecteren</b> "
        "(<i>Select: Select option</i>), kies de entiteit <b>Stand</b> van de ventilatiebox en kies de optie "
        "<b>Hoog</b>.",
        "Klik op <b>Opslaan</b> en geef de automatisering een naam, bijv. <i>Badkamer vochtig \u2013 ventilatie "
        "hoog</i>.",
    ])
    s += [P("Maak op dezelfde manier een tweede automatisering die de stand weer op <b>Laag</b> zet als de "
            "vochtigheid <b>onder</b> bijvoorbeeld 60% komt."),
          Paragraph("Voorbeeld 2: hetzelfde in YAML (voor gevorderden)", h3),
          P("In de automatisering-editor kunt u via \u22ee \u2192 <b>Bewerken in YAML</b> ook tekst plakken. Pas de "
            "entiteit-ID's aan uw eigen installatie aan."),
          codeblock("""alias: Badkamer droog - ventilatie terug naar laag
triggers:
  - trigger: numeric_state
    entity_id: sensor.badkamer_luchtvochtigheid
    below: 60
    for:
      minutes: 10
actions:
  - action: select.select_option
    target:
      entity_id: select.ventilatiebox_stand
    data:
      option: Laag"""),
          P(f"Andere handige acties: {C('fan.set_percentage')} (33, 66 of 100), {C('fan.turn_off')} en "
            f"{C('switch.turn_off')} op {C('switch.ventilatiebox_weekprogramma')} om het weekprogramma bijvoorbeeld "
            "uit te zetten als u op vakantie gaat."),

          H2("11.13 Meeluisteren: zien wat er over MQTT gaat"),
          P("Wilt u controleren of de switch berichten verstuurt? Home Assistant kan meeluisteren.")]
    s += steps([
        "Ga naar <b>Instellingen</b> \u2192 <b>Apparaten &amp; diensten</b> \u2192 <b>MQTT</b> en klik op "
        "<b>Configureren</b> (of via \u22ee \u2192 <b>MQTT-instellingen</b>).",
        f"Vul onder <b>Luisteren naar een topic</b> het state-topic in: {C('ventilatie/state')}, en klik op "
        "<b>Start luisteren</b>.",
        "U ziet direct het laatste bericht van de switch, en elke minuut of bij elke standwijziging een nieuw.",
    ])
    s += [P(f"Onder <b>Een pakket publiceren</b> kunt u de switch ook zelf een opdracht sturen: topic "
            f"{C('ventilatie/command')}, payload {C('{&quot;speed&quot;: 2}')} en klik op <b>Publiceren</b>. De "
            "ventilatie gaat dan naar Midden."),

          H2("11.14 Bijzondere situaties"),
          Paragraph("Meerdere switches", h3),
          P(f"Geef elke switch een <b>eigen hostname</b> (zie 8.2), bijv. {C('ventilatie-boven')} en "
            f"{C('ventilatie-beneden')}, \u00e9n <b>eigen topics</b>, bijv. {C('ventilatie-boven/state')} en "
            f"{C('ventilatie-boven/command')}. Gebruiken twee switches dezelfde topics, dan sturen ze elkaars "
            "opdrachten uit. Voor de gebruiker in Home Assistant mag u voor alle switches dezelfde gebruiker "
            "gebruiken."),
          Paragraph("Home Assistant zonder add-ons (Container of Core)", h3),
          P("Bij deze installaties bestaat de add-on-winkel niet. Installeer dan zelf een MQTT-server, bijvoorbeeld "
            "<b>Eclipse Mosquitto</b> in Docker of op een NAS, met een gebruikersnaam en wachtwoord. Voeg in Home "
            "Assistant de integratie <b>MQTT</b> toe en vul daar het adres, de poort (1883) en de inloggegevens van "
            "die server in. Vul in de switch dezelfde server in (stap 6). De rest van dit hoofdstuk geldt "
            "ongewijzigd. Een alternatief zonder MQTT-server is de REST-koppeling uit hoofdstuk 12."),
          Paragraph("Een andere MQTT-server dan Mosquitto", h3),
          P("Dat kan ook, zolang de server MQTT 3.1.1 zonder versleuteling (TLS) op een gewone poort aanbiedt. De "
            "switch ondersteunt geen versleutelde verbinding (poort 8883); gebruik de MQTT-server daarom alleen "
            "binnen uw eigen netwerk."),

          H2("11.15 Problemen bij de koppeling"),
          table([["Wat ziet u?", "Wat kunt u doen?"],
                 ["MQTT Status op de switch blijft <i>Niet verbonden</i>.",
                  "Controleer het IP-adres van Home Assistant (stap 5) en de poort (1883). Controleer gebruikersnaam en "
                  "wachtwoord (stap 3); typ het wachtwoord in de switch opnieuw in en sla op. Kijk of de "
                  "Mosquitto-add-on draait (stap 2). In het logboek van de add-on ziet u ook geweigerde inlogpogingen. "
                  "De switch probeert het elke 15 seconden opnieuw."],
                 ["Verbonden, maar het apparaat verschijnt niet in Home Assistant.",
                  "Controleer of <b>Home Assistant discovery</b> in de switch is aangevinkt. Controleer of de "
                  "MQTT-integratie is toegevoegd (stap 4). Herstart de switch via Instellingen \u2192 Herstarten: hij "
                  "meldt zich dan opnieuw aan."],
                 ["Alle entiteiten staan op <i>Niet beschikbaar</i>.",
                  "De switch is niet met de MQTT-server verbonden (geen stroom, geen WiFi of de server is herstart). "
                  "Kijk op de startpagina van de switch bij MQTT Status."],
                 ["De stand verandert niet als ik in Home Assistant iets kies.",
                  "Er loopt waarschijnlijk een Manual Override (zie <i>Override resterend</i>) of de "
                  "kookgroep-beveiliging is actief. Wacht tot de override voorbij is of verkort de override-tijd "
                  "(zie 8.6)."],
                 ["Twee switches be\u00efnvloeden elkaar.", "Geef elke switch eigen topics (zie 11.14)."],
                 ["Na een nieuw IP-adres van Home Assistant werkt niets meer.",
                  "Vul het nieuwe IP-adres in de switch in (stap 6) en geef Home Assistant een vast IP-adres in uw "
                  "router."]], [33, 67]),

          H2("11.16 De koppeling weer verwijderen"),
          P("Vink in de switch <b>Home Assistant discovery</b> uit en tik op <b>MQTT Opslaan</b>. Na de herstart "
            "verwijdert de switch zijn entiteiten zelf weer uit Home Assistant. Wilt u MQTT helemaal niet meer "
            "gebruiken, vink dan daarna ook <b>MQTT Actief</b> uit. U kunt het apparaat ook in Home Assistant "
            "verwijderen via het apparaat \u2192 \u22ee \u2192 <b>Verwijderen</b>; laat dan wel eerst discovery "
            "uitzetten, anders meldt de switch zich bij de volgende verbinding opnieuw aan.")]
    return s


def listing(text):
    """Lange codelijst die over pagina's mag doorlopen (\u00e9\u00e9n tabelrij per regel)."""
    rows = [[Preformatted(line if line else " ", code)] for line in text.rstrip("\n").split("\n")]
    t = Table(rows, colWidths=[CONTENT_W])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), CODE_BG),
        ("LEFTPADDING", (0, 0), (-1, -1), 9), ("RIGHTPADDING", (0, 0), (-1, -1), 9),
        ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, 0), 6), ("BOTTOMPADDING", (0, -1), (-1, -1), 6),
    ]))
    return [t, Spacer(1, 8)]


def home_assistant_rest():
    yaml_text = open(HA_YAML, encoding="utf-8").read()
    s = [PageBreak(), H1("12. Home Assistant koppelen via de HTTP-API (REST)"),
         P("Bij deze manier vraagt Home Assistant de switch zelf regelmatig (standaard elke 10 seconden) naar zijn "
           "status via het adres " + C("/status_api") + ". Wilt u een andere stand, dan roept Home Assistant het "
           "adres " + C("/set?speed=X") + " van de switch aan, precies zoals uw browser een webpagina opent. Er is "
           "dus geen MQTT-server nodig."),
         P("Het nadeel is dat Home Assistant deze koppeling niet vanzelf herkent: u plakt \u00e9\u00e9n keer een stuk "
           "<b>YAML</b> (de tekstopmaak waarin Home Assistant zijn instellingen bewaart) in de configuratie. Dit "
           "hoofdstuk legt precies uit hoe. Het complete YAML-bestand staat in 12.9 en zit ook als bijlage in deze "
           "PDF, zodat u het niet hoeft over te typen."),
         box("Goed om te weten:", "Gebruik deze koppeling niet tegelijk met de MQTT-koppeling uit hoofdstuk 11. Heeft "
             "u MQTT al ingesteld, vink dan in de switch <b>Home Assistant discovery</b> uit (zie 11.16).", "info"),

         H2("12.1 Wat heeft u nodig?")]
    s += bullets([
        "Een werkende <b>Home Assistant</b>. Elke installatievorm werkt (OS, Container, Core, Supervised).",
        "Een account in Home Assistant met <b>beheerdersrechten</b>.",
        "De SmartSwitch is met uw WiFi verbonden en u kunt de webinterface openen (zie hoofdstuk 4).",
        "Een <b>vast IP-adres</b> voor de switch (stap 1). Home Assistant zoekt de switch op dit adres; verandert "
        "het, dan werkt de koppeling niet meer.",
        "Een manier om bestanden van Home Assistant te bewerken, bijvoorbeeld de add-on <b>File editor</b> (stap 2).",
    ])

    s += [H2("12.2 Stap 1 \u2013 Het IP-adres van de switch vastleggen")]
    s += steps([
        "Open de startpagina van de switch. Onderaan staat het IP-adres, bijvoorbeeld <b>IP: 192.168.1.50</b>. "
        "Noteer dit adres.",
        "Open de app of webpagina van uw router en zoek de lijst met verbonden apparaten. De switch heet daar "
        "<b>ventilatiebox</b> (of de hostname die u heeft gekozen).",
        "Kies bij de switch voor <b>vast IP-adres</b>, <b>IP-adres reserveren</b> of <b>DHCP-reservering</b> (de "
        "naam verschilt per router) en sla op.",
    ])
    s += [box("Controleren:", f"Typ in de browser van uw computer {C('http://192.168.1.50/status_api')} (met uw eigen "
              "IP-adres). U ziet dan een regel tekst die begint met <i>{{\"speed\":</i>. Dat is precies wat Home "
              "Assistant straks elke 10 seconden opvraagt.", "tip"),

          H2("12.3 Stap 2 \u2013 Een bestandseditor installeren"),
          P("Om de configuratie van Home Assistant aan te passen heeft u een editor nodig. De eenvoudigste is de "
            "add-on <b>File editor</b>.")]
    s += steps([
        "Ga naar <b>Instellingen</b> \u2192 <b>Add-ons</b> \u2192 <b>Add-on winkel</b> (<i>Add-on store</i>).",
        "Zoek <b>File editor</b> en klik op <b>Installeren</b>.",
        "Zet <b>Weergeven in zijbalk</b> (<i>Show in sidebar</i>) aan en klik op <b>Starten</b>.",
        "In de zijbalk links staat nu <b>File editor</b>. Klik erop.",
    ])
    s += [P("Gebruikt u Home Assistant Container of Core (zonder add-ons)? Bewerk de bestanden dan rechtstreeks in de "
            "configuratiemap van Home Assistant (de map waarin " + C("configuration.yaml") + " staat), bijvoorbeeld "
            "met Kladblok of Visual Studio Code."),
          box("YAML in het kort:", "Inspringen gebeurt met <b>spaties</b>, nooit met tabs, en de inspringing moet "
              "precies kloppen: twee spaties per niveau. Elke hoofdsleutel (een woord helemaal links, gevolgd door "
              "een dubbele punt, zoals <i>rest:</i>) mag maar \u00e9\u00e9n keer in een bestand voorkomen. Een "
              "regel die begint met # is uitleg en doet niets.", "info"),

          H2("12.4 Stap 3 \u2013 configuration.yaml aanpassen"),
          P("U zet de koppeling in een apart bestand, een zogeheten <b>package</b>. Dat is overzichtelijk en voorkomt "
            "dat u per ongeluk iets in uw bestaande configuratie beschadigt. In " + C("configuration.yaml") + " hoeft "
            "u dan maar twee regels toe te voegen.")]
    s += steps([
        "Klik in File editor linksboven op het <b>mapje</b> en kies <b>configuration.yaml</b>.",
        "Kijk of er al een regel <b>homeassistant:</b> helemaal links in het bestand staat.",
        "<b>Staat die er niet</b>: ga naar het einde van het bestand, maak een lege regel en plak deze twee regels "
        "(zie hieronder).",
        "<b>Staat die er wel</b>: zet alleen de tweede regel (" + C("packages: ...") + ") direct onder "
        "<b>homeassistant:</b>, met twee spaties ervoor, net als de andere regels die daar al staan.",
        "Klik rechtsboven op het rode <b>opslaan</b>-icoon (diskette).",
    ])
    s += [codeblock("homeassistant:\n  packages: !include_dir_named packages"),
          P("Na de aanpassing ziet een standaard " + C("configuration.yaml") + " er bijvoorbeeld zo uit:"),
          codeblock("# Loads default set of integrations. Do not remove.\ndefault_config:\n\n"
                    "# Load frontend themes from the themes folder\nfrontend:\n  themes: !include_dir_merge_named themes\n\n"
                    "automation: !include automations.yaml\nscript: !include scripts.yaml\nscene: !include scenes.yaml\n\n"
                    "homeassistant:\n  packages: !include_dir_named packages"),
          box("Goed om te weten:", "De regel " + C("packages: !include_dir_named packages") + " betekent: \u2018lees "
              "alle YAML-bestanden in de map <i>packages</i> en voeg ze toe aan de configuratie\u2019. Later kunt u "
              "daar ook andere packages in zetten.", "info"),

          H2("12.5 Stap 4 \u2013 Het bestand smartswitch.yaml maken")]
    s += steps([
        "Klik in File editor op het <b>mapje</b>. U ziet de inhoud van de map <i>/config</i> (dezelfde map waarin "
        "configuration.yaml staat).",
        "Klik op het icoon <b>Nieuwe map</b> (<i>New folder</i>) en noem de map " + C("packages") + ".",
        "Open de map <i>packages</i> en klik op het icoon <b>Nieuw bestand</b> (<i>New file</i>). Noem het bestand "
        + C("smartswitch.yaml") + ".",
        "Kopieer het volledige YAML-bestand uit 12.9 (of uit de bijlage van deze PDF) en plak het in het lege "
        "bestand.",
        "Vervang <b>192.168.1.50</b> overal door het IP-adres van uw switch uit stap 1. Het komt <b>drie keer</b> "
        "voor. Tip: met Ctrl+F (zoeken) vindt u ze snel.",
        "Klik op het rode <b>opslaan</b>-icoon.",
    ])
    s += [box("Bijlage gebruiken:", "Dit PDF-bestand bevat het YAML-bestand ook als bijlage "
              "(<i>smartswitch_rest.yaml</i>). In Adobe Acrobat Reader vindt u het via het paperclip-icoon in de "
              "linkerbalk; in andere PDF-lezers heet dat vaak \u2018Bijlagen\u2019 (<i>Attachments</i>). Bij kopi\u00ebren "
              "uit de tekst van de PDF blijft de inspringing in de meeste PDF-lezers goed; controleer dit wel even.",
              "tip"),
          P("<b>Zonder packages</b> kan ook: plak de inhoud dan onderaan in " + C("configuration.yaml") + " zelf. Dat "
            "gaat alleen goed als daar nog <b>geen</b> regels " + C("rest:") + ", " + C("rest_command:") + " of "
            + C("template:") + " staan. Staan ze er wel, dan moet u de onderdelen samenvoegen onder de bestaande "
            "sleutel. Gebruik in dat geval liever de package-methode."),

          H2("12.6 Stap 5 \u2013 Controleren en Home Assistant herstarten")]
    s += steps([
        "Ga naar <b>Ontwikkelhulpmiddelen</b> (<i>Developer tools</i>) \u2192 tabblad <b>YAML</b>.",
        "Klik op <b>Configuratie controleren</b> (<i>Check configuration</i>). Na een paar seconden verschijnt "
        "<b>Configuratie is geldig!</b> in het groen. Krijgt u een rode melding, kijk dan in 12.12.",
        "Klik op <b>Herstarten</b> (<i>Restart</i>) en kies <b>Home Assistant herstarten</b>. De switch wordt "
        "nieuw toegevoegd, daarom is \u2018Snel herladen\u2019 hier niet genoeg.",
        "Wacht tot Home Assistant weer bereikbaar is (meestal minder dan een minuut).",
    ])

    s += [H2("12.7 Stap 6 \u2013 De entiteiten bekijken"),
          P("Ga naar <b>Ontwikkelhulpmiddelen</b> \u2192 <b>Statussen</b> (<i>States</i>) en typ <b>ventilatie</b> in "
            "het filterveld. U ziet nu deze entiteiten:"),
          table([["Entiteit", "Soort", "Wat doet het?"],
                 [E("Ventilatie", "fan.ventilatie"), "Ventilator", "Aan/uit en snelheid: 33% = Laag, 67% = Midden, "
                  "100% = Hoog. Aanzetten zonder snelheid kiest Laag."],
                 [E("Ventilatie stand", "select.ventilatie_stand"), "Keuzelijst", "Kies UIT, Laag, Midden of Hoog."],
                 [E("Ventilatie weekprogramma", "switch.ventilatie_weekprogramma"), "Schakelaar",
                  "Zet het weekprogramma van de switch aan of uit."],
                 [E("Ventilatie override resterend", "sensor.ventilatie_override_resterend"), "Sensor",
                  "Hoe lang opdrachten van Home Assistant nog genegeerd worden."],
                 [E("Ventilatie volgende schakelmoment", "sensor.ventilatie_volgende_schakelmoment"), "Sensor",
                  "Bijv. <i>vandaag 17:30 Hoog</i>, of <i>geen</i>."],
                 [E("Ventilatie laatste remote", "sensor.ventilatie_laatste_remote"), "Sensor",
                  "Laatste actie van een Remote, bijv. <i>Badkamer (HOOG)</i>."],
                 [E("Ventilatie wifi-signaal", "sensor.ventilatie_wifi_signaal"), "Sensor",
                  "Signaalsterkte van de switch."],
                 [E("Ventilatie noodvergrendeling", "binary_sensor.ventilatie_noodvergrendeling"), "Probleem",
                  "Aan als de kookgroep-beveiliging actief is (zie 9.1)."],
                 [E("Ventilatie stand nummer", "sensor.ventilatie_stand_nummer"), "Hulpsensor",
                  "De stand als getal (0\u20133). Wordt door de andere entiteiten gebruikt; hoeft niet op het "
                  "dashboard."],
                 [E("Ventilatie weekprogramma actief", "binary_sensor.ventilatie_weekprogramma_actief"),
                  "Hulpsensor", "Of het weekprogramma aan staat. Wordt door de schakelaar gebruikt."]], [42, 15, 43]),
          P("Om ze op uw dashboard te zetten: open het dashboard, klik rechtsboven op het potlood (<b>Bewerken</b>), "
            "dan <b>+ Kaart toevoegen</b> \u2192 <b>Entiteiten</b>, en kies <b>Ventilatie</b>, <b>Ventilatie "
            "stand</b> en <b>Ventilatie weekprogramma</b>. Klik op <b>Opslaan</b>."),
          box("Testen:", "Kies op het dashboard een andere stand. De ventilatie schakelt direct en Home Assistant "
              "toont de nieuwe stand binnen een seconde. Draai daarna aan de muurschakelaar: binnen 10 seconden "
              "ziet u die stand ook in Home Assistant.", "tip"),

          H2("12.8 Zo werkt de bediening via REST")]
    s += bullets([
        "Opdrachten via REST tellen als <b>HTTP-opdracht</b> (zie hoofdstuk 7): ze gelden tot het volgende "
        "schakelmoment en worden genegeerd zolang de Manual Override loopt. Home Assistant ververst daarna de stand, "
        "zodat de knop vanzelf terugspringt naar de echte stand.",
        "Wijzigingen buiten Home Assistant (muurschakelaar, Remote, weekprogramma) ziet Home Assistant bij de "
        "volgende keer opvragen, dus binnen 10 seconden.",
        f"Sneller of minder vaak opvragen? Pas {C('scan_interval: 10')} in het bestand aan (in seconden) en herstart "
        "Home Assistant. Kleiner dan 5 seconden heeft weinig zin.",
        "Is de switch onbereikbaar, dan staan de entiteiten op <i>Niet beschikbaar</i>.",
        "Automatiseringen maakt u net zoals in 11.12. Gebruik dan de entiteiten uit de tabel hierboven, "
        "bijvoorbeeld " + C("select.ventilatie_stand") + " met de actie <b>Optie selecteren</b>.",
    ])

    s += [H2("12.9 Het complete YAML-bestand"),
          P("Dit bestand bestaat uit drie delen: <b>1.</b> " + C("rest:") + " haalt elke 10 seconden de status op en "
            "maakt daar sensoren van; <b>2.</b> " + C("rest_command:") + " zijn de opdrachten die Home Assistant naar "
            "de switch kan sturen; <b>3.</b> " + C("template:") + " maakt daar een ventilator, een keuzelijst en een "
            "schakelaar van die u kunt bedienen. Het bestand gebruikt de huidige schrijfwijze van Home Assistant "
            "(template-entiteiten onder <i>template:</i>); de oude schrijfwijze met <i>platform: template</i> werkt "
            "sinds Home Assistant 2026.6 niet meer."),
          ]
    s += listing(yaml_text)
    s += [P("<i>Dit bestand staat ook in de projectmap als docs/homeassistant/smartswitch_rest.yaml en is als bijlage "
            "aan deze PDF toegevoegd.</i>", small),

          H2("12.10 Meerdere switches"),
          P("Heeft u meer dan \u00e9\u00e9n switch, maak dan per switch een eigen bestand in de map <i>packages</i>, "
            "bijvoorbeeld " + C("smartswitch_boven.yaml") + ". Pas in dat bestand aan:")]
    s += bullets([
        "het <b>IP-adres</b> (drie keer);",
        f"het woord {C('ventilatie')} in alle <b>namen</b>, <b>unique_id</b>'s, entiteit-ID's en de twee "
        f"<b>rest_command</b>-namen, bijvoorbeeld in {C('ventilatie_boven')}. Gebruik zoeken en vervangen "
        f"(Ctrl+H in Visual Studio Code; in File editor per stuk): vervang {C('ventilatie')} door "
        f"{C('ventilatie_boven')} en {C('Ventilatie')} door {C('Ventilatie boven')}.",
    ])
    s += [box("Let op:", "Elke " + C("unique_id") + " en elke " + C("rest_command") + "-naam moet in heel Home "
              "Assistant uniek zijn. Twee bestanden met dezelfde namen geven een foutmelding bij het controleren.",
              "warn"),

          H2("12.11 Een andere opvraagtijd of minder entiteiten"),
          P("U mag alle sensoren die u niet nodig heeft (bijvoorbeeld het wifi-signaal) uit het bestand verwijderen: "
            "verwijder dan het hele blokje vanaf " + C("- name:") + " tot het volgende " + C("- name:") + ". Verwijder "
            "niet <i>Ventilatie stand nummer</i> en <i>Ventilatie weekprogramma actief</i>: die zijn nodig voor de "
            "bediening. Controleer na elke wijziging de configuratie en herstart (stap 5)."),

          H2("12.12 Problemen bij de REST-koppeling"),
          table([["Wat ziet u?", "Wat kunt u doen?"],
                 ["Bij <i>Configuratie controleren</i>: <i>mapping values are not allowed</i>, <i>bad indentation</i> "
                  "of <i>found character '\\t'</i>.",
                  "De inspringing klopt niet of er staat een tab. Plak het bestand opnieuw, het liefst uit de bijlage, "
                  "en gebruik alleen spaties."],
                 ["Melding over een dubbele sleutel, of <i>Integration 'template' ... already defined</i>.",
                  "U heeft de YAML direct in configuration.yaml geplakt terwijl " + C("rest:") + ", "
                  + C("rest_command:") + " of " + C("template:") + " daar al stond. Gebruik de package-methode "
                  "(stap 3 en 4)."],
                 ["Melding <i>Setup of package 'smartswitch' failed</i>.",
                  "Controleer of de regel " + C("packages: !include_dir_named packages") + " goed onder "
                  "<i>homeassistant:</i> staat (twee spaties ervoor) en of de map precies <i>packages</i> heet."],
                 ["Alle entiteiten staan op <i>Niet beschikbaar</i>.",
                  "Home Assistant kan de switch niet bereiken. Controleer het IP-adres in het bestand en open "
                  + C("http://IP-ADRES/status_api") + " in uw browser (zie stap 1)."],
                 ["De entiteiten bestaan niet.", "Home Assistant is niet (volledig) herstart, of het bestand staat niet "
                  "in de map <i>packages</i>. Kijk ook bij <b>Instellingen</b> \u2192 <b>Systeem</b> \u2192 "
                  "<b>Logboeken</b> naar meldingen over <i>rest</i> of <i>template</i>."],
                 ["Een stand kiezen doet niets en de knop springt terug.",
                  "Er loopt een Manual Override (zie <i>Ventilatie override resterend</i>) of de noodvergrendeling "
                  "is actief. Test de opdracht ook in uw browser: " + C("http://IP-ADRES/set?speed=2") + ". Het "
                  "antwoord <i>Override active</i> bevestigt de override."],
                 ["Melding over een onbekende optie bij <i>template: fan</i>.",
                  "Uw Home Assistant is te oud voor deze schrijfwijze. Werk Home Assistant bij naar de nieuwste "
                  "versie."]], [38, 62]),

          H2("12.13 De REST-koppeling weer verwijderen"),
          P("Verwijder het bestand " + C("packages/smartswitch.yaml") + " (in File editor: open het bestand en kies "
            "het prullenbak-icoon), controleer de configuratie en herstart Home Assistant. De regel met "
            + C("packages:") + " in configuration.yaml mag blijven staan. Eventueel overgebleven entiteiten verwijdert "
            "u via <b>Instellingen</b> \u2192 <b>Apparaten &amp; diensten</b> \u2192 <b>Entiteiten</b>.")]
    return s


def main():
    doc = Doc(OUT)
    doc.multiBuild(content())
    attach_yaml(OUT)
    print("Geschreven:", os.path.abspath(OUT))


def attach_yaml(pdf_path):
    """Voegt het YAML-bestand als bijlage aan de PDF toe (pip install pymupdf). Ontbreekt pymupdf: overslaan."""
    try:
        import pymupdf
    except ImportError:
        print("Let op: pymupdf niet ge\u00efnstalleerd, YAML niet als bijlage toegevoegd.")
        return
    doc = pymupdf.open(pdf_path)
    with open(HA_YAML, "rb") as f:
        doc.embfile_add("smartswitch_rest.yaml", f.read(), filename="smartswitch_rest.yaml",
                        desc="Home Assistant REST-koppeling voor de MoreSense SmartSwitch (hoofdstuk 12)")
    tmp = pdf_path + ".tmp"
    doc.save(tmp, garbage=3, deflate=True)
    doc.close()
    os.replace(tmp, pdf_path)


if __name__ == "__main__":
    main()
