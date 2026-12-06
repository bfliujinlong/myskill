#!/usr/bin/env node
/* build-deck.mjs — content.json -> 原生可编辑 pptx（pptxgenjs 4.x，零构建工具）
 * 用法: node scripts/build-deck.mjs <content.json> <out.pptx>
 * 前置: export NODE_PATH=$(npm root -g)   (ESM 下 import 找不到全局包，必须 createRequire)
 */
import { createRequire } from 'node:module';
import fs from 'node:fs';

const require = createRequire(import.meta.url);
const ROOT = new URL('..', import.meta.url).pathname;
const T = JSON.parse(fs.readFileSync(ROOT + 'assets/tokens.json', 'utf8'));

let PptxGenJS;
try { PptxGenJS = require('pptxgenjs'); }
catch (e) {
  console.error('[build] 加载 pptxgenjs 失败。先执行: export NODE_PATH=$(npm root -g)');
  console.error('        ' + e.message);
  process.exit(2);
}

const [src, dst] = process.argv.slice(2);
if (!src || !dst) { console.error('用法: node build-deck.mjs <content.json> <out.pptx>'); process.exit(2); }
const C = JSON.parse(fs.readFileSync(src, 'utf8'));

const W = T.canvas.w, H = T.canvas.h, M = T.margin, CW = W - 2 * M.x;
const F = T.font.family, COL = T.color;
const SZ = Object.fromEntries(T.scale.map(s => [s.name, s]));
const hex = h => String(h).replace('#', '').toUpperCase();

const pptx = new PptxGenJS();
pptx.defineLayout({ name: 'BRAND_WIDE', width: W, height: H });
pptx.layout = 'BRAND_WIDE';
pptx.theme = { headFontFace: F, bodyFontFace: F, lang: 'zh-CN' };
pptx.author = (C.meta && C.meta.author) || '';
pptx.title  = (C.meta && C.meta.title) || '';

const total = C.slides.length;

function pageNo(slide, i) {
  slide.addText(String(i + 1).padStart(2, '0') + ' / ' + String(total).padStart(2, '0'), {
    x: W - M.x - 1.2, y: H - M.bottom - 0.05, w: 1.2, h: 0.28,
    align: 'right', fontFace: F, fontSize: SZ.meta.size, color: hex(COL.ink2), margin: 0
  });
}
function text(slide, t, o) {
  slide.addText(t, Object.assign({
    x: M.x, w: CW, fontFace: F, color: hex(COL.ink), margin: 0, valign: 'top', fit: 'none'
  }, o));
}
function head(slide, claim, note) {
  text(slide, claim, { y: M.top, h: 1.0, fontSize: SZ.h2.size, bold: true,
                       lineSpacingMultiple: SZ.h2.lh, color: hex(COL.ink) });
  if (note) text(slide, note, { y: H - M.bottom - 0.55, h: 0.45, fontSize: SZ.caption.size,
                                color: hex(COL.ink2), lineSpacingMultiple: SZ.caption.lh });
}

