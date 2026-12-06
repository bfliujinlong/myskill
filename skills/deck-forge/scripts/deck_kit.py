"""deck_kit.py - 客户汇报 PPT 六道工序的公共工具（python-pptx）

用法（run_python 内）:
    exec(open('<skill_dir>/scripts/deck_kit.py', encoding='utf-8').read())
    kit_load_metrics('<skill_dir>/templates/brands/bose_text_metrics.json')

函数分组:
  测量      tw / para_h / fit_h / text_lines           —— 按品牌字体真实字宽估算换行与高度
  绘制      style_run / tbox / hline / rect / section_label / score_bar
  表格      ln_el / set_cell_lines / restyle_table      —— 细线表格（无底色、表头深色下划线）
  版式      unify_margins / clip_to_container / set_bg / blend_rect / swap_picture
  文字      set_text_keep / paras_br / bullets_of
  质检      slide_tokens / text_diff / font_census / drop_unused_embedded_fonts
所有尺寸单位: 英寸(in)；字号: pt。
"""
import re, io, json, copy, zipfile, collections
from lxml import etree
from pptx import Presentation
from pptx.util import Emu, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR

A = '{http://schemas.openxmlformats.org/drawingml/2006/main}'
P = '{http://schemas.openxmlformats.org/presentationml/2006/main}'
RNS = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}embed'
IN = 914400
E = lambda x: Emu(int(round(x * IN)))

# ---------------------------------------------------------------- 颜色（默认 Bose，换品牌时覆盖）
KIT = dict(INK='3D4448', MUTED='4E575C', SUB='5A6378', BLUE='005BFF', RULE='B3BEC7',
           DK2='3E4749', LT2='F1EFEE', ORANGE='FF781F', BODY_FONT='Bose Text')

# ---------------------------------------------------------------- 测量
_METRICS = {}
SLACK = 1.02   # 真实字体实测时 1.02；仅有替代字体估算时改 1.05


def kit_load_metrics(path, slack=1.02):
    """载入字宽表 {char: [regular_em, bold_em]}（由 font_calib.py 实测生成）"""
    global _METRICS, SLACK
    _METRICS = json.load(open(path, encoding='utf-8'))
    SLACK = slack


def _cw(ch, bold):
    v = _METRICS.get(ch)
    if v and v[1 if bold else 0]:
        return v[1 if bold else 0]
    if ord(ch) > 0x2E80:      # 中日韩全角
        return 1.0
    return 0.6


def tw(text, sz, bold=False):
    """文本宽度（pt）"""
    return sum(_cw(c, bold) for c in text) * sz * SLACK


_TOK = re.compile(r'[\u2e80-\u9fff\uff00-\uffef\u3000-\u303f]|[^\s\u2e80-\u9fff\uff00-\uffef\u3000-\u303f]+|\s+')


def para_h(runs, width_pt, sz):
    """runs=[(text,bold)] 在 width_pt 宽度内的行数（英文按词、中文按字换行）"""
    lines, cur = 1, 0.0
    for txt, b in runs:
        for tok in _TOK.findall(txt):
            if tok == '\n':
                lines += 1; cur = 0; continue
            w = tw(tok, sz, b)
            if tok.isspace():
                cur += w; continue
            if cur + w > width_pt and cur > 0:
                lines += 1; cur = w
            else:
                cur += w
    return lines


def fit_h(paras, width_in, lsp=1.0, after_pt=0):
    """paras=[[(text,sz,bold,color),...], ...] -> 所需高度（英寸）"""
    H = 0.0
    for k, runs in enumerate(paras):
        sz = max(r[1] for r in runs)
        n = para_h([(t, b) for t, _, b, _ in runs], width_in * 72, sz)
        H += n * sz * 1.2 * lsp + (after_pt if k < len(paras) - 1 else 0)
    return H / 72


def text_lines(text, sz, width_in, bold=False):
    return para_h([(text, bold)], width_in * 72, sz)


def best_size(items, width_in, max_h_in, sizes=(10, 9.5, 9, 8.5, 8, 7.5), lsp=1.05):
    """同组元素取「全部放得下」的最大字号；items=[text,...]"""
    for sz in sizes:
        if all(fit_h([[(t, sz, False, None)]], width_in, lsp) <= max_h_in for t in items):
            return sz
    return sizes[-1]

# ---------------------------------------------------------------- 绘制


