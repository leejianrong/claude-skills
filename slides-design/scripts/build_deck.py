#!/usr/bin/env python3
"""Build a plain, editable Impress deck from a JSON spec.

    python3 build_deck.py spec.json out.odp [--preview DIR] [--force]

Spec: {"keep_clear": [w, h] (optional, empty bottom-right area in px),
       "slides": [ {...}, ... ]}
Coordinates are on a 1920x1080 canvas. Every slide takes "title" and optional "notes".
  {"type": "title",   "subtitle": "..."}
  {"type": "visual",  "placeholders": ["SCREENSHOT: ..."], "caption": "..."}   1 to 3 boxes
  {"type": "split",   "bullets": ["..."], "placeholder": "IMAGE: ..."}
  {"type": "diagram", "nodes": ["A", "B"], "highlight": 1, "loop": false, "caption": "..."}
  {"type": "code",    "code": "line\\nline", "caption": "..."}
  {"type": "bullets", "bullets": ["..."]}
"""
import argparse, json, pathlib, shutil, subprocess, sys, tempfile, time

import uno
from com.sun.star.awt import Point, Size
from com.sun.star.beans import PropertyValue

WHITE, INK, GREY, PALE = 0xFFFFFF, 0x111111, 0x8A8A8A, 0xF0F0F0
SANS, MONO = "Arial", "Courier New"  # present on Windows; metric twins exist on Linux
KEYS = {"title": {"subtitle"}, "visual": {"placeholders", "caption"}, "split": {"bullets", "placeholder"},
        "diagram": {"nodes", "highlight", "loop", "caption"}, "code": {"code", "caption"}, "bullets": {"bullets"}}
VISUAL = {"visual", "split", "diagram"}


def prop(name, value):
    p = PropertyValue()
    p.Name, p.Value = name, value
    return p


def units(px):  # 1920 px = 28000 hundredths of a millimetre (a 16:9 Impress page)
    return int(px * 28000 / 1920)


def enum(name, value):
    return uno.Enum("com.sun.star.drawing." + name, value)


class Slide:
    def __init__(self, doc, page):
        self.doc, self.page = doc, page

    def shape(self, kind, x, y, w, h, text="", size=44, font=SANS, color=INK, fill=None,
              line=None, dashed=False, align=3, middle=True, bold=False):
        s = self.doc.createInstance("com.sun.star.drawing." + kind)
        self.page.add(s)
        s.setPosition(Point(units(x), units(y)))
        s.setSize(Size(units(w), units(h)))
        s.FillStyle = enum("FillStyle", "NONE" if fill is None else "SOLID")
        if fill is not None:
            s.FillColor = fill
        s.LineStyle = enum("LineStyle", "NONE" if line is None else ("DASH" if dashed else "SOLID"))
        if line is not None:
            s.LineColor, s.LineWidth = line, units(3)
        s.TextAutoGrowWidth = s.TextAutoGrowHeight = False
        s.TextWordWrap = True
        s.TextHorizontalAdjust = enum("TextHorizontalAdjust", "BLOCK")
        s.TextVerticalAdjust = enum("TextVerticalAdjust", "CENTER" if middle else "TOP")
        s.TextLeftDistance = s.TextRightDistance = units(20)
        if text:
            s.setString(text)
            self.style(s, size, font, color, align, bold)
        return s

    def style(self, s, size, font, color, align, bold):
        c = s.createTextCursor()
        c.gotoStart(False)
        c.gotoEnd(True)
        c.CharHeight = size * 0.4134  # px to points on this page size
        c.CharFontName, c.CharColor, c.ParaAdjust = font, color, align
        c.CharWeight = 150.0 if bold else 100.0

    def placeholder(self, x, y, w, h, label):
        self.shape("TextShape", x, y, w, h, label, 42, color=0x555555, fill=PALE, line=GREY, dashed=True)

    def find(self, suffix):
        for i in range(self.page.getCount()):
            if self.page.getByIndex(i).getShapeType().endswith(suffix):
                return self.page.getByIndex(i)


