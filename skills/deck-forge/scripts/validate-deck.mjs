#!/usr/bin/env node
/* validate-deck.mjs — 生成前的硬闸门：schema / 字数 / 几何 / 色板 / 禁用项
 * 用法: node scripts/validate-deck.mjs <content.json> [--json]
 * 退出码: 0 全过；1 有 FAIL
 */
import fs from 'node:fs';

const ROOT = new URL('..', import.meta.url).pathname;
const T = JSON.parse(fs.readFileSync(ROOT + 'assets/tokens.json', 'utf8'));
const R = T.rules;
const asJson = process.argv.includes('--json');
const src = process.argv[2];
if (!src) { console.error('用法: node validate-deck.mjs <content.json>'); process.exit(2); }
const C = JSON.parse(fs.readFileSync(src, 'utf8'));

const fails = [], warns = [];
const fail = (gate, msg, page) => fails.push({ gate, msg, page: page || null });
const warn = (gate, msg, page) => warns.push({ gate, msg, page: page || null });

const CJK = /[\u3000-\u9fff\uff00-\uffef]/;
const EMOJI = /[\u{1F300}-\u{1FAFF}\u{2600}-\u{27BF}\u{FE0F}]/u;
const isBlue = h => {
  const m = /^#?([0-9a-f]{6})$/i.exec(String(h || ''));
  if (!m) return false;
  const n = parseInt(m[1], 16), r = n >> 16 & 255, g = n >> 8 & 255, b = n & 255;
  return b > r + 24 && b > g + 24;
};
const BANNED_HEX = ['4472C4','2F5496','1F4E79','5B9BD5','8FAADC','B4C7E7','D9E2F3','0563C1','00B0F0','0F6CBD','0070C0'];
const charW = (ch, size) => (CJK.test(ch) ? 1 : 0.55) * size / 72;      // 英寸
const strW = (s, size) => [...String(s)].reduce((a, ch) => a + charW(ch, size), 0);

// ---- G0 schema ----
const layouts = new Set(['cover', 'section', 'bullets', 'chart', 'table', 'summary', 'arch', 'rag']);
if (!Array.isArray(C.slides) || !C.slides.length) fail('G0', 'content.slides 为空');
if (C.slides.length > R.maxPages) fail('G0', '页数 ' + C.slides.length + ' 超过上限 ' + R.maxPages);
if (!C.meta || !C.meta.accent) fail('G0', 'meta.accent 缺失（必须显式声明强调色）');
if (C.meta && C.meta.accent && !T.accentAllowed.includes(String(C.meta.accent).toUpperCase()))
  fail('G1a', '强调色 ' + C.meta.accent + ' 不在白名单 ' + T.accentAllowed.join('/'));
if (C.slides.filter(s => s.layout === 'cover').length !== 1) warn('G0', '封面应恰好 1 页');

const CW = T.canvas.w - 2 * T.margin.x;