def style_run(r, sz, bold=False, color=None, face=None):
    face = face or KIT['BODY_FONT']
    r.font.size = Pt(sz); r.font.bold = bold; r.font.name = face
    r.font.color.rgb = RGBColor.from_string(color or KIT['INK'])
    rpr = r._r.find(A + 'rPr')
    for tag in ('ea', 'cs'):
        e = rpr.find(A + tag)
        if e is None:
            e = etree.SubElement(rpr, A + tag)
        e.set('typeface', face)


def tbox(slide, x, y, w, h, paras, anchor=MSO_ANCHOR.TOP, lsp=1.0, after=0, align=None, wrap=True):
    """零内边距文本框；paras=[[(text,sz,bold,color),...], ...]"""
    tb = slide.shapes.add_textbox(E(x), E(y), E(w), E(h)); tf = tb.text_frame; tf.word_wrap = wrap
    bp = tf._txBody.find(A + 'bodyPr')
    for k in ('lIns', 'rIns', 'tIns', 'bIns'):
        bp.set(k, '0')
    tf.vertical_anchor = anchor
    for k, runs in enumerate(paras):
        p = tf.paragraphs[0] if k == 0 else tf.add_paragraph()
        p.line_spacing = lsp
        if after and k < len(paras) - 1:
            p.space_after = Pt(after)
        if align is not None:
            p.alignment = align
        for txt, sz, b, c in runs:
            r = p.add_run(); r.text = txt; style_run(r, sz, b, c)
    return tb


def hline(slide, x1, y, x2, color=None, w=0.75):
    """细线；0.75pt 起步（0.5pt 在部分渲染器会丢线）"""
    ln = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, E(x1), E(y), E(x2), E(y))
    ln.line.color.rgb = RGBColor.from_string(color or KIT['RULE']); ln.line.width = Pt(w)
    return ln


def rect(slide, x, y, w, h, fill, shape=MSO_SHAPE.RECTANGLE):
    r = slide.shapes.add_shape(shape, E(x), E(y), E(w), E(h))
    r.fill.solid(); r.fill.fore_color.rgb = RGBColor.from_string(fill)
    r.line.fill.background(); r.shadow.inherit = False
    return r


def section_label(slide, x, y, text, w=4.0, sz=10, bar=None):
    """蓝色竖条 + 加粗小标题（替代深色胶囊/色块标题）"""
    rect(slide, x, y, 0.04, 0.22, bar or KIT['BLUE'])
    return tbox(slide, x + 0.12, y, w - 0.12, 0.22, [[(text, sz, True, KIT['INK'])]], anchor=MSO_ANCHOR.MIDDLE)


def score_bar(slide, x, cy, score, total=5, color=None, text_color=None):
    """'3/5' + 5 格进度；分数文字用深色保证对比度，进度格用强调色"""
    tbox(slide, x, cy - 0.1, 0.3, 0.2, [[(f'{score}/{total}', 9, True, text_color or KIT['INK'])]],
         anchor=MSO_ANCHOR.MIDDLE, wrap=False)
    for j in range(total):
        rect(slide, x + 0.33 + j * 0.10, cy - 0.04, 0.08, 0.08, (color or KIT['DK2']) if j < score else 'D6DADE')

# ---------------------------------------------------------------- 细线表格


def ln_el(tag, w_pt=None, color=None):
    el = etree.Element(A + tag)
    if w_pt is None:
        el.set('w', '0'); etree.SubElement(el, A + 'noFill')
    else:
        el.set('w', str(int(w_pt * 12700))); el.set('cap', 'flat'); el.set('cmpd', 'sng'); el.set('algn', 'ctr')
        sf = etree.SubElement(el, A + 'solidFill'); etree.SubElement(sf, A + 'srgbClr').set('val', color)
        etree.SubElement(el, A + 'prstDash').set('val', 'solid')
    return el


def set_cell_lines(tc, bottom=None, top=None, fill=None):
    tcPr = tc.get_or_add_tcPr()
    for ch in list(tcPr):
        tcPr.remove(ch)
    for tag, spec in (('lnL', None), ('lnR', None), ('lnT', top), ('lnB', bottom)):
        tcPr.append(ln_el(tag, *spec) if spec else ln_el(tag))
    if fill:
        sf = etree.SubElement(tcPr, A + 'solidFill'); etree.SubElement(sf, A + 'srgbClr').set('val', fill)
    else:
        etree.SubElement(tcPr, A + 'noFill')


