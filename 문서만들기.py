"""문서 만들기 — 대화로 정리한 글(간단한 마크다운)을 엑셀(.xlsx)·파워포인트(.pptx)·한글(.hwpx) 파일로 만든다.
쓰는 꾸러미: openpyxl(MIT) · python-pptx(MIT) · python-hwpx(Apache-2.0). 없으면 그 형식은 못 만든다고 답한다."""
import datetime
import os
import re

FONT = "맑은 고딕"


def parse(title, content):
    doc = {"제목": str(title or "").strip(), "부분": [], "표": []}
    cur = None
    table = None
    for raw in str(content or "").replace("\r", "").split("\n"):
        ln = raw.strip()
        if ln.startswith("|") and ln.count("|") >= 2:
            cells = [c.strip() for c in ln.strip("|").split("|")]
            if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
                continue
            if table is None:
                table = []
                doc["표"].append(table)
            table.append(cells)
            continue
        table = None
        if not ln:
            continue
        m = re.match(r"^(#{1,6})\s*(.+)$", ln)
        if m:
            if len(m.group(1)) == 1 and not doc["제목"]:
                doc["제목"] = m.group(2).strip()
                continue
            if len(m.group(1)) == 1 and not doc["부분"] and not doc["표"]:
                continue
            cur = {"소제목": m.group(2).strip(), "요점": [], "문단": []}
            doc["부분"].append(cur)
            continue
        if cur is None:
            cur = {"소제목": "", "요점": [], "문단": []}
            doc["부분"].append(cur)
        m = re.match(r"^(?:[-*•·]|\d+[.)])\s*(.+)$", ln)
        if m:
            cur["요점"].append(re.sub(r"\*\*(.+?)\*\*", r"\1", m.group(1)).strip())
        else:
            cur["문단"].append(re.sub(r"\*\*(.+?)\*\*", r"\1", ln))
    doc["제목"] = doc["제목"] or "구름 정리"
    return doc


def _today():
    return datetime.datetime.now().strftime("%Y년 %m월 %d일")


_숫자꼴 = re.compile(r"^([-+]?)(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?\s*(원|%)?$")


def 숫자로(v):
    # 표 칸의 글 → (숫자, 칸 서식). 숫자로 보기 어려우면 (None, None) = 글자 그대로.
    # 숫자로 안 바꾸는 것: 0 으로 시작하는 번호(전화·우편·코드), 15자리 넘는 번호(엑셀이 끝자리를 버림), 날짜·기간처럼 다른 글자가 섞인 것
    t = str(v or "").strip()
    m = _숫자꼴.match(t)
    if not m:
        return None, None
    sign, whole, frac, unit = m.groups()
    digits = whole.replace(",", "")
    if (len(digits) > 1 and digits.startswith("0")) or len(digits) + len(frac or "") > 15:
        return None, None
    if sign == "+" and not unit:
        return None, None
    n = float(sign.replace("+", "") + digits + frac) if frac else int(sign.replace("+", "") + digits)
    dec = "." + "0" * (len(frac) - 1) if frac else ""
    if unit == "%":
        return n / 100, "0" + dec + "%"
    base = ("#,##0" if ("," in whole or unit == "원") else "0") + dec
    if unit == "원":
        return n, base + '"원"'
    return n, (base if ("," in whole or frac) else None)


