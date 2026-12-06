#!/usr/bin/env python3
"""measure_text.py — 用 Pillow 实测文字宽度（英寸），校准 validate-deck 的估算公式
用法: python3 measure_text.py "标题文字" 28 ["第二行" 18 ...]
不依赖 soffice，纯字体度量。"""
import sys, subprocess, os
from PIL import ImageFont

FAM = os.environ.get('DECKFONT', 'Noto Sans CJK SC')

def font_path(fam=FAM):
    try:
        out = subprocess.run(['fc-match', '-f', '%{file}', fam], capture_output=True, text=True, timeout=10)
        p = out.stdout.strip()
        if p and os.path.exists(p):
            return p
    except Exception:
        pass
    for c in ('/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',
              '/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc'):
        if os.path.exists(c):
            return c
    return None

def width_in(text, pt, path):
    # 96 dpi 下 1pt = 96/72 px；宽度 px / 96 = 英寸
    px = max(8, int(round(pt * 96 / 72)))
    for idx in (0, 1, 2, 3, 4):
        try:
            f = ImageFont.truetype(path, px, index=idx)
            break
        except Exception as e:
            f = None
    if f is None:
        raise SystemExit('字体加载失败: ' + str(path))
    bx = f.getbbox(text)
    w = (bx[2] - bx[0]) if bx else 0
    return w / 96.0

path = font_path()
if not path:
    raise SystemExit('找不到字体 ' + FAM + '（export DECKFONT=其它字体）')
print('# font =', path)
args = sys.argv[1:]
if not args or len(args) % 2:
    raise SystemExit('用法: measure_text.py "文字" 28 ["文字" 18 ...]')
for i in range(0, len(args), 2):
    t, pt = args[i], float(args[i + 1])
    w = width_in(t, pt, path)
    # 与 validate-deck 相同的估算公式，便于比对
    def cw(ch):
        o = ord(ch)
        cjk = (0x3000 <= o <= 0x9fff) or (0xff00 <= o <= 0xffef)
        return (1.0 if cjk else 0.55) * pt / 72.0
    est = sum(cw(c) for c in t)
    diff = 0.0 if est == 0 else abs(w - est) / est * 100
    print('%-28s pt=%-5.1f 实测=%.3fin 估算=%.3fin 偏差=%5.1f%% %s' %
          (t[:28], pt, w, est, diff, 'OK' if diff < 3 else 'WARN>3%'))
