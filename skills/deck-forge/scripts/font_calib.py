"""font_calib.py - 品牌字体字宽标定（预览渲染器 + 像素测量）

为什么需要: 品牌字体（如 Bose Text）常不在渲染器里，替代字体字宽不同，
直接按 Arial 估算会导致 PowerPoint 里"出格"。本脚本生成标定页 -> 渲染 -> 量像素，
得到每个字符的真实字宽表，供 deck_kit.tw() 使用。

两段式（中间需要调用 file_get_pages_raster 工具渲染）:
  1) plan = make_calibration_deck(src_pptx, out_pptx, face='Bose Text')
     json.dump(plan, open('cal_plan.json','w'))
  2) 调 file_get_pages_raster(out_pptx, pages=[1..N], scale=4)
  3) metrics = measure_calibration(pages_dir, plan, slide_w_in=12.6)
     json.dump(metrics, open('<brand>_text_metrics.json','w'))

先做"真伪测试": 最后一页同时用 face 和一个不存在的字体 ZZNoSuchFont 写同一句话；
两行宽度一模一样 => 渲染器没有加载品牌字体（用的是替代字体），此时结果只能当估算，
deck_kit.SLACK 用 1.05；不一样 => 真字体，SLACK 用 1.02。
要拿到真字体: 用用户在 PowerPoint 里"嵌入字体"另存过的文件作为 src_pptx。
"""
import string
import numpy as np
from PIL import Image
from lxml import etree
from pptx import Presentation
from pptx.util import Pt, Inches
from pptx.dml.color import RGBColor

A = '{http://schemas.openxmlformats.org/drawingml/2006/main}'
ROWS, ROWH, TOP0 = 26, 0.24, 0.35
COLS = [(0.3, 10, False), (1.9, 30, False), (6.0, 10, True), (7.6, 30, True)]
EXTRA = ['’', '‘', '“', '”', '–', '—', '•', '▪', '·', '→', '×', '®', '≥', '≤', '①', '②', '③', '④']


def _mk(slide, text, x, y, bold, face, sz=10, w=6, h=ROWH):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h)); tf = tb.text_frame
    bp = tf._txBody.find(A + 'bodyPr')
    for k in ('lIns', 'rIns', 'tIns', 'bIns'):
        bp.set(k, '0')
    bp.set('wrap', 'none')
    r = tf.paragraphs[0].add_run(); r.text = text; r.font.size = Pt(sz); r.font.bold = bold
    r.font.name = face; r.font.color.rgb = RGBColor(0, 0, 0)
    rpr = r._r.find(A + 'rPr')
    for tag in ('ea', 'cs'):
        e = etree.SubElement(rpr, A + tag); e.set('typeface', face)


def make_calibration_deck(src_pptx, out_pptx, face='Bose Text', layout_name=None):
    """以 src_pptx 为底（保留其嵌入字体），清空页面后生成标定页"""
    import shutil
    shutil.copy(src_pptx, out_pptx)
    prs = Presentation(out_pptx); lst = prs.slides._sldIdLst
    for sid in list(lst):
        prs.part.drop_rel(sid.get('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id')); lst.remove(sid)
    lay = next((l for l in prs.slide_layouts if l.name == layout_name), prs.slide_layouts[-1]) if layout_name else prs.slide_layouts[-1]
    chars = list(dict.fromkeys([c for c in string.printable if c not in '\t\n\r\x0b\x0c'] + EXTRA))
    plan = []
    for k in range(0, len(chars), ROWS):
        sl = prs.slides.add_slide(lay)
        for ph in list(sl.placeholders):
            ph._element.getparent().remove(ph._element)
        for j, c in enumerate(chars[k:k + ROWS]):
            y = TOP0 + j * ROWH
            for x, n, b in COLS:
                _mk(sl, ('[' + ' ' * n + ']') if c == ' ' else c * n, x, y, b, face)
            plan.append((c, len(prs.slides), y))
    sl = prs.slides.add_slide(lay)                       # 真伪测试页
    for ph in list(sl.placeholders):
        ph._element.getparent().remove(ph._element)
    for k, f in enumerate([face, 'ZZNoSuchFont']):
        _mk(sl, 'Quick brown fox jumps; 24/7 WAF', 0.3, 0.3 + k * 0.6, False, f, sz=24, w=12, h=0.5)
    prs.save(out_pptx)
    return dict(face=face, plan=plan, probe_page=len(prs.slides))


def _ink(arr, dpi, x0, x1, y0, y1):
    sub = arr[int(y0 * dpi):int(y1 * dpi), int(x0 * dpi):int(x1 * dpi)]
    c = np.where((sub < 128).any(axis=0))[0]
    return None if len(c) == 0 else ((c[0] + int(x0 * dpi)) / dpi, (c[-1] + int(x0 * dpi)) / dpi)


def measure_calibration(page_paths, plan, slide_w_in=12.6):
    """page_paths: {page_no: png_path}; 返回 ({char:[regular_em,bold_em]}, real_font_bool)"""
    pages = {p: np.array(Image.open(v).convert('L')) for p, v in page_paths.items()}
    dpi = next(iter(pages.values())).shape[1] / slide_w_in
    out = {}
    for c, pg, y in plan['plan']:
        arr = pages[pg]; res = []
        for (xa, na, b), (xb, nb, _), xe in (((0.3, 10, False), (1.9, 30, False), 6.0), ((6.0, 10, True), (7.6, 30, True), 12.55)):
            ea = _ink(arr, dpi, xa - 0.05, xb - 0.05, y, y + ROWH); eb = _ink(arr, dpi, xb - 0.05, xe - 0.05, y, y + ROWH)
            res.append(None if (ea is None or eb is None) else ((eb[1] - eb[0]) - (ea[1] - ea[0])) / 20 * 72 / 10)
        out[c] = res
    probe = pages.get(plan['probe_page'])
    real = None
    if probe is not None:
        w1 = _ink(probe, dpi, 0.25, 12.5, 0.3, 0.8); w2 = _ink(probe, dpi, 0.25, 12.5, 0.9, 1.4)
        if w1 and w2:
            real = abs((w1[1] - w1[0]) - (w2[1] - w2[0])) > 0.05
    return out, real
