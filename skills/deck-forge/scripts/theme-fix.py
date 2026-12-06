#!/usr/bin/env python3
"""theme-fix.py — 文件级改写 pptx 主题色，落实禁蓝与品牌 5 色
用法: python3 theme-fix.py deck.pptx
改写 ppt/theme/theme1.xml 的 dk1/lt1/dk2/lt2/accent1-6，并扫掉残留蓝色 srgbClr。"""
import sys, re, zipfile, shutil, os, tempfile

MAP = {
    'dk1': '1A1A1A', 'lt1': 'F7F4EF', 'dk2': '4A4A4A', 'lt2': 'D6D0C4',
    'accent1': 'C00000', 'accent2': '4A4A4A', 'accent3': 'D6D0C4',
    'accent4': '14614E', 'accent5': '1A1A1A', 'accent6': 'C00000',
}

def is_blue(hexv):
    try:
        n = int(hexv, 16)
    except Exception:
        return False
    r, g, b = n >> 16 & 255, n >> 8 & 255, n & 255
    return b > r + 24 and b > g + 24

def fix(theme: str) -> str:
    for k, v in MAP.items():
        pat = re.compile(r'(<a:%s>)(.*?)(</a:%s>)' % (k, k), re.S)
        theme = pat.sub(lambda m, v=v, k=k: '<a:%s><a:srgbClr val="%s"/></a:%s>' % (k, v, k), theme)
    # 残留蓝色换成 ink2，避免任何版式切换时冒蓝
    def sub_clr(m):
        v = m.group(1)
        return '<a:srgbClr val="4A4A4A"/>' if is_blue(v) else m.group(0)
    theme = re.sub(r'<a:srgbClr val="([0-9A-Fa-f]{6})"/>', sub_clr, theme)
    return theme

def main(p):
    if not os.path.exists(p):
        print('[theme] 文件不存在: ' + p); return 1
    tmp = p + '.tmp'
    hit = 0
    with zipfile.ZipFile(p) as zin, zipfile.ZipFile(tmp, 'w', zipfile.ZIP_DEFLATED) as zout:
        for it in zin.infolist():
            data = zin.read(it.filename)
            if it.filename.startswith('ppt/theme/') and it.filename.endswith('.xml'):
                s = data.decode('utf-8')
                s2 = fix(s)
                if s2 != s:
                    hit += 1
                data = s2.encode('utf-8')
            zout.writestr(it, data)
    shutil.move(tmp, p)
    print('[theme] OK %s  改写 %d 个主题文件' % (p, hit))
    return 0

if __name__ == '__main__':
    if len(sys.argv) < 2:
        print('用法: theme-fix.py deck.pptx'); sys.exit(2)
    sys.exit(main(sys.argv[1]))