def restyle_table(gf, colw, body_sz, hdr_sz, mLR=0.06, mTB=0.04, center_from=1, color_fn=None):
    """把任意表格改成细线风格；按内容重算行高。color_fn(i,j,text,default)->hex 可给 Y/N/Support 着色"""
    tbl = gf.table
    for j, wd in enumerate(colw):
        tbl.columns[j].width = E(wd)
    tp = tbl._tbl.find(A + 'tblPr')
    for k in ('firstRow', 'bandRow', 'firstCol', 'lastRow', 'lastCol', 'bandCol'):
        tp.attrib.pop(k, None)
    n = len(tbl.rows); heights = []
    for i, row in enumerate(tbl.rows):
        hmax = 0
        for j, cell in enumerate(row.cells):
            tc = cell._tc
            set_cell_lines(tc, bottom=(0.75, KIT['DK2']) if i in (0, n - 1) else (0.75, KIT['RULE']))
            pr = tc.tcPr
            for k, v in (('marL', mLR), ('marR', mLR), ('marT', mTB), ('marB', mTB)):
                pr.set(k, str(int(v * IN)))
            pr.set('anchor', 'b' if i == 0 else 'ctr')
            sz = hdr_sz if i == 0 else body_sz
            for p in cell.text_frame.paragraphs:
                p.alignment = PP_ALIGN.CENTER if j >= center_from else PP_ALIGN.LEFT
                for r in p.runs:
                    col = KIT['SUB'] if i == 0 else KIT['INK']
                    if color_fn:
                        col = color_fn(i, j, r.text, col)
                    style_run(r, sz, True if i == 0 else bool(r.font.bold), col)
            hmax = max(hmax, fit_h([[(cell.text_frame.text, sz, i == 0, None)]], colw[j] - 2 * mLR) + 2 * mTB)
        heights.append(max(hmax, 0.26 if i == 0 else 0.24))
    for i, hh in enumerate(heights):
        tbl.rows[i].height = E(hh)
    gf.width = E(sum(colw)); gf.height = E(sum(heights))
    return sum(heights)

# ---------------------------------------------------------------- 版式


def geom(sh):
    pg = sh._element.find('.//' + A + 'prstGeom')
    return pg.get('prst') if pg is not None else 'custom'


def unify_margins(slide, L, R):
    """把非占位符内容按比例横向映射到 [L,R]；图片/图标/圆点只平移不拉伸"""
    shapes = [sh for sh in slide.shapes if not sh.is_placeholder]
    if not shapes:
        return None
    x0 = min(sh.left for sh in shapes) / IN; x1 = max(sh.left + sh.width for sh in shapes) / IN
    k = (R - L) / (x1 - x0)
    for sh in shapes:
        l = sh.left / IN; w = sh.width / IN
        keep = sh.shape_type in (13, 6) or geom(sh) == 'ellipse' or (w < 0.5 and sh.shape_type != 9)
        if getattr(sh, 'has_table', False) and sh.has_table:
            for c in sh.table.columns:
                c.width = int(c.width * k)
            sh.left = E(L + (l - x0) * k)
        elif keep:
            c = l + w / 2; sh.left = E(L + (c - x0) * k - w / 2)
        else:
            sh.left = E(L + (l - x0) * k); sh.width = E(w * k)
    return round(x0, 2), round(x1, 2), round(k, 3)


def set_bg(slide, color):
    cSld = slide._element.find(P + 'cSld'); old = cSld.find(P + 'bg')
    if old is not None:
        cSld.remove(old)
    bg = etree.Element(P + 'bg'); cSld.insert(0, bg)
    bgPr = etree.SubElement(bg, P + 'bgPr'); sf = etree.SubElement(bgPr, A + 'solidFill')
    etree.SubElement(sf, A + 'srgbClr').set('val', color); etree.SubElement(bgPr, A + 'effectLst')


def blend_rect(slide, x, y, w, h, color, ang=0):
    """从 color(不透明) 渐变到透明，用于把产品图左缘融入底色"""
    r = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, E(x), E(y), E(w), E(h))
    r.line.fill.background(); r.shadow.inherit = False
    spPr = r._element.find(P + 'spPr')
    for tag in ('solidFill', 'noFill', 'gradFill'):
        e = spPr.find(A + tag)
        if e is not None:
            spPr.remove(e)
    gf = etree.Element(A + 'gradFill'); gf.set('rotWithShape', '1'); gs = etree.SubElement(gf, A + 'gsLst')
    for pos, alpha in ((0, 100000), (100000, 0)):
        g = etree.SubElement(gs, A + 'gs'); g.set('pos', str(pos))
        c = etree.SubElement(g, A + 'srgbClr'); c.set('val', color); etree.SubElement(c, A + 'alpha').set('val', str(alpha))
    lin = etree.SubElement(gf, A + 'lin'); lin.set('ang', str(ang * 60000)); lin.set('scaled', '0')
    spPr.find(A + 'prstGeom').addnext(gf)
    return r