def draw(slide, spec, clear):
    kind = spec["type"]
    wide = 1728
    bottom = 1080 - clear[1] - 24 if clear else 1000  # lowest y for full-width content
    if kind == "title":
        page_title(slide, spec["title"], 300, 240, 104)
        if spec.get("subtitle"):
            slide.shape("TextShape", 96, 570, wide, 120, spec["subtitle"], 52, align=0)
        return
    page_title(slide, spec["title"], 60, 150, 72)
    caption = spec.get("caption")
    end = bottom - (110 if caption else 0)
    if kind == "visual":
        labels = spec["placeholders"]
        if not 1 <= len(labels) <= 3:
            sys.exit(f"'{spec['title']}': 1 to 3 placeholders per slide")
        if len(labels) == 1:  # one picture can be tall if it stops short of the clear corner
            w = 1920 - clear[0] - 120 if clear else wide
            end = 1000 - (110 if caption else 0)
            slide.placeholder(96 if clear else (1920 - w) // 2, 250, w, end - 250, labels[0])
        else:
            w = (wide - 40 * (len(labels) - 1)) // len(labels)
            for i, label in enumerate(labels):
                slide.placeholder(96 + i * (w + 40), 250, w, end - 250, label)
    elif kind == "split":
        slide.shape("TextShape", 96, 250, 680, end - 250, "\n\n".join(spec["bullets"]), 44, align=0, middle=False)
        slide.placeholder(816, 250, 1008, end - 250, spec["placeholder"])
    elif kind == "diagram":
        diagram(slide, spec, end)
    elif kind == "code":
        size = 44 if len(spec["code"]) > 150 else 52
        slide.shape("TextShape", 96, 260, wide, end - 260, spec["code"], size, MONO, fill=PALE, align=0)
    elif kind == "bullets":
        slide.shape("TextShape", 96, 270, wide, end - 270, "\n\n".join(spec["bullets"]), 48, align=0, middle=False)
    if caption:
        width = 1920 - clear[0] - 120 if clear else wide
        y = 890 if kind in ("visual",) and len(spec["placeholders"]) == 1 else end + 20
        slide.shape("TextShape", 96, y, width, 100, caption, 46, align=0)


def page_title(slide, text, y, h, size):
    t = slide.find("TitleTextShape")  # the real title placeholder, so outline view works
    t.setPosition(Point(units(96), units(y)))
    t.setSize(Size(units(1728), units(h)))
    t.TextVerticalAdjust = enum("TextVerticalAdjust", "CENTER")
    t.TextAutoGrowHeight = False
    t.setString(text)
    slide.style(t, size, SANS, INK, 0, True)


def diagram(slide, spec, end):
    nodes = spec["nodes"]
    if not 2 <= len(nodes) <= 5:
        sys.exit(f"'{spec['title']}': 2 to 5 diagram nodes")
    gap = 80
    w, h = (1728 - gap * (len(nodes) - 1)) // len(nodes), 280
    y = 250 + (end - 250 - h) // 2 - (40 if spec.get("loop") else 0)
    boxes = [slide.shape("TextShape", 96 + i * (w + gap), y, w, h, label, 52 if len(nodes) < 4 else 42,
                         fill=PALE if i == spec.get("highlight") else WHITE, line=INK)
             for i, label in enumerate(nodes)]
    # Real connectors stay attached when boxes are moved. Glue points: 1 right, 2 bottom, 3 left.
    links = [(boxes[i], boxes[i + 1], 1, 3) for i in range(len(boxes) - 1)]
    if spec.get("loop"):
        links.append((boxes[-1], boxes[0], 2, 2))
    for start, stop, out, into in links:
        c = slide.doc.createInstance("com.sun.star.drawing.ConnectorShape")
        slide.page.add(c)
        c.StartShape, c.StartGluePointIndex = start, out
        c.EndShape, c.EndGluePointIndex = stop, into
        c.LineColor, c.LineWidth, c.LineEndName = INK, units(4), "Arrow"
        c.LineEndWidth = units(22)


def check(spec):
    for s in spec["slides"]:
        extra = set(s) - KEYS.get(s.get("type"), set()) - {"type", "title", "notes"}
        if s.get("type") not in KEYS or extra:
            sys.exit(f"bad slide '{s.get('title')}': unknown type or keys {sorted(extra)}")
    content = [s for s in spec["slides"] if s["type"] != "title"]
    shown = sum(s["type"] in VISUAL for s in content)
    if content and shown * 3 < len(content) * 2:
        print(f"WARNING: only {shown} of {len(content)} content slides have a visual (want 2 in 3)")


def build(desktop, spec, out, pdf):
    doc = desktop.loadComponentFromURL("private:factory/simpress", "_blank", 0, (prop("Hidden", True),))
    pages = doc.getDrawPages()
    for i, s in enumerate(spec["slides"]):
        page = pages.getByIndex(0) if i == 0 else pages.insertNewByIndex(i - 1)
        page.Width, page.Height = units(1920), units(1080)
        page.BorderLeft = page.BorderRight = page.BorderTop = page.BorderBottom = 0
        page.Layout = 19  # title only
        bg = doc.createInstance("com.sun.star.drawing.Background")
        bg.FillStyle, bg.FillColor = enum("FillStyle", "SOLID"), WHITE
        page.Background = bg
        draw(Slide(doc, page), s, spec.get("keep_clear"))
        notes = Slide(doc, page.getNotesPage()).find("NotesShape")
        if notes and s.get("notes"):
            notes.setString(s["notes"])
    doc.storeAsURL(out.as_uri(), (prop("FilterName", "impress8"),))
    if pdf:
        doc.storeToURL(pdf.as_uri(), (prop("FilterName", "impress_pdf_Export"),))
    doc.close(True)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("spec")
    ap.add_argument("out")
    ap.add_argument("--preview", help="directory for one PNG per slide (needs pdftoppm)")
    ap.add_argument("--force", action="store_true", help="replace an existing deck")
    a = ap.parse_args()
    out = pathlib.Path(a.out).resolve()
    if (out.parent / f".~lock.{out.name}#").exists():
        sys.exit(f"{out.name} is open in LibreOffice; close it or choose another name")
    if out.exists() and not a.force:
        sys.exit(f"{out} exists; pass --force only if nobody has edited it")
    spec = json.loads(pathlib.Path(a.spec).read_text(encoding="utf-8"))
    check(spec)
    tmp = pathlib.Path(tempfile.mkdtemp())
    pdf = tmp / "preview.pdf" if a.preview else None
    proc = subprocess.Popen(
        ["soffice", "--headless", "--norestore", f"-env:UserInstallation={(tmp / 'profile').as_uri()}",
         f"--accept=pipe,name={tmp.name};urp;"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    desktop = None
    try:
        local = uno.getComponentContext()
        resolver = local.ServiceManager.createInstanceWithContext("com.sun.star.bridge.UnoUrlResolver", local)
        for _ in range(60):  # soffice takes a few seconds to open its pipe
            try:
                ctx = resolver.resolve(f"uno:pipe,name={tmp.name};urp;StarOffice.ComponentContext")
                break
            except Exception:
                time.sleep(1)
        else:
            sys.exit("soffice did not start")
        desktop = ctx.ServiceManager.createInstanceWithContext("com.sun.star.frame.Desktop", ctx)
        build(desktop, spec, out, pdf)
        if pdf:
            pathlib.Path(a.preview).mkdir(parents=True, exist_ok=True)
            subprocess.run(["pdftoppm", "-r", "32", "-png", str(pdf), str(pathlib.Path(a.preview) / out.stem)], check=True)
        print(f"{out}: {len(spec['slides'])} slides")
    finally:
        if desktop:
            try:
                desktop.terminate()
            except Exception:
                pass  # the bridge drops as soffice exits
        else:
            proc.terminate()
        proc.wait(timeout=30)
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