def make_xlsx(doc, path):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    thin = Side(style="thin", color="BFBFBF")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    head_fill = PatternFill("solid", fgColor="1F4E79")
    zebra = PatternFill("solid", fgColor="F2F6FA")

    def width_of(s):
        return sum(2 if ord(ch) > 0x2E80 else 1 for ch in str(s))

    def write_table(ws, start_row, rows):
        ncol = max(len(r) for r in rows)
        widths = [0] * ncol
        for i, r in enumerate(rows):
            for j in range(ncol):
                v = r[j] if j < len(r) else ""
                num, fmt = (None, None) if i == 0 else 숫자로(v)
                c = ws.cell(row=start_row + i, column=j + 1, value=v if num is None else num)
                if fmt:
                    c.number_format = fmt
                c.border = border
                c.alignment = Alignment(vertical="center", wrap_text=True)
                c.font = Font(name=FONT, size=11, bold=(i == 0), color=("FFFFFF" if i == 0 else "000000"))
                if i == 0:
                    c.fill = head_fill
                    c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
                elif i % 2 == 0:
                    c.fill = zebra
                widths[j] = max(widths[j], width_of(v))
        for j, w in enumerate(widths):
            col = get_column_letter(j + 1)
            ws.column_dimensions[col].width = max(ws.column_dimensions[col].width or 0, min(60, max(10, w + 4)))
        return start_row + len(rows)

    ws = wb.active
    ws.title = "정리"
    ws["A1"] = doc["제목"]
    ws["A1"].font = Font(name=FONT, size=16, bold=True, color="1F4E79")
    ws["A2"] = f"구름이 만든 문서 · {_today()}"
    ws["A2"].font = Font(name=FONT, size=9, color="808080")
    rows = [["구분", "내용"]]
    for p in doc["부분"]:
        items = p["요점"] + p["문단"]
        for k, it in enumerate(items or [""]):
            rows.append([p["소제목"] if k == 0 else "", it])
    end = write_table(ws, 4, rows) if len(rows) > 1 else 4
    ws.freeze_panes = "A5"
    for i, t in enumerate(doc["표"], 1):
        tw = wb.create_sheet(f"표{i}")
        tw["A1"] = doc["제목"] + (f" — 표 {i}" if len(doc["표"]) > 1 else " — 표")
        tw["A1"].font = Font(name=FONT, size=14, bold=True, color="1F4E79")
        write_table(tw, 3, t)
        tw.freeze_panes = "A4"
    if not doc["부분"] and doc["표"]:
        wb.remove(ws)
    wb.save(path)
    return path


def make_pptx(doc, path):
    from pptx import Presentation
    from pptx.dml.color import RGBColor
    from pptx.enum.shapes import MSO_SHAPE
    from pptx.util import Emu, Pt

    NAVY, ACCENT, GRAY = RGBColor(0x1F, 0x4E, 0x79), RGBColor(0xF0, 0x8A, 0x24), RGBColor(0x59, 0x59, 0x59)
    prs = Presentation()
    prs.slide_width, prs.slide_height = Emu(12192000), Emu(6858000)
    W, H = prs.slide_width, prs.slide_height
    blank = prs.slide_layouts[6]

    def textbox(slide, x, y, w, h, text, size, bold=False, color=None, align=None):
        tb = slide.shapes.add_textbox(x, y, w, h)
        tf = tb.text_frame
        tf.word_wrap = True
        p = tf.paragraphs[0]
        p.text = text
        f = p.runs[0].font if p.runs else p.font
        f.size, f.bold, f.name = Pt(size), bold, FONT
        if color:
            f.color.rgb = color
        if align is not None:
            p.alignment = align
        return tb

    def bar(slide):
        r = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, W, Emu(1000000))
        r.fill.solid()
        r.fill.fore_color.rgb = NAVY
        r.line.fill.background()
        a = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, Emu(1000000), W, Emu(60000))
        a.fill.solid()
        a.fill.fore_color.rgb = ACCENT
        a.line.fill.background()

    s = prs.slides.add_slide(blank)
    bg = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, W, H)
    bg.fill.solid()
    bg.fill.fore_color.rgb = NAVY
    bg.line.fill.background()
    ac = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Emu(800000), Emu(3500000), Emu(1600000), Emu(80000))
    ac.fill.solid()
    ac.fill.fore_color.rgb = ACCENT
    ac.line.fill.background()
    textbox(s, Emu(800000), Emu(2000000), W - Emu(1600000), Emu(1400000), doc["제목"], 40, True, RGBColor(0xFF, 0xFF, 0xFF))
    textbox(s, Emu(800000), Emu(3800000), W - Emu(1600000), Emu(600000), f"구름 정리 · {_today()}", 18, False, RGBColor(0xDD, 0xE6, 0xF0))

    for p in doc["부분"]:
        items = p["요점"] + p["문단"]
        chunks = [items[i:i + 6] for i in range(0, len(items), 6)] or [[]]
        for k, ch in enumerate(chunks):
            s = prs.slides.add_slide(blank)
            bar(s)
            head = (p["소제목"] or doc["제목"]) + (f" ({k + 1})" if len(chunks) > 1 else "")
            textbox(s, Emu(600000), Emu(220000), W - Emu(1200000), Emu(700000), head, 28, True, RGBColor(0xFF, 0xFF, 0xFF))
            tb = s.shapes.add_textbox(Emu(800000), Emu(1400000), W - Emu(1600000), H - Emu(2000000))
            tf = tb.text_frame
            tf.word_wrap = True
            for i, it in enumerate(ch):
                para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
                para.text = "•  " + it
                para.space_after = Pt(14)
                for r in para.runs:
                    r.font.size, r.font.name = Pt(22 if len(ch) <= 4 else 18), FONT
                    r.font.color.rgb = GRAY
    for i, t in enumerate(doc["표"], 1):
        s = prs.slides.add_slide(blank)
        bar(s)
        textbox(s, Emu(600000), Emu(220000), W - Emu(1200000), Emu(700000), doc["제목"] + " — 표", 28, True, RGBColor(0xFF, 0xFF, 0xFF))
        rows, cols = min(len(t), 12), max(len(r) for r in t)
        shape = s.shapes.add_table(rows, cols, Emu(600000), Emu(1400000), W - Emu(1200000), Emu(400000) * rows)
        for r in range(rows):
            for c in range(cols):
                cell = shape.table.cell(r, c)
                cell.text = t[r][c] if c < len(t[r]) else ""
                for para in cell.text_frame.paragraphs:
                    for run in para.runs:
                        run.font.size, run.font.name, run.font.bold = Pt(14), FONT, (r == 0)
    prs.save(path)
    return path


