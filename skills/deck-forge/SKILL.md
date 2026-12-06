---
name: deck-forge
description: Use when 做高级感 PPT/deck. content.json → 可编辑 pptx + 自检。
---

# deck-forge：克制数值系统生成的可用 deck

## 何时用
用户说「做个 deck / 做份 PPT / 客户汇报 / 技术标 / 投标讲解 / QDE / 方案汇报 / 报价讲解」时。
**不适用**：要复杂架构图或矢量插画（本 skill 只支持几何形状 + 图片 + 原生图表）。

## 一句话原理
高级感来自**克制的数值系统**（字号阶、栅格、留白、强调色面积），不来自效果库和模板。
所以本 skill 不套模板，直接把版式规则写成 `assets/tokens.json`，所有断言由脚本执行，不靠感觉。

## 前置（一次性，每条命令都要先 export）
```bash
export PATH=/data/sysmove/home/.hermes/tools/node-26.12.1-linux-arm64/bin:$PATH
export NODE_PATH=$(npm root -g)     # ESM 下 import 不到全局包，脚本用 createRequire
bash ~/.hermes/skills/deck-forge/scripts/envcheck.sh
```
envcheck 必须全 ✅ 或给出明确降级路径（详见 references/design-system.md 的「降级链」）。

## 三步流水线
```bash
S=~/.hermes/skills/deck-forge
# 1 写 content.json（这步是唯一需要动脑的，见 references/anti-patterns.md）
node $S/scripts/validate-deck.mjs mycontent.json      # 闸门，必须 exit 0
# 2 生成原生可编辑 pptx
node $S/scripts/build-deck.mjs mycontent.json out/deck.pptx
# 3 文件级改主题色（禁蓝必须落到 theme1.xml，否则 Office 换版式又冒蓝）
python3 $S/scripts/theme-fix.py out/deck.pptx
# 4 转 PDF 逐页自看
soffice --headless --norestore -env:UserInstallation=file:///tmp/lo_$$ \
  --convert-to pdf --outdir out out/deck.pptx
pdftoppm -r 110 -png out/deck.pdf out/p && ls out/p-*.png
```
然后用 `vision_analyze` 逐页看 PNG：有没有溢出、行首标点、图被拉伸、强调色过量。有问题改 content.json 重跑，**不要手改 pptx**。

## content.json 契约
```json
{
  "meta": {"accent": "#C00000", "title": "…", "author": "…"},
  "slides": [
    {"layout": "cover",   "kicker": "", "title": "≤26 字", "subtitle": "", "meta": ""},
    {"layout": "section", "num": "01", "title": "≤26 字", "desc": ""},
    {"layout": "bullets", "title": "≤18 字断言句", "note": "页脚小字", "bullets": ["≤22 字", "…≤4 条"]},
    {"layout": "chart",   "title": "≤18 字", "note": "", "chart": {"dir": "col|bar", "categories": ["≤8"], "series": [{"name": "", "values": []}]}},
    {"layout": "table",   "title": "≤18 字", "note": "", "table": {"head": ["≤5 列"], "rows": [["≤18 字"]]}}
  ]
}
```
`meta.accent` 必须显式写，且只能是 `#C00000` 或 `#14614E`（禁蓝硬约束）。

## 闸门做了什么（validate-deck.mjs）
- G0 schema：版式白名单、页数 ≤12、cover 恰好 1 页、图表系列/类别数对齐、表格行列对齐
- G1a 色板：扫描全文所有 `#RRGGBB`，`b > r+24 且 b > g+24` 判蓝；另拦 Office 蓝黑名单
- G1b 字数：标题 18 / 封面 26 / 要点 22×4 / 单元格 18；含 emoji 或符号图标直接 FAIL
- G2 几何：用「CJK 1.0 宽、西文 0.55 宽 × pt/72」估算文字宽度，超内容区或要点估行 >2 即 FAIL
  （这是估算，不是像素级；像素级交给最后一步 vision 看 PNG）