C.slides.forEach((d, i) => {
  const s = pptx.addSlide();
  s.background = { color: hex(COL.bg) };

  if (d.layout === 'cover') {
    text(s, d.kicker || '', { y: M.top + 0.4, h: 0.32, fontSize: SZ.meta.size, color: hex(COL.ink2) });
    text(s, d.title, { y: M.top + 0.9, h: 2.0, fontSize: SZ.h1.size, bold: true,
                       lineSpacingMultiple: SZ.h1.lh });
    if (d.subtitle) text(s, d.subtitle, { y: M.top + 3.05, h: 1.2, fontSize: SZ.lead.size,
                       color: hex(COL.ink2), lineSpacingMultiple: SZ.lead.lh });
    if (d.meta) text(s, d.meta, { y: H - M.bottom - 0.7, h: 0.6, fontSize: SZ.caption.size,
                       color: hex(COL.ink2) });
    return; // 封面不放页码
  }

  if (d.layout === 'section') {
    text(s, d.num || '', { y: M.top + 1.1, h: 1.2, fontSize: SZ.h2.size, bold: true,
                           color: hex(C.meta.accent || COL.accent) });
    text(s, d.title, { y: M.top + 1.95, h: 1.4, fontSize: SZ.h1.size - 8, bold: true,
                       lineSpacingMultiple: SZ.h2.lh });
    if (d.desc) text(s, d.desc, { y: M.top + 3.45, h: 1.0, fontSize: SZ.lead.size,
                       color: hex(COL.ink2), lineSpacingMultiple: SZ.lead.lh });
    pageNo(s, i);
    return;
  }

  if (d.layout === 'bullets') {
    head(s, d.title, d.note);
    s.addText((d.bullets || []).map(b => ({ text: b, options: { bullet: true, breakLine: true } })), {
      x: M.x, y: M.top + 1.25, w: CW, h: H - M.top - 1.25 - M.bottom - 0.75,
      fontFace: F, fontSize: SZ.lead.size, color: hex(COL.ink),
      lineSpacingMultiple: SZ.lead.lh, paraSpaceAfterPt: 14, valign: 'top', margin: 0
    });
    pageNo(s, i);
    return;
  }

  if (d.layout === 'chart') {
    head(s, d.title, d.note);
    const ch = d.chart || {};
    const kind = ch.type || 'bar';
    const isPie = kind === 'pie' || kind === 'doughnut';
    const CT = isPie ? (kind === 'pie' ? pptx.ChartType.pie : pptx.ChartType.doughnut) : pptx.ChartType.bar;
    // 饼/环：标签落在深色扇区上时必须自动翻白，否则深底深字不可读
    const SLICES = [hex(C.meta.accent || COL.accent), '4A4A4A', '8A8578', 'D6D0C4', '5A5550'];
    const opt = {
      x: M.x, y: M.top + 1.3, w: CW, h: H - M.top - 1.3 - M.bottom - 0.7,
      chartColors: isPie ? SLICES : [hex(C.meta.accent || COL.accent), '4A4A4A', 'D6D0C4'],
      showLegend: isPie || (ch.series || []).length > 1, legendPos: 'b',
      legendFontFace: F, legendFontSize: SZ.caption.size,
      catAxisLabelFontFace: F, catAxisLabelFontSize: SZ.caption.size,
      valAxisLabelFontFace: F, valAxisLabelFontSize: SZ.caption.size,
      valGridLine: { style: 'none' }, catGridLine: { style: 'none' },
      showValue: false, dataBorder: { pt: 1, color: 'F7F4EF' }
    };
    if (isPie) {
      // 前两档扇区都是深底（暗红 / 墨），标签一律白字；浅档扇区用墨色由 dataLabelColor 折中为白
      opt.showPercent = true;
      opt.showValue = false;
      opt.dataLabelColor = 'FFFFFF';
      opt.dataLabelFontFace = F;
      opt.dataLabelFontSize = SZ.caption.size;
      opt.dataLabelPosition = 'ctr';
    } else {
      opt.barDir = ch.dir === 'bar' ? 'bar' : 'col';
    }
    s.addChart(CT, (ch.series || []).map(se => ({
      name: se.name, labels: ch.categories || [], values: se.values || []
    })), opt);
    pageNo(s, i);
    return;
  }

  // 执行摘要：编号 + 断言 + 一行支撑；底部一句 callout
  if (d.layout === 'summary') {
    head(s, d.title, d.note);
    const pts = (d.points || []).slice(0, T.rules.summaryPointsMax);
    const y0 = M.top + 1.2, rowH = 1.02;
    pts.forEach((p, k) => {
      const y = y0 + k * rowH;
      text(s, String(k + 1).padStart(2, '0'), { x: M.x, y: y - 0.04, w: 0.62, h: 0.5,
        fontSize: SZ.h2.size, bold: true, color: hex(C.meta.accent || COL.accent) });
      text(s, p.k || '', { x: M.x + 0.72, y, w: CW - 0.72, h: 0.4,
        fontSize: SZ.lead.size, bold: true });
      if (p.v) text(s, p.v, { x: M.x + 0.72, y: y + 0.44, w: CW - 0.72, h: 0.42,
        fontSize: SZ.body.size, color: hex(COL.ink2) });
    });
    if (d.callout) text(s, d.callout, { x: M.x, y: H - M.bottom - 0.95, w: CW, h: 0.5,
      fontSize: SZ.lead.size, color: hex(C.meta.accent || COL.accent) });
    pageNo(s, i);
    return;
  }

  // 目标架构：分层横带（左标签实心 + 右模块发丝框），全原生形状可编辑
  if (d.layout === 'arch') {
    head(s, d.title, d.note);
    const layers = (d.layers || []).slice(0, T.rules.archLayersMax);
    const y0 = M.top + 1.25;
    const avail = H - y0 - M.bottom - 0.6;
    const gap = 0.16;
    const lh = Math.min(1.05, (avail - gap * (layers.length - 1)) / Math.max(1, layers.length));
    const TONES = ['1A1A1A', '4A4A4A', '5A5550', '8A8578'];
    const LBLW = 1.85;
    layers.forEach((L, k) => {
      const y = y0 + k * (lh + gap);
      const tone = TONES[k % TONES.length];
      s.addShape(pptx.ShapeType.rect, { x: M.x, y, w: LBLW, h: lh,
        fill: { color: tone }, line: { color: tone, width: 0 } });
      text(s, L.name || '', { x: M.x + 0.14, y: y + (lh - 0.34) / 2, w: LBLW - 0.28, h: 0.34,
        fontSize: SZ.body.size, bold: true, color: hex(COL.bg) });
      const items = L.items || [];
      const bx = M.x + LBLW + 0.22, bw = CW - LBLW - 0.22;
      const n = Math.max(1, items.length), ig = 0.14;
      const iw = (bw - ig * (n - 1)) / n;
      items.forEach((it, j) => {
        const x = bx + j * (iw + ig);
        s.addShape(pptx.ShapeType.rect, { x, y, w: iw, h: lh,
          fill: { color: hex(COL.bg) }, line: { color: hex(COL.line), width: 0.75 } });
        text(s, it, { x: x + 0.1, y: y + (lh - 0.32) / 2, w: iw - 0.2, h: 0.32,
          fontSize: SZ.body.size, color: hex(COL.ink), align: 'center' });
      });
    });
    pageNo(s, i);
    return;
  }

  // 风险红绿灯：三档明度表达（实心暗红 / 暗红描边 / 发丝线灰），不引入绿黄第四色
  if (d.layout === 'rag') {
    head(s, d.title, d.note);
    const rows = (d.rows || []).slice(0, T.rules.ragRowsMax);
    const y0 = M.top + 1.25, rowH = 0.66;
    rows.forEach((r, k) => {
      const y = y0 + k * rowH;
      const t = r.status === 'red' ? { f: 'C00000', l: 'C00000', tc: hex(COL.bg), w: 0 }
              : r.status === 'amber' ? { f: hex(COL.bg), l: 'C00000', tc: hex(COL.ink), w: 1.2 }
              : { f: hex(COL.bg), l: hex(COL.line), tc: hex(COL.ink2), w: 1 };
      s.addShape(pptx.ShapeType.rect, { x: M.x, y: y + 0.02, w: 0.24, h: 0.24,
        fill: { color: t.f }, line: { color: t.l, width: t.w } });
      text(s, r.item || '', { x: M.x + 0.5, y, w: CW * 0.42, h: 0.3,
        fontSize: SZ.body.size, bold: true, color: t.tc });
      text(s, r.note || '', { x: M.x + 0.5 + CW * 0.44, y, w: CW * 0.56 - 0.5, h: 0.3,
        fontSize: SZ.body.size, color: hex(COL.ink2) });
    });
    pageNo(s, i);
    return;
  }

  if (d.layout === 'table') {
    head(s, d.title, d.note);
    const tb = d.table || {}, head_ = tb.head || [], rows = tb.rows || [];
    const body = [head_.map(h => ({ text: h, options: { bold: true, color: hex(COL.ink) } }))]
      .concat(rows.map(r => r.map(c => ({ text: String(c) }))));
    s.addTable(body, {
      x: M.x, y: M.top + 1.3, w: CW,
      colW: head_.map(() => CW / head_.length),
      fontFace: F, fontSize: SZ.body.size, color: hex(COL.ink),
      border: { type: 'solid', color: hex(COL.line), pt: 0.75 },
      fill: { color: hex(COL.bg) }, valign: 'middle',
      rowH: 0.42, margin: 0.08
    });
    pageNo(s, i);
    return;
  }

  throw new Error('未知版式: ' + d.layout + '（第 ' + (i + 1) + ' 页）');
});

pptx.writeFile({ fileName: dst }).then(f => {
  console.log('[build] OK ' + f + '  pages=' + total);
}).catch(e => { console.error('[build] 失败: ' + e.message); process.exit(1); });