def make_hwpx(doc, path):
    from hwpx import HwpxDocument

    d = HwpxDocument.new()
    title_style = d.ensure_run_style(bold=True, size=18, color="#1F4E79")
    head_style = d.ensure_run_style(bold=True, size=13, color="#1F4E79")
    small = d.ensure_run_style(size=9, color="#808080")
    d.add_paragraph(doc["제목"], char_pr_id_ref=title_style)
    d.add_paragraph(f"구름이 만든 문서 · {_today()}", char_pr_id_ref=small)
    d.add_paragraph("")
    for p in doc["부분"]:
        if p["소제목"]:
            d.add_paragraph(p["소제목"], char_pr_id_ref=head_style)
        for para in p["문단"]:
            d.add_paragraph(para)
        for it in p["요점"]:
            d.add_paragraph("• " + it)
        d.add_paragraph("")
    for t in doc["표"]:
        rows, cols = len(t), max(len(r) for r in t)
        tb = d.add_table(rows, cols)
        for r in range(rows):
            for c in range(cols):
                tb.set_cell_text(r, c, t[r][c] if c < len(t[r]) else "")
        d.add_paragraph("")
    d.save_to_path(path)
    return path


MAKERS = {"xlsx": make_xlsx, "pptx": make_pptx, "hwpx": make_hwpx}
NAMES = {"xlsx": "엑셀", "pptx": "파워포인트", "hwpx": "한글"}


def safe_name(s):
    s = re.sub(r'[\\/:*?"<>|\r\n\t]+', " ", str(s or "")).strip()
    return re.sub(r"\s+", " ", s)[:40] or "구름 정리"


def make(fmt, title, content, out_dir):
    fmt = str(fmt or "").lower().lstrip(".")
    fmt = {"excel": "xlsx", "엑셀": "xlsx", "ppt": "pptx", "파워포인트": "pptx", "hwp": "hwpx", "한글": "hwpx"}.get(fmt, fmt)
    if fmt not in MAKERS:
        raise ValueError("형식은 xlsx·pptx·hwpx 중 하나")
    doc = parse(title, content)
    if not doc["부분"] and not doc["표"]:
        raise ValueError("내용이 비어 있어요")
    os.makedirs(out_dir, exist_ok=True)
    base = f"{safe_name(doc['제목'])}_{datetime.datetime.now().strftime('%m%d_%H%M%S')}"
    path = os.path.join(out_dir, base + "." + fmt)
    MAKERS[fmt](doc, path)
    return path, doc
