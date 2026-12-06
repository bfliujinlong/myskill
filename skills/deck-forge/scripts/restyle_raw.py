#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""restyle_raw.py — 纯 XML 字符串改写，把现成 pptx 的视觉统一到品牌体系。

用法:
    python3 restyle_raw.py <src.pptx> <dst.pptx>

为什么不用 python-pptx 重存: Presentation(src).save(dst) 会丢 <p:bg>（黑底封面
变纯白）、重写 layout/master、给每个 spPr 注入 <a:ln/>。本脚本只做 zip 层字符串
替换，包结构 / 元素顺序 / rels 完全不变。

只改样式属性: 颜色、字体、字号、阴影、渐变、圆角。不动文案、不挪坐标。
"""
import re
import sys
import zipfile

# ---------------------------------------------------------------- 映射表
EXPLICIT = {
    # 原稿强调蓝 / 橙 → 品牌暗红
    '005BFF': 'C00000', '00B0F0': 'C00000', '0659BD': 'C00000',
    '0958BA': 'C00000', 'ED7D31': 'C00000',
    # 深蓝 / 深绿 → 墨色
    '00518A': '1A1A1A', '1A3358': '1A1A1A', '183658': '1A1A1A',
    '4024A7': '1A1A1A', '2E7D32': '1A1A1A',
}

# 按 luma 分档（(上界, 目标)），末档兜底
LUMA_BANDS = [
    (70,  '1A1A1A'),
    (100, 'C00000'),
    (130, '4A4A4A'),
    (175, '5A5550'),
    (210, '8A8578'),
    (256, 'E8E3D8'),
]

FONT_TARGET = 'Microsoft YaHei'
FONT_SKIP = {'+mn-lt', '+mj-lt', '+mn-ea', '+mj-ea', '+mn-cs', '+mj-cs', FONT_TARGET}

SIZE_LADDER = [8.5, 9.5, 10.5, 12.0, 14.0, 18.0, 28.0]

SRGB = re.compile(r'(srgbClr\s+val=")([0-9A-Fa-f]{6})(")')
TYPEFACE = re.compile(r'(<a:typeface\b[^>]*?typeface=")([^"]*)(")')
SZ = re.compile(r'(\bsz=")(\d+)(")')
EFFECT = re.compile(r'<a:effectLst>.*?</a:effectLst>', re.S)
ROUNDRECT = re.compile(r'(<a:prstGeom\s+prst=")(roundRect|round2SameRect|round2DiagRect)(")')


def rgb(h):
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def luma(h):
    r, g, b = rgb(h)
    return 0.299 * r + 0.587 * g + 0.114 * b


def is_blue(h):
    r, g, b = rgb(h)
    return b > r + 24 and b > g + 24


def map_hex(h):
    """显式别名优先，其次蓝相按 luma 分档，非蓝原样返回。"""
    up = h.upper()
    if up in EXPLICIT:
        return EXPLICIT[up]
    if not is_blue(up):
        return h
    l = luma(up)
    for bound, target in LUMA_BANDS:
        if l < bound:
            return target
    return '8A8578'


def snap_size(hundredths):
    """sz 单位 1/100 pt，吸附到字阶梯；偏差 <0.15pt 保持原值避免噪声抖动。"""
    pt = int(hundredths) / 100.0
    best = min(SIZE_LADDER, key=lambda x: abs(x - pt))
    return best if abs(best - pt) < 0.6 else pt


def restyle_xml(text, stats, entry):
    def _color(m):
        old = m.group(2)
        new = map_hex(old)
        if new.upper() != old.upper():
            stats['color'] += 1
        return m.group(1) + new + m.group(3)

    text = SRGB.sub(_color, text)

    def _font(m):
        name = m.group(2)
        if not name or name in FONT_SKIP:
            return m.group(0)
        if name != FONT_TARGET:
            stats['font'] += 1
        return m.group(1) + FONT_TARGET + m.group(3)

    text = TYPEFACE.sub(_font, text)

    def _size(m):
        raw = m.group(2)
        snapped = snap_size(raw)
        new = str(int(round(snapped * 100)))
        if new != raw:
            stats['size'] += 1
        return m.group(1) + new + m.group(3)

    text = SZ.sub(_size, text)

    if '<a:effectLst>' in text:
        text, n = EFFECT.subn('<a:effectLst/>', text)
        stats['effect'] += n

    text, n = ROUNDRECT.subn(lambda m: m.group(1) + 'rect' + m.group(3), text)
    stats['geom'] += n
    return text


def should_touch(entry):
    """只改 ppt/ 下的 XML；media 是二进制，_rels 里没有样式属性。"""
    return entry.startswith('ppt/') and entry.endswith('.xml')


def main(src, dst):
    stats = {'color': 0, 'font': 0, 'size': 0, 'effect': 0, 'geom': 0, 'slots': 0}
    with zipfile.ZipFile(src) as zin:
        items = [(i, zin.read(i.filename)) for i in zin.infolist()]

    with zipfile.ZipFile(dst, 'w', zipfile.ZIP_DEFLATED) as zout:
        for info, data in items:
            if should_touch(info.filename):
                text = data.decode('utf-8')
                new = restyle_xml(text, stats, info.filename)
                if new != text:
                    stats['slots'] += 1
                data = new.encode('utf-8')
            # 保持原 entry 名与顺序，compress_type 用 DEFLATED
            zi = zipfile.ZipInfo(info.filename, date_time=info.date_time)
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.external_attr = info.external_attr
            zout.writestr(zi, data)

    print(f'DST {dst}')
    for k in ('color', 'font', 'size', 'effect', 'geom', 'slots'):
        print(f'  {k:6s} {stats[k]}')
    return 0


if __name__ == '__main__':
    if len(sys.argv) != 3:
        print(__doc__)
        sys.exit(2)
    sys.exit(main(sys.argv[1], sys.argv[2]))