C.slides.forEach((s, i) => {
  const p = i + 1;
  if (!layouts.has(s.layout)) fail('G0', '未知版式 ' + s.layout, p);
  const all = JSON.stringify(s);
  if (EMOJI.test(all)) fail('G1b', '含 emoji/符号图标（禁用）', p);
  for (const h of BANNED_HEX) if (new RegExp('#' + h, 'i').test(all)) fail('G1a', '含 Office 蓝 ' + h, p);

  if (s.layout === 'cover') {
    if (!s.title) fail('G0', '封面缺标题', p);
    else if ([...s.title].length > R.coverMaxChars) fail('G1b', '封面标题 ' + [...s.title].length + ' 字 > ' + R.coverMaxChars, p);
    if (s.title && strW(s.title, T.scale[0].size) > CW) fail('G2', '封面标题估算宽度超内容区（会折行溢出）', p);
    return;
  }
  if (s.layout === 'section') {
    if (!s.title) fail('G0', '章节页缺标题', p);
    if (s.title && [...s.title].length > R.coverMaxChars) fail('G1b', '章节标题过长', p);
    return;
  }
  if (!s.title) fail('G0', '缺断言式标题', p);
  else if ([...s.title].length > R.claimMaxChars) fail('G1b', '标题 ' + [...s.title].length + ' 字 > ' + R.claimMaxChars + '（断言句要短）', p);
  if (s.title && strW(s.title, T.scale[1].size) > CW) fail('G2', '标题估算宽度超内容区', p);

  if (s.layout === 'bullets') {
    const b = s.bullets || [];
    if (!b.length) fail('G0', '要点页缺 bullets', p);
    if (b.length > R.bulletMax) fail('G1b', '要点 ' + b.length + ' 条 > ' + R.bulletMax, p);
    b.forEach((t, k) => {
      const n = [...String(t)].length;
      if (n > R.bulletChars) fail('G1b', '第 ' + (k + 1) + ' 条要点 ' + n + ' 字 > ' + R.bulletChars, p);
      const lines = Math.ceil(strW(t, T.scale[2].size) / CW);
      if (lines > 2) fail('G2', '第 ' + (k + 1) + ' 条要点估算占 ' + lines + ' 行（>2 行视为溢出风险）', p);
    });
    if (b.length > R.bodyMaxLines) fail('G1b', '正文行数超 ' + R.bodyMaxLines, p);
  }
  if (s.layout === 'chart') {
    const ch = s.chart || {};
    if ((ch.series || []).length > R.chartSeriesMax) fail('G1b', '图表系列 > ' + R.chartSeriesMax, p);
    if ((ch.categories || []).length > R.chartCatsMax) fail('G1b', '图表类别 > ' + R.chartCatsMax, p);
    (ch.series || []).forEach(se => {
      if ((se.values || []).length !== (ch.categories || []).length)
        fail('G0', '系列「' + se.name + '」值与类别数不一致', p);
    });
  }
  if (s.layout === 'table') {
    const tb = s.table || {}, h = tb.head || [], rows = tb.rows || [];
    if (!h.length) fail('G0', '表格缺表头', p);
    if (h.length > R.tableColsMax) fail('G1b', '表格列数 > ' + R.tableColsMax, p);
    if (rows.length > R.tableRowsMax) fail('G1b', '表格行数 > ' + R.tableRowsMax, p);
    rows.forEach((r, k) => {
      if (r.length !== h.length) fail('G0', '第 ' + (k + 1) + ' 行列数与表头不一致', p);
      r.forEach(c => { if ([...String(c)].length > R.cellChars) fail('G1b', '单元格「' + c + '」超过 ' + R.cellChars + ' 字', p); });
    });
  }
});

