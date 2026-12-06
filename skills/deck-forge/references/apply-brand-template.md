# 套用客户品牌模板到已有 deck

适用：客户另给一份模板 pptx（品牌主题 + 母版 + 版式），要求把现有内容稿「按这个模板更新上来」。
与「统一视觉到安畅体系」不同：这里要换的是**主题 + 页面尺寸**，属于少数允许重建文件的场景。

## 步骤

1. **只读摸清模板**（模板文件一个字节都不改）
   - 主题：`unzip -p 模板.pptx ppt/theme/theme1.xml`，记 `a:clrScheme`（name / dk1 / dk2 / accent*）与 `a:fontScheme`（majorFont / minorFont）。
   - 尺寸与版式：python-pptx 读 `prs.slide_width/height`、`slide_masters`、每个 `slide_layouts` 的名称与占位符 index，落盘成版式清单，后面做「源稿页 → 版式」映射用。
   - 下载来的模板文件名常带 `; filename*=UTF-8''` 后缀，用 Python `os.rename` 改名；在 shell 里拼这种含 `;` `'` 的文件名会报 `unexpected EOF while looking for matching \`''`。
2. **摸清源稿**：逐页 dump 每个 shape 的 类型 / name / pos / 文本。输出重定向到 `dump.txt` 再 `read_file` 分页看——单次打印会被截断，后半页内容看不到。
3. **清审阅残留**：源稿普遍带内部批注形状——审阅者人名、`@anchnet` 指派说明、`定稿`／`待更改` 状态标签、整段 review 意见。按关键词 + 「文本>15 字且含数字序号」判定删除，输出「页码 + 文本」删除清单供人工确认，别静默删。
4. **换主题（文件层）**：把模板的 `ppt/theme/themeN.xml` 字节写入源稿对应 theme part。只改 `typeface` 或个别 `srgbClr` 不够——`clrScheme` 与 `fontScheme` 的**名字与槽位**必须整体替换，否则客户在 PowerPoint 里换版式又回默认主题。
5. **换尺寸**：按 `模板宽 / 源稿宽` 求比例（高度同比例），对所有 shape 的 `left/top/width/height` 与 `run.font.size` 等比缩放。16:9 的 13.33in → 12.6in 约 0.945。写完回读断言：页数不变、无 shape 越界、run 计数与原文一致。
6. **渲染 + 逐页看**：`soffice --headless` 转 PDF → `pdftoppm -r 110 -png` → 每 4 页拼一张 900px 宽联系表 PNG 喂 `vision_analyze`。逐页只查四点：文字溢出/裁切、元素错位重叠、蓝色残留、页眉页脚页码是否在位。

## 坑

- 主题替换**修不了位图图标**。产品 logo / 图标是 `ppt/media/*.png`，换完主题仍是原来的蓝、绿、紫。要么单独单色化（阈值见 `restyle-existing-deck.md` 的图片层），要么在交付说明里明写「图标仍是原彩色，是否需要灰度版」。**不要声称已统一配色**，客户一眼能看出图标没变。
- 页码 / 日期 / 页脚是占位符字段：不显式插入 `<p:sldNum>` 的页面页码位就是空的。要么批量补，要么列为待办交付说明。
- 重建文件后必做哨兵页检查（黑底封面 dark% >90%）。变纯白说明背景 `<p:bg>` 丢了，改走 `scripts/restyle_raw.py` 纯 XML 路径。
- python-pptx 脚本要**落盘成 .py 再执行**（`venv/bin/python3 script.py`），不要内联进沙箱一次性跑：脚本可重跑、可 diff、出错定位快，改一版渲染一次是常态。
- dump 时顺手修术语拼写（例如 `UaserAgent` → `UserAgent`），并把每处修进变更清单——客户会核对文字是否被改。

## 交付

pptx + 同名 PDF。汇报用一张表：主题注入、尺寸缩放（shape / run 计数）、删除批注数、术语修正；再单列「做不到 / 待确认」（位图图标颜色、页码、无字体嵌入）。
