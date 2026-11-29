/* 安畅风格 PPT 骨架（pptxgenjs）— 黑灰 + 红 C00000，禁蓝；深浅"三明治"（深色封面/结尾 + 浅色内容页）
 * 用法：NODE_PATH=$(npm root -g) node this.js
 * 已在 Lilly AIOps 调研 deck（12页，含架构图/对比表/状态流/时间轴）验证通过视觉QA。
 * 中文字体统一 Microsoft YaHei；坐标单位英寸，LAYOUT_WIDE = 13.33 x 7.5。
 */
const pptxgen = require("pptxgenjs");

// ---- 安畅调色板（色值事实源见 brand-doc-kit/brand_profiles，勿在别处另造）----
const C = {
  dark: "1A1A1A", ink: "222222", gray: "666666", lgray: "999999",
  line: "D9D9D9", white: "FFFFFF", bg: "FAFAF8",
  red: "C00000", redBg: "FDF0F0", grayBg: "F2F2F2",
  green: "1B5E20", greenBg: "E8F5E9", amber: "7A5C00", amberBg: "FFF8E1",
};
const F = "Microsoft YaHei";

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE";
pres.author = "Anchnet 安畅";
const H = 7.5;

// ---- 通用组件 ----
// 内容页标题条：黑底白字页码块 + 大标题 + 页脚（不加标题下划线——AI 味红线）
function titleBar(s, num, title, footer) {
  s.addText(num, { x: 0.45, y: 0.32, w: 0.55, h: 0.55, fontFace: F, fontSize: 22, bold: true, color: C.white, fill: { color: C.dark }, align: "center", valign: "middle", margin: 0 });
  s.addText(title, { x: 1.15, y: 0.30, w: 11.6, h: 0.6, fontFace: F, fontSize: 24, bold: true, color: C.dark, valign: "middle", margin: 0 });
  s.addText(footer, { x: 0.45, y: 7.08, w: 9, h: 0.3, fontFace: F, fontSize: 9, color: C.lgray, margin: 0 });
}
// 卡片：白底细边框；accent 给左侧 0.07" 竖色条（红=重点，黑=普通）
function card(s, x, y, w, h, opt = {}) {
  s.addShape(pres.shapes.RECTANGLE, { x, y, w, h, fill: { color: opt.fill || C.white }, line: { color: opt.line || C.line, width: opt.lw || 1 } });
  if (opt.accent) s.addShape(pres.shapes.RECTANGLE, { x, y, w: 0.07, h, fill: { color: opt.accent }, line: { color: opt.accent, width: 0 } });
}
// 横向流程箭头（灰色，w≈0.3-0.4）
function arrow(s, x, y, w) {
  s.addShape(pres.shapes.RIGHT_ARROW, { x, y, w, h: 0.28, fill: { color: C.gray }, line: { color: C.gray, width: 0 } });
}
// 富文本块（runs = [{text, options:{bold,breakLine,color,fontSize}}, ...]）
function boxT(s, x, y, w, h, runs, opt = {}) {
  s.addText(runs, { x, y, w, h, fontFace: F, fontSize: opt.fs || 11, color: opt.color || C.ink, align: opt.align || "left", valign: opt.valign || "top", bold: !!opt.bold, margin: opt.margin ?? 4, lineSpacingMultiple: opt.lsm || 1.12 });
}
// 表头/单元格工厂（表：黑底白字表头 + 白底细线；推荐行 fill redBg、结论红字加粗）
const hdr = (t) => ({ text: t, options: { bold: true, color: C.white, fill: { color: C.dark }, fontSize: 12, valign: "middle" } });
const cell = (t, o = {}) => ({ text: t, options: Object.assign({ fontSize: 10.5, valign: "middle", color: C.ink }, o) });

// ---- 深色封面模式：全深底 + 左侧 0.35" 通高红条 + 白大标题(40pt+) + 灰副题 + 分隔细线 + 元信息 ----
// ---- 深色结尾模式：同封面骨架，内容换成待确认清单（深灰卡片行 + 红色"?"引导符）----

// 示例：浅色内容页
{
  const s = pres.addSlide(); s.background = { color: C.bg };
  titleBar(s, "01", "页面标题", "项目名 · 日期");
  card(s, 0.45, 1.3, 6.0, 2.0, { accent: C.red });
  boxT(s, 0.7, 1.45, 5.6, 1.7, [
    { text: "要点标题", options: { bold: true, fontSize: 13, color: C.dark, breakLine: true } },
    { text: "说明文字", options: { fontSize: 10.5, color: C.gray } },
  ]);
}

pres.writeFile({ fileName: "deck.pptx" }).then(f => console.log("WROTE:", f));

/* 版式约定（本项目验证过的节奏）：
 * - 内容页元素起点 y≈1.3（标题条下方），页脚 y=7.08，正文区高约 5.6"
 * - 三列卡片：x=0.45+i*4.28, w=4.0；两列 2x2 网格：w=6.08, 列距 6.35
 * - 对比表 rowH 0.52-0.62，colW 之和必须等于表 w（12.43 满幅）
 * - 状态符号 ✅(green) ⚠(amber) ❌(red) 直接进单元格文字，颜色随符号
 * - 架构图用 card+arrow+LINE(endArrowType:'triangle')；斜线必须正 h + flipV，禁负尺寸
 * - 行高亮 fill 必须在 addTable 调用前设置（调用时即序列化）
 */
