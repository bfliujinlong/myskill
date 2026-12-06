# 复用第三方咨询版式库出 deck（Mck 类）

适用：用户点名某个版式库（`Mck-ppt-design-skill` 这类 MIT/Apache 的 python-pptx 版式集），要把现有内容稿重出一版「咨询感」deck。
与「套客户品牌模板」不同：目标是借它的**版式编排**（执行摘要 / 殿堂架构 / 红绿灯 / 带责任人行动计划 / 时间轴 / 漏斗 / 记分卡），不是借它的配色。

## 为什么不装成 skill、也不改源码
- 装进 skills/ 会按**目录名**索引并抢走 PPT 触发词——多个 PPT 类 skill 并存时模型会选错入口。
- 改源码让库无法更新，也污染第三方目录。
- 正路：`sys.path.insert(0, '<库根目录>')` 后 `import`，**运行时覆写模块级常量**；构建脚本落盘在项目目录（`build_<客户>.py`），库保持只读。

## 步骤

1. **摸 API**：`inspect.signature` 列方法签名与 item keys。要源码切片时别在沙箱里用 heredoc + `inspect.getsource`（常 exit 1）；改 `ast.parse` 遍历 `FunctionDef`，用 `node.lineno/end_lineno` 切片，落盘 `.txt` 再 `read_file` 分页看。
2. **找覆写点**：`grep -n '^[A-Z_]\+ *=' <pkg>/*.py` 列全部模块级常量（颜色、字体、强调色对）。**常量分散在多个模块时，对每个模块分别 `setattr`**（例如 `mck_ppt.engine` 与 `mck_ppt.core` 都要改）——只改 import 进来的那一个，另一个模块内部引用仍是原值，成品里就会冒出原生蓝。
3. **覆写品牌色**：NAVY/BLACK→`1A1A1A`、DARK_GRAY→`4A4A4A`、MED_GRAY→`8A8578`、LINE_GRAY→`D6D0C4`、BG_GRAY→`E8E3D8`，ACCENT_BLUE/GREEN/ORANGE/RED **全部**→`C00000`（禁蓝硬约束不留任何非品牌强调色，否则成品必带蓝绿），`ACCENT_PAIRS` 一并重写成 (C00000, F3E9E7)/(1A1A1A, …)，否则浅底配对色仍是浅蓝。
4. **字体**：FONT_BODY/FONT_HEADER/FONT_EA 全设 `Microsoft YaHei`；并且每个 run 的 `rPr` 都要补 `<a:ea>` 与 `<a:cs>` 的 `typeface`——只设 `font.name` 只写 latin，中文在客户机上仍回退到别的字体、字宽变化导致长句重排。
5. **渲染**：`soffice --headless -env:UserInstallation=file:///tmp/lo_<tag> --convert-to pdf` → `pdfinfo` 核页数与画布 → `pdftoppm -r 110 -png` → 逐页统计蓝/暗/白占比。
6. **视觉复核**：每 4 页拼一张联系表喂 `vision_analyze`，只查文字溢出/裁切与元素重叠遮挡；颜色一律以像素统计为准（见坑）。

## 坑

- python-pptx 只有**新建** deck 安全。`Presentation(src).save(dst)` 会重写 layout/master 并给每个 `spPr` 注入 `<a:ln/>`，黑底封面塌成纯白。动笔前自查脚本里有没有 `Presentation(现有文件)`——本类路线属于新建，不触发该坑。
- `vision_analyze` 会把暗红/橙的抗锯齿边缘、深灰表格线读成蓝色，缩略图分辨率越低越容易。测得 0.000% 就不改稿，汇报时写「像素实测 0.000%，vision 判定为缩略图误判」；按 vision 的话去「修蓝」会白返工两轮。
- 多 run 段落要包成**段落数组**：`tx(..., [[('前缀', {'bold': True}), ('正文', {'color': INK2})]])`。漏一层括号会把 tuple 当作段落列表，渲染成丢字/乱序。
- 免费机 1GB 内存：soffice 单次峰值约 700MB，串行跑；每条命令带独立 `-env:UserInstallation`，残留 profile 会互相抢锁导致转换静默失败。
- 交付时必须说清这是**重建的新稿**而非原稿改色：原生可编辑（形状+文本框，非整页贴图）、页数/画布、蓝占比、字体。客户第一个问题永远是「能不能在 PowerPoint 里直接改」。

## 验收表

| 断言 | 判据 |
|---|---|
| 页数 / 画布 | `pdfinfo` Pages 与源稿一致；`959.98×540 pt` = 13.333×7.5 in |
| 无蓝 | 逐页蓝像素占比，阈值 `b>r+24 and b>g+24 and b>60`，全部 0.000% |
| 暗底保住 | 封面 / 章节页 dark% >95 |
| 内容页 | white% 85–93（米白正文页） |
| 原生可编辑 | 全部为 pptx 形状与文本框，无整页贴图 |
| 视觉 | vision 无溢出、无重叠、留白正常 |

## 咨询版式的取舍
六种经典页型里只用会落到客户决策的四种：执行摘要（机制是否运行）、殿堂式架构（谁负责什么）、红绿灯状态（哪些差距未闭）、带责任人与日期的行动计划。时间轴/漏斗超过一屏就不要，改成分组要点——页数控制在 20 页上下，每页一个断言句。