// ---- G3 新页型结构 / 字号下限 / 对比度 ----
const lum = h => {
  const m = /^#?([0-9a-f]{6})$/i.exec(String(h || '')); if (!m) return null;
  const n = parseInt(m[1], 16);
  const ch = [n >> 16 & 255, n >> 8 & 255, n & 255].map(v => {
    const s = v / 255; return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
  });
  return 0.2126 * ch[0] + 0.7152 * ch[1] + 0.0722 * ch[2];
};
const contrast = (a, b) => {
  const la = lum(a), lb = lum(b); if (la === null || lb === null) return null;
  const hi = Math.max(la, lb), lo = Math.min(la, lb);
  return (hi + 0.05) / (lo + 0.05);
};
const BG = T.color.bg;
['ink', 'ink2', 'accent'].forEach(k => {
  const c = T.color[k];
  if (!/^#[0-9a-f]{6}$/i.test(c)) return;
  const r = contrast(c, BG);
  if (r !== null && r < R.contrastText) fail('G3', '色板 ' + k + ' ' + c + ' 与背景对比度 ' + r.toFixed(2) + ':1 < ' + R.contrastText);
});
const scaleSizes = T.scale.map(s => s.size);
if (Math.min(...scaleSizes) < R.minAnyPt) fail('G3', '字阶最小 ' + Math.min(...scaleSizes) + 'pt 低于下限 ' + R.minAnyPt + 'pt');
if (T.scale.find(s => s.name === 'body').size < R.minBodyPt) fail('G3', '正文字号低于 ' + R.minBodyPt + 'pt');

C.slides.forEach((s, i) => {
  const p = i + 1;
  if (s.layout === 'summary') {
    const pts = s.points || [];
    if (!pts.length) fail('G0', 'summary 缺 points', p);
    if (pts.length > R.summaryPointsMax) fail('G1b', 'summary 结论 ' + pts.length + ' 条 > ' + R.summaryPointsMax, p);
    pts.forEach((q, k) => { if (!q.k) fail('G0', 'summary 第 ' + (k + 1) + ' 条缺 k', p); });
    if (s.callout && [...s.callout].length > 40) warn('G1b', 'callout 偏长', p);
  }
  if (s.layout === 'arch') {
    const L = s.layers || [];
    if (!L.length) fail('G0', 'arch 缺 layers', p);
    if (L.length > R.archLayersMax) fail('G1b', 'arch 层数 ' + L.length + ' > ' + R.archLayersMax, p);
    L.forEach((l, k) => {
      if (!l.name) fail('G0', 'arch 第 ' + (k + 1) + ' 层缺 name', p);
      const its = l.items || [];
      if (its.length > 5) fail('G1b', 'arch 第 ' + (k + 1) + ' 层模块 > 5（会挤）', p);
      its.forEach(t => { if ([...String(t)].length > 12) fail('G1b', 'arch 模块「' + t + '」超过 12 字', p); });
    });
  }
  if (s.layout === 'rag') {
    const rws = s.rows || [];
    if (!rws.length) fail('G0', 'rag 缺 rows', p);
    if (rws.length > R.ragRowsMax) fail('G1b', 'rag 行数 > ' + R.ragRowsMax, p);
    rws.forEach((r, k) => {
      if (!['red', 'amber', 'green'].includes(r.status)) fail('G0', 'rag 第 ' + (k + 1) + ' 行 status 必须是 red/amber/green', p);
      if (!r.item) fail('G0', 'rag 第 ' + (k + 1) + ' 行缺 item', p);
      if ([...String(r.item)].length > 16) fail('G1b', 'rag 事项「' + r.item + '」超过 16 字', p);
      if ([...String(r.note || '')].length > 30) fail('G1b', 'rag 说明超过 30 字', p);
    });
  }
});

// ---- G1a 全局色值巡检 ----
const hexes = [...new Set((JSON.stringify(C).match(/#[0-9a-fA-F]{6}/g) || []))];
hexes.forEach(h => { if (isBlue(h)) fail('G1a', '出现蓝色值 ' + h); });

// ---- 禁用样式键 ----
const badKeys = ['gradient', 'shadow', 'glow', 'style3d', 'italic'];
const walk = (o, path) => {
  if (o && typeof o === 'object') Object.entries(o).forEach(([k, v]) => {
    if (badKeys.some(b => k.toLowerCase().includes(b))) fail('G1a', '出现禁用样式键 ' + path + k);
    walk(v, path + k + '.');
  });
};
walk(C, '');

const out = { ok: fails.length === 0, pages: C.slides.length, fails, warns, tokens: T.version };
if (asJson) console.log(JSON.stringify(out, null, 2));
else {
  fails.forEach(f => console.log('FAIL  [' + f.gate + ']' + (f.page ? ' p' + f.page + ' ' : ' ') + f.msg));
  warns.forEach(w => console.log('WARN  [' + w.gate + ']' + (w.page ? ' p' + w.page + ' ' : ' ') + w.msg));
  console.log((fails.length ? '== 校验失败 ' + fails.length + ' 项' : '== 校验通过 ' + C.slides.length + ' 页') + (warns.length ? ' / 警告 ' + warns.length + ' 项' : ''));
}
process.exit(fails.length ? 1 : 0);