## 断言（交付前必须逐条为真）
| 断言 | 命令 |
|---|---|
| 闸门过 | `node validate-deck.mjs x.json; echo $?` → 0 |
| 页数对 | `unzip -l x.pptx \| grep -c 'slides/slide[0-9]\+\.xml'` |
| 无蓝 | `unzip -p x.pptx ppt/theme/theme1.xml \| grep -qi C00000 && ! grep -qi 4472C4` |
| PDF 页数对 | `pdfinfo x.pdf \| grep Pages` |
| 逐页无溢出 | vision 看 `p-N.png` |

## 坑
- 读 pptxgenjs 的版本/许可**不要** `require('pptxgenjs/package.json')`——它的 `exports` 不含 `./package.json` 子路径，直接报 `ERR_PACKAGE_PATH_NOT_EXPORTED`。用 `createRequire(import.meta.url).resolve('pptxgenjs')` 拿到 dist 入口再上溯读 package.json。
- `pptx.writeFile()` 返回 Promise。脚本必须 `.then/.catch` 落盘后自然退出；若 build 提前抛错，后面 soffice 报的 `source file could not be loaded` 是「文件根本没生成」，不是 LibreOffice 出问题——先看 build 的 exit code 和 `ls -l` 文件大小。
- `theme-fix.py` 改完必须断言 `unzip -p x.pptx ppt/theme/theme1.xml | grep -qi C00000`。只把 accent 写进 content.json 而不落到 theme1.xml，客户在 PowerPoint 里换版式就会冒回默认蓝。
- 逐页自检固定看四点：文字溢出/截断、行首标点、任何蓝色、字阶层级与留白。发现问题改 content.json 重跑，**绝不手改 pptx**——手改的修正下一份 deck 不会继承。
- `vision_analyze` 会把暗红/橙的抗锯齿边缘、深灰表格线读成蓝色。判「有没有蓝」以像素统计为准（`b>r+24 and b>g+24 and b>60` 的占比），vision 只用来查溢出与重叠；否则会为不存在的蓝白返工两轮。
- python-pptx 只在**新建** deck 时安全：`Presentation(现有.pptx).save()` 会重写 layout/master 并给每个 `spPr` 注入 `<a:ln/>`，黑底封面塌成纯白。写脚本前自查有没有 `Presentation(现有文件)`。

## 改客户现成 deck（不是从 content.json 生成）

用户丢来一份已有 pptx 说「照模板更新一下」时，**不要走上面的 build 流水线，更不要 `Presentation(src).save(dst)` 重存**——python-pptx 空操作重存就会把黑底封面渲染成纯白。走纯 XML 字符串改写：

```bash
python3 $S/scripts/restyle_raw.py src.pptx out/restyled.pptx
```

红线：**只改样式属性，不动文案、不挪坐标**。
色值映射表、禁蓝三层收敛顺序、哨兵页验证、验收阈值、图片层双阈值全部见 `references/restyle-existing-deck.md`。
字体规则与新建 deck 相反：改客户 deck 一律统一到 `Microsoft YaHei`（latin/ea/cs 三处齐改）。

### 两种子场景，路线不同（先判再动手）

| 场景 | 判据 | 路线 |
|---|---|---|
| 只把视觉统一到安畅体系，文案坐标不动 | 客户只嫌配色/字体 | `scripts/restyle_raw.py` 纯 XML 改写，**绝不重存** |
| 套用客户品牌模板 | 客户另给了一份模板 pptx，要求「按这个模板更新上来」 | 允许重建：注入模板 theme XML + 全量等比缩放到模板尺寸 |
| 用第三方咨询版式库重出 | 用户点名某个版式库，或要更「咨询感」的版式编排 | 允许新建：复用库源码运行时覆写颜色/字体常量，见 `references/layout-library-reuse.md` |

套模板的完整步骤（theme/fontScheme 注入、等比缩放、审阅批注残留清理、渲染逐页核查）与两个「换主题换不掉」的坑（位图图标颜色、页码字段）见 `references/apply-brand-template.md`。
重建文件后必跑哨兵页检查：黑底封面 dark% 应 >90%，若变纯白说明 `<p:bg>` 丢了，退回纯 XML 路径。

