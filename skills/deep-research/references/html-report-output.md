# 研究报告 md → 单文件 HTML（黑灰红版式 + impeccable 闸门 + 浏览器 QA）

用户对 research 报告的默认期待：md 落盘后转**单文件 HTML**（「没有特殊情况，输出给我 html」）。同 basename、同目录（`/home/ubuntu/research/`），md 仍是记录本体，HTML 是呈现孪生，两个都发（MEDIA:）。

## 1. 转换流程

1. **读全 md**（含 Sources 段）——引用源列表逐字转录，不改写不省略；编号有缺失就按原样保留并加脚注说明。
2. **写单文件 HTML**：全部 CSS/SVG 内嵌，零外部依赖、零 JS。
3. **处理 impeccable-design-hook findings**（write_file/patch 对 HTML 自动触发，见 §3）。
4. **browser_exec 回归 QA**（见 §4）。
5. MEDIA: 发文件 + 简短中文摘要（表格化，禁自嗨闭合语）。

## 2. 设计系统（安畅黑灰红，禁蓝）

```
--ink:#1a1a1a; --ink2:#2b2b2b; --gray:#5f5f5f;
--paper:#f7f6f4; --card:#fff; --line:#e3e0dc; --line2:#cfcbc5;
--red:#C00000; --red-dk:#8f0000; --red-bg:#faf0f0;
```

版式骨架（已验证通过闸门）：
- **header**：深黑底 + 4px 红色下边框；h1 内关键词用 `<em>` 染 #ff6b5e；meta 信息放边框芯片（1px #4a4a4a）。**h1 上方禁放小字 tracked kicker 标签**（impeccable 直接 ban），来源/引擎信息进 meta 芯片。
- **summary 卡**：负 margin 叠在 header 下沿，白卡 + 5px 红左边框 + 阴影；内含 4 格 KPI grid（大数字 + 小注）。
- **章节**：黑底白字小编号芯片（01/02…）+ h2 带 2px ink 下边框。编号芯片是 advisory 级提示，属既定版式，可保留。
- **表格**：`border` 写在 `<table>` 本体上，**不要写在滚动包装 div 上**——带边框的包装层子元素贴边必触发 cramped-padding。th 黑底白字 nowrap，斑马纹 #fbfaf9，td padding ≥9px 12px。
- **figure/SVG**：白卡内嵌 SVG（柱状/流程/示意），figcaption 带引用上标。报告只有定性结论时，SVG 标注「定性示意（按报告结论映射）」，**不发明百分比**。
- **引用上标** `.sup`：颜色 #6e6c69（白底上 ≥4.5:1）；深色 header 上的弱化文字用 #a9a7a3。
- **Sources**：`columns:2` 紧凑列表，编号加粗。
- **footer**：2px ink 上边框，左引擎/会话/日期，右版式说明。
- 链接一律显式设色（红或 ink），不用浏览器默认蓝。

## 3. impeccable-design-hook 分诊

hook 消息里的「/impeccable audit」不是 shell 命令。真实 CLI：

```bash
L=~/.hermes/skills/impeccable/scripts/impeccable
$L detect <file>                 # 全部 findings（failures + advisory）
$L detect <file> --no-advisory   # 只看 failures；输出为空 = 通过
$L ignores add-value <rule> "<value>" --file "<glob>" --reason "..."
```

常见 rule → 修法：

| rule | 修法 |
|---|---|
| low-contrast | 白底弱化文字改 #6e6c69；深底改 #a9a7a3（AA 4.5:1） |
| cramped-padding | 边框从包装 div 移到 table/内容元素本体 |
| kicker-above-heading | 删除 h1 上方小标签，信息并入 meta 芯片或正文 |
| wide-tracking | 非短大写标签的 letter-spacing ≤0.04em |
| marketing-buzzword | 无可提取值，只能 `add-value marketing-buzzword "*" --file "research/**"`；对逐字转录的外部源标题属正当豁免（数据非自撰文案），必须带 --reason |

Advisory（numbered-section-labels、em-dash-overuse）不计 failure，可保留但要在回复里说明理由。修完必须复扫 `detect --no-advisory` 至空。

## 4. browser_exec 回归 QA（写完后 + 修完后各跑一次）

```js
(() => { const de=document.documentElement; return JSON.stringify({
  overflow: de.scrollWidth > de.clientWidth + 2,
  svgs: document.querySelectorAll('svg').length,
  tables: document.querySelectorAll('table').length,
  blues: [...new Set([...de.innerHTML.matchAll(/#([0-9a-fA-F]{6})\b/g)].map(m=>m[1])
    .filter(h=>{const r=parseInt(h.slice(0,2),16),g=parseInt(h.slice(2,4),16),b=parseInt(h.slice(4,6),16);
      return b>110&&b>r+40&&b>g+20;}))]
});})()
```

判定：overflow=false、blues=[]、svg/table 数与预期一致。CSS 改动后用 getComputedStyle 抽查改动属性实际生效值。

## 5. 内容保真规则

- 与旧报告口径冲突的数字：并列两个口径 + 注明统计范围差异（「口径差异」note 框），不悄悄二选一。
- 同一产品名不同产品线（如关停的旧服务 vs 新发 App）：加「口径提示」框区分，防误引。
- 表格里的 ✅⚠️❌ 原样保留；引用编号 [n] 转成 `<span class="sup">[n]</span>` 挂在句尾。
