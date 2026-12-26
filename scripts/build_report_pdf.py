#!/usr/bin/env python3
"""Render report/report.md + cfo_memo.md to PDF (reportlab, no external assets)."""
import base64, io, re
from pathlib import Path
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_LEFT
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Table,
                                TableStyle, Image, PageBreak, HRFlowable)
ROOT = Path(__file__).resolve().parents[1]
INK = colors.HexColor("#14213D"); MUTED = colors.HexColor("#64748B")
AMBER = colors.HexColor("#E8A33D"); GRID = colors.HexColor("#E2E8F0")
def _owl_image(mm_size):
    png = ROOT / "assets/owl.png"; b64 = ROOT / "assets/owl.png.b64"
    src = str(png) if png.exists() else io.BytesIO(base64.b64decode("".join(b64.read_text().split())))
    return Image(src, width=mm_size*mm, height=mm_size*mm)
def st(name, **kw):
    base = dict(fontName="Helvetica", textColor=INK, leading=14, fontSize=10, alignment=TA_LEFT)
    base.update(kw); return ParagraphStyle(name, **base)
S = {"h1": st("h1", fontSize=20, leading=24, fontName="Helvetica-Bold", spaceAfter=6),
     "h2": st("h2", fontSize=14, leading=17, fontName="Helvetica-Bold", spaceBefore=14, spaceAfter=5),
     "h3": st("h3", fontSize=11.5, leading=14, fontName="Helvetica-Bold", spaceBefore=10, spaceAfter=4),
     "body": st("body", spaceAfter=5), "small": st("small", fontSize=8.5, leading=11, textColor=MUTED),
     "cell": st("cell", fontSize=8.2, leading=10.5), "cellh": st("cellh", fontSize=8.2, leading=10.5, fontName="Helvetica-Bold", textColor=colors.white)}
def esc(t):
    t = re.sub(r"<img[^>]*>", "", t)  # owl is drawn in the PDF header, not inline
    t = t.replace("&","&amp;").replace("<","&lt;").replace(">","&gt;")
    t = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"`([^`]+)`", r"<font face='Courier' size='8.5'>\1</font>", t)
    t = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", t)
    return t.replace("₹","Rs ").replace("−","-").replace("–","-").replace("—","-").replace("×","x").replace("≤","<=").replace("≥",">=").replace("→","->")
def footer(canvas, doc):
    canvas.saveState(); canvas.setFont("Helvetica", 8); canvas.setFillColor(MUTED)
    canvas.drawString(15*mm, 12*mm, "does-the-night-pay - Zippto Night Owl analysis - aggregates only, no raw data")
    canvas.drawRightString(195*mm, 12*mm, f"Page {doc.page}")
    canvas.setStrokeColor(AMBER); canvas.line(15*mm, 15*mm, 195*mm, 15*mm); canvas.restoreState()
CHARTS = {"margin_waterfall_night.png": "Night margin build-up",
          "city_night_margin.png": "City night margin",
          "store_night_density.png": "Store-night density vs break-even",
          "weekly_lift_decay.png": "Weekly lift decay"}