## 已知做不到（写进交付说明，别承诺）
- 不嵌字体。**新建 deck** 用 Noto Sans/Serif CJK SC（交付附 fonts/ 与 OFL 许可）；**改客户现成 deck** 统一到 `Microsoft YaHei`——客户机器只保证雅黑，Noto 在客户侧回退会让字宽变化、长句重排、版式走形。
- 无像素级审美判定，靠最后一步人/vision 看 PNG。
- 不支持复杂架构图、矢量插画、渐变质感图。要架构图先出 SVG/PNG 再当图片放进来（图片占内容区 55–65%，等比裁切）。
- 免费机 1GB 内存，不要批量并发跑 Chromium；soffice 单次峰值约 700MB，串行即可。
- LibreOffice 转 PDF 报 `failed to launch javaldx` 是无害告警；报 `source file could not be loaded` 才是真错（多半是 pptx 路径/权限或未生成完）。

## 参考
- references/design-system.md — 全部数值、字号阶、栅格、留白、降级链
- references/anti-patterns.md — 什么写法会一眼 AI 味，以及改法
- references/restyle-existing-deck.md — 改造客户现成 pptx：禁蓝三层收敛、映射表、哨兵页验证
- references/apply-brand-template.md — 套客户品牌模板：换主题 + 换尺寸 + 清批注残留 + 逐页渲染核查
- references/layout-library-reuse.md — 复用第三方咨询版式库（Mck 类）新建 deck：常量覆写点、禁蓝收敛、验收表
- scripts/restyle_raw.py — 纯 XML 字符串改写器（不重存，保住背景与版式）
- assets/tokens.json — 唯一数值源，脚本和文档都读它，改这里才生效

## 吸收自「客户汇报 PPT 六道工序」的资产（外源 skill 拆解）
- templates/brands/ — 品牌卡：bose.md 已实测可用、bose_text_metrics.json 是 Bose Text 真实字宽表（省掉猜字宽返工）；anchnet.md / aliyun.md 是空壳，用前先填
- scripts/deck_kit.py — 版式工具集，复用 `best_size` / `restyle_table` / `unify_margins`；**四道交付闸门**见下
- scripts/pptx2html.py + scripts/html_shell.py — PPTX → 单文件 HTML（键盘/滑动翻页），发客户免装 Office
- scripts/font_calib.py — 字体字宽标定，换字体前跑一次
- references/six-steps-prompts.md — 六道工序的分步 prompt（选题→取材→编排→成稿→去 AI 味→交付）
- references/six-steps-layout_patterns.md — 六道工序对应的版式模式

## 交付前必跑的四道闸门
1. `text_diff(before, after)` — 改稿前后文字差异。**防「为了放得下偷偷删字」**，非空就要逐条解释
2. `font_census(path)` — 字体普查，交付前确认只剩约定字体（改客户稿统一 Microsoft YaHei）
3. `drop_unused_embedded_fonts(path, keep_faces)` — 干掉 PowerPoint 塞进来的无用嵌入字体（常见 20MB 级膨胀）
4. `best_size(items, width_in, max_h_in)` — 同组文字取最大可行字号，别手调
闸门 1–3 在改现成稿时尤其关键；改稿仍走纯 zip/XML 改写，**不要为了跑闸门用 python-pptx 重存**（黑底封面会变白）。

## 外源补充：Amazon Quick 产出的通用版（references/quick/）
- `references/quick/prompt-library.md` — **完整可用**：七段式可粘提示词（需求界定/故事线/按模板生产/排版救溢/去AI味/QA闸门/单文件HTML导出），每段带输入、硬约束、输出格式
- `references/quick/hermes-skill.md` — 仅写到 Step 3 即被截断，**当草稿看**，正式流程以本 SKILL.md 为准
- `references/quick/universal-skill.md` — 角色权限表 + 溢出错处理决策树完整，但 Workflow 段截断；决策树可直接抄进对外规范
- references/quick/ — 三件外源通用版：hermes-skill-en.md（8 步可执行版）、universal-skill-en.md（无 frontmatter，可直接塞进 Claude/ChatGPT/Gemini 系统提示）、prompt-library-en.md（A–G 七段可粘贴 prompt，英文，待译中文）
