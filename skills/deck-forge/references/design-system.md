# 设计系统（数值唯一源 = assets/tokens.json）

## 画布与栅格
- 16:9，13.333 × 7.5 in（pptxgenjs `defineLayout` 自定义 `BRAND_WIDE`，不用默认 10×5.63）
- 边距：上 0.90 / 下 0.55 / 左右 0.90 in；内容区宽 11.533 in
- 12 列，gutter 0.16 in；垂直基线 0.125 in，所有 y 落在基线上

## 字号阶（只有 6 级，不许临时加）
| 级 | pt | 行高 | 用在哪 |
|---|---|---|---|
| h1 | 44 | 1.15 | 封面主标题、章节标题 |
| h2 | 28 | 1.20 | 内页断言式标题 |
| lead | 18 | 1.40 | 要点正文、封面副标题 |
| body | 14 | 1.40 | 表格、图表标签 |
| caption | 10.5 | 1.30 | 页脚注释、图例 |
| meta | 8.5 | 1.20 | 页码、角标 |

字号对比 ≥1.5 倍才分级；同时出现 3 种以上字号视为无层级。

## 颜色（5 个，不许加第 6 个）
| 角色 | 值 | 用法 |
|---|---|---|
| ink | #1A1A1A | 标题、正文 |
| ink2 | #4A4A4A | 注释、页码、次级信息 |
| line | #D6D0C4 | 表格边框、极细分隔 |
| bg | #F7F4EF | 页面底色（米白，不用纯白） |
| accent | #C00000 或 #14614E | 二选一，全稿只用一个 |

硬规则：
- 强调色面积 ≤5% 单页，每页 ≤2 处；两处以上就不是强调，是装饰
- 判蓝公式：`b > r+24 && b > g+24` 即蓝，一律 FAIL
- 一稿只用一种强调色，双强调色视为失控

## 留白与密度
- 留白 ≥40%（内容区实际占用不超过 60%）
- 每页形状 ≤6 个；正文行 ≤9 行；要点 ≤4 条 × ≤22 字
- 表格 ≤5 列 × ≤7 行，单元格 ≤18 字；图表 ≤3 系列 × ≤8 类别

## 图片
- 等比裁切，绝不拉伸；占内容区 55–65%
- 单页最多 1 张主图；图片主色不得是蓝（validate 只查 json 里的色值，图片要靠人看）

## 主题色落地（关键）
pptxgenjs 写的 `theme1.xml` 里 clrScheme 仍是 Office 默认，客户在 PowerPoint 里一换版式就会冒蓝。
所以必须跑 `theme-fix.py`，把 dk1/lt1/dk2/lt2/accent1–6 全部改写为上面 5 色，验收用：
```bash
unzip -p deck.pptx ppt/theme/theme1.xml | grep -o '<a:accent1>.\{0,80\}'
```

## 降级链（工具缺失时）
| 缺什么 | 降级 |
|---|---|
| soffice | 跳过 PDF，只交 pptx；自检改为让用户开 PowerPoint 看一眼 |
| pdftoppm | 用 `python3 -c` + PIL 打不开 PDF，改 `soffice --convert-to png` 单页串行 |
| Noto CJK | 改 `font.family` 为 `Microsoft YaHei`（客户 Windows 一定有），但字阶不变 |
| Pillow | 跳过 measure_text.py，只信 validate-deck 的估算公式，风险自负 |
| pptxgenjs 加载失败 | 99% 是忘了 `export NODE_PATH=$(npm root -g)` |
