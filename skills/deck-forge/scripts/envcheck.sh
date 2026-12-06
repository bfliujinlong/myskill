#!/usr/bin/env bash
# envcheck.sh — deck-forge 环境闸门，全 ✅ 才能开跑
set -u
ok(){ printf '  \033[32m✅\033[0m %s\n' "$1"; }
bad(){ printf '  \033[31m❌\033[0m %s\n' "$1"; FAIL=1; }
warn(){ printf '  \033[33m⚠️\033[0m %s\n' "$1"; }
FAIL=0

echo "== 1 运行时"
command -v node >/dev/null && ok "node $(node -v)" || bad "node 缺失"
[ -n "${NODE_PATH:-}" ] && ok "NODE_PATH=$NODE_PATH" || bad "NODE_PATH 未设置：export NODE_PATH=\$(npm root -g)"

node -e "const {createRequire}=require('node:module');const r=createRequire(process.cwd()+'/x.js');const P=r('pptxgenjs');const v=r('pptxgenjs/package.json'.replace('/package.json','')) && 1;console.log('  pptxgenjs ok') " >/dev/null 2>&1 \
  && ok "pptxgenjs 可加载" || bad "pptxgenjs 加载失败（检查 NODE_PATH / npm i -g pptxgenjs）"

node -e "const {createRequire}=require('node:module');const r=createRequire(process.cwd()+'/x.js');const m=r('pptxgenjs');new m();console.log('ctor ok')" >/dev/null 2>&1 \
  && ok "pptxgenjs 可实例化" || bad "pptxgenjs 实例化失败"

echo "== 2 字体"
fc-match "Noto Sans CJK SC" 2>/dev/null | grep -qi "NotoSansCJK" && ok "Noto Sans CJK SC" || warn "缺 Noto Sans CJK SC（降级用 Microsoft YaHei）"
fc-match "Noto Serif CJK SC" 2>/dev/null | grep -qi "NotoSerifCJK" && ok "Noto Serif CJK SC" || warn "缺 Noto Serif CJK SC（仅影响衬线标题）"

echo "== 3 转换链"
command -v soffice >/dev/null && ok "soffice $(soffice --version 2>/dev/null | head -1)" || warn "缺 soffice → 跳过 PDF 自检"
command -v pdftoppm >/dev/null && ok "pdftoppm" || warn "缺 pdftoppm → 用 soffice 转 png 降级"
command -v pdfinfo >/dev/null && ok "pdfinfo" || warn "缺 pdfinfo"

python3 -c "import PIL;from PIL import Image;print(PIL.__version__)" >/dev/null 2>&1 && ok "Pillow $(python3 -c 'import PIL;print(PIL.__version__)')" || warn "缺 Pillow → measure_text.py 不可用，仅靠估算公式"

echo "== 4 skill 资产"
D="$(cd "$(dirname "$0")/.." && pwd)"
for f in assets/tokens.json scripts/build-deck.mjs scripts/validate-deck.mjs scripts/theme-fix.py scripts/measure_text.py; do
  [ -f "$D/$f" ] && ok "$f" || bad "缺 $f"
done

if [ "$FAIL" = 1 ]; then echo "== 有硬性失败项，先修再跑"; exit 1; fi
echo "== 环境通过"