def swap_picture(slide, pic_shape, image_part):
    """把图片形状换成另一张已在包内的图片（如统一章节页/封面产品图）"""
    from pptx.opc.constants import RELATIONSHIP_TYPE as RT
    rid = slide.part.relate_to(image_part, RT.IMAGE)
    pic_shape._element.find('.//' + A + 'blip').set(RNS, rid)

# ---------------------------------------------------------------- 文字


def set_text_keep(sh, text):
    """只换文字、保留第一个 run 的格式"""
    p = sh.text_frame.paragraphs[0]; rs = p.runs
    rs[0].text = text
    for r in rs[1:]:
        r._r.getparent().remove(r._r)
    for extra in sh.text_frame.paragraphs[1:]:
        extra._p.getparent().remove(extra._p)


def paras_br(sh):
    """按 <a:br> 拆成多行"""
    out = []
    for p in sh.text_frame.paragraphs:
        cur = ''
        for e in p._p:
            n = etree.QName(e).localname
            if n == 'r':
                cur += e.find(A + 't').text or ''
            elif n == 'br':
                out.append(cur); cur = ''
        if cur.strip():
            out.append(cur)
    return out


def bullets_of(sh, strip='•▪ '):
    return [p.text.lstrip(strip).strip() for p in sh.text_frame.paragraphs if p.text.strip()]

# ---------------------------------------------------------------- 质检


def _walk_text(sh, out):
    if sh.shape_type == 6:
        for c in sh.shapes:
            _walk_text(c, out)
    elif getattr(sh, 'has_table', False) and sh.has_table:
        out.extend(c.text_frame.text for r in sh.table.rows for c in r.cells)
    elif sh.has_text_frame:
        out.append(sh.text_frame.text)


def slide_tokens(path, i):
    s = Presentation(path).slides[i - 1]; out = []
    for sh in s.shapes:
        _walk_text(sh, out)
    txt = ' '.join(out).replace('\x0b', ' ')
    return collections.Counter(re.findall(r"[\u2e80-\u9fff]|[A-Za-z0-9&®’%\.\-/+–→()“”,;:]+", txt))


def text_diff(before, after, slides=None):
    """逐页词频对比：返回 [(页, 缺失, 新增)]；'内容不能少' 的硬校验"""
    n = len(Presentation(after).slides); bad = []
    for i in (slides or range(1, n + 1)):
        o, m = slide_tokens(before, i), slide_tokens(after, i)
        if o != m:
            bad.append((i, dict(o - m), dict(m - o)))
    return bad


def font_census(path):
    z = zipfile.ZipFile(path); c = collections.Counter()
    for n in z.namelist():
        if n.startswith('ppt/slides/slide') and n.endswith('.xml'):
            c.update(re.findall(r'<a:latin typeface="([^"]+)"', z.read(n).decode('utf8')))
    return c


def drop_unused_embedded_fonts(path, keep_faces):
    """删除不在 keep_faces 中的嵌入字体（PowerPoint 另存时常嵌入 20MB 中文字体）"""
    import shutil, os
    zin = zipfile.ZipFile(path)
    pres = zin.read('ppt/presentation.xml').decode('utf8')
    rels = zin.read('ppt/_rels/presentation.xml.rels').decode('utf8')
    drop_ids = []

    def strip(m):
        blk = m.group(0); face = re.search(r'typeface="([^"]+)"', blk).group(1)
        if face not in keep_faces:
            drop_ids.extend(re.findall(r'r:id="([^"]+)"', blk)); return ''
        return blk
    pres2 = re.sub(r'<p:embeddedFont>.*?</p:embeddedFont>', strip, pres, flags=re.S)
    targets = set()
    for rid in set(drop_ids):
        m = re.search(rf'<Relationship[^>]*Id="{rid}"[^>]*/>', rels)
        if m:
            targets.add('ppt/' + re.search(r'Target="([^"]+)"', m.group(0)).group(1))
            rels = rels.replace(m.group(0), '')
    tmp = path + '.tmp'
    with zipfile.ZipFile(tmp, 'w', zipfile.ZIP_DEFLATED) as zo:
        for it in zin.infolist():
            if it.filename in targets:
                continue
            data = zin.read(it.filename)
            if it.filename == 'ppt/presentation.xml':
                data = pres2.encode('utf8')
            elif it.filename == 'ppt/_rels/presentation.xml.rels':
                data = rels.encode('utf8')
            zo.writestr(it, data)
    zin.close(); shutil.move(tmp, path)
    return sorted(targets), os.path.getsize(path)