def render(md_path, pdf_path, title, subtitle, one_page=False, chart_after=None):
    if one_page:
        S["body"]=st("body1", fontSize=8.0, leading=9.8, spaceAfter=2.5)
        S["h1"]=st("h11", fontSize=16, leading=19, fontName="Helvetica-Bold", spaceAfter=3)
        S["h2"]=st("h21", fontSize=11, leading=13, fontName="Helvetica-Bold", spaceBefore=5, spaceAfter=2)
        S["cell"]=st("cell1", fontSize=7.8, leading=9.5); S["cellh"]=st("cellh1", fontSize=7.8, leading=9.5, fontName="Helvetica-Bold", textColor=colors.white)
    lines = md_path.read_text().splitlines(); story = []
    owl_mm = 14 if one_page else 20
    header = Table([[_owl_image(owl_mm),
                     [Paragraph(esc(title), S["h1"]), Paragraph(esc(subtitle), S["small"])]]],
                   colWidths=[(owl_mm+4)*mm, (180 if not one_page else 186)*mm-(owl_mm+4)*mm])
    header.setStyle(TableStyle([("VALIGN",(0,0),(-1,-1),"MIDDLE"),
        ("LEFTPADDING",(0,0),(-1,-1),0),("RIGHTPADDING",(0,0),(-1,-1),0),
        ("TOPPADDING",(0,0),(-1,-1),0),("BOTTOMPADDING",(0,0),(-1,-1),0)]))
    story += [header, Spacer(1,2 if one_page else 4),
              HRFlowable(width="100%", color=AMBER, thickness=1.2), Spacer(1,4 if one_page else 6)]
    i = 0; inserted = set()
    while i < len(lines):
        ln = lines[i].rstrip()
        if not ln.strip(): i += 1; continue
        if ln.startswith("|") :
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-{2,}:?", c or "-") for c in cells): rows.append(cells)
                i += 1
            if rows:
                ncol = max(len(r) for r in rows)
                data = [[Paragraph(esc(c), S["cellh"] if ri==0 else S["cell"]) for c in r+[""]*(ncol-len(r))] for ri,r in enumerate(rows)]
                w = 180*mm/ncol
                tb = Table(data, colWidths=[w]*ncol, repeatRows=1)
                tb.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),INK),("GRID",(0,0),(-1,-1),0.4,GRID),
                    ("VALIGN",(0,0),(-1,-1),"TOP"),("TOPPADDING",(0,0),(-1,-1),3),("BOTTOMPADDING",(0,0),(-1,-1),3)]))
                story += [tb, Spacer(1,6)]
            continue
        m = re.match(r"^(#{1,3})\s+(.*)", ln)
        if m:
            lvl = len(m.group(1)); txt = m.group(2)
            if not (lvl==1 and len(story)<8): story.append(Paragraph(esc(txt), S[f"h{min(lvl,3)}"]))
            i += 1
            if chart_after:
                for key, fname in chart_after.items():
                    if key.lower() in txt.lower() and fname not in inserted:
                        p = ROOT/"outputs/charts"/fname
                        if p.exists(): story += [Image(str(p), width=170*mm, height=88*mm), Spacer(1,4)]
                        inserted.add(fname)
            continue
        if ln.startswith(("- ","* ")):
            story.append(Paragraph("- " + esc(ln[2:]), S["body"])); i += 1; continue
        if re.match(r"^\d+\.\s", ln):
            story.append(Paragraph(esc(ln), S["body"])); i += 1; continue
        if ln.startswith("> "):
            story.append(Paragraph(esc(ln[2:]), S["small"])); i += 1; continue
        if ln.startswith("---"): story.append(HRFlowable(width="100%", color=GRID)); i += 1; continue
        # paragraph: join wrapped lines
        buf = [ln]; i += 1
        while i < len(lines) and lines[i].strip() and not re.match(r"^(#|\||- |\* |\d+\.\s|>)", lines[i]):
            buf.append(lines[i].strip()); i += 1
        story.append(Paragraph(esc(" ".join(buf)), S["body"]))
    mg = 12*mm if one_page else 15*mm
    doc = SimpleDocTemplate(str(pdf_path), pagesize=A4, leftMargin=mg, rightMargin=mg,
                            topMargin=9*mm if one_page else 16*mm, bottomMargin=14*mm if one_page else 18*mm, title=title)
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    print(pdf_path, pdf_path.stat().st_size)
if __name__ == "__main__":
    render(ROOT/"report/report.md", ROOT/"report/report.pdf",
           "Does the night pay?",
           "Zippto Night Owl: midnight-to-4 AM unit economics and free-delivery experiment readout. Night = 00:00-04:00 IST; since launch = on/after 28 Sep 2026; cleaned delivered orders.",
           chart_after={"3. Unit economics":"margin_waterfall_night.png","5.3 Novelty":"weekly_lift_decay.png","3.2 Margin by":"city_night_margin.png"})
    render(ROOT/"report/cfo_memo.md", ROOT/"report/cfo_memo.pdf",
           "CFO memo: does the night pay?",
           "Two decisions: night footprint and fee waiver. One page; numbers trace to outputs/metrics.json.", one_page=True)
