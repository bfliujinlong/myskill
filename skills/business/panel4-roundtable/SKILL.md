---
name: panel4-roundtable
version: 1.0.0
author: jinlongliu
license: MIT
description: Use when 用户说"圆桌会议/圆桌/四引擎讨论". panel4多引擎评审+综合结论.
metadata:
  hermes:
    tags: [panel, roundtable, decision, multi-engine]
    related_skills: [resume-optimizer, mig-quotation]
---

# panel4 四引擎圆桌会议

## When to Use
用户说「开个圆桌会议 / 圆桌 / 四引擎讨论」——对重大决策（岗位适配、报价方案、技术选型）做多视角评审。工具：`/home/ubuntu/panel4/panel.py`，驱动 codex/claude/kiro/codebuddy 四个本地 CLI（全走本地 litellm，零费用），两轮独立发言+互评，claude 主持综合。

## 流程
1. **先自己把事实备齐**（引擎不能联网查用户的私有材料）：
   - 岗位类：抓 JD 原文（`web_extract` 对 JS 重的招聘页如 apply.careers.microsoft.com 也能出正文；失败再走浏览器）+ 读简历（求职材料在 `/home/ubuntu/personal/resume/`）+ 相关项目事实（读项目 README，不凭记忆）。
   - 截图/询价单类：小字密集截图用 vision_analyze 读极易幻觉（整段重复文本、字段串位、单号互相混淆）——先全图读一遍，再用 region 裁剪对关键字段（单号/金额/税率/数量/截止时间/规格）分块复读；同一字段两次独立读取一致才写进议题文件，不一致的标"待用户确认"，绝不靠单次读取拼事实。
   - 把事实蒸馏进议题文件，引擎只看议题文件。
2. **写议题文件** `panel4/<topic>-panel-req.md`，固定结构（参照 `nvidia-job-panel-req.md` / `msft-sreagent-panel-req.md`）：
   - 背景（**必须含候选人/方案弱项，标注"诚实评估不得回避"**，否则引擎一边倒高估）
   - 已核实的数据（JD 条款、报价参数等）
   - 议题 3-4 问（适配判定逐条打分给 GO/边缘/NO-GO、弹药化、风险竞争面、行动建议）
   - 约束（不编造履历、不代替用户做最终决定、输出可执行）
   - 期望输出（共识点/分歧点/本周行动清单）
3. **后台跑**（3 阶段×180s 上限，约 5-10 分钟）：
   ```bash
   cd /home/ubuntu/panel4 && python3 panel.py --requirement-file <topic>-req.md \
     --rounds 2 --out <topic>-result.md > <topic>-stdout.log 2> <topic>-run.log
   ```
   跑前 `command -v` 确认四引擎 CLI 在位。启动方式：**前台 timeout=900 直接跑**——超过 600s 上限会被运行时自动升级为带完成通知的跟踪后台进程，这是最可靠的路径；terminal background=true 的 notify 参数可能校验失败（boolean/字符串都报 "notify must be true/false"），失败即换前台大 timeout 方案，不重试不轮询。
4. **读结果提炼结论**：写单独的 conclusion 文件（求职类存 `/home/ubuntu/personal/resume/<topic>-panel-conclusion-<date>.md`），Telegram 用 MEDIA: 双发 conclusion + 完整 result。
   议题若是**技术选型 / 造 skill**，圆桌本身不是交付物——把选型落成可运行产物（脚本 + 数值源 + 闸门）并用一份真实样本跑通全链路，交付「结论摘要 + 样本成品（PDF/PNG）」，而不是只丢几十 KB 的结论文档。

## 坑
- panel.py 每引擎硬超时 180s：claude 经常三轮全超时、codebuddy 可能空输出。**缺位的综合结论由 Hermes 代笔并明确标注"主持综合（代笔）"，绝不伪造引擎输出**——代笔综合要做真裁判：收敛共识、记录分歧双方立场与采纳哪条、合并去重行动清单。
- 引擎间互评会互相修正（如薪资只算 base 漏 bonus/RSU）——提炼时以**第二轮收敛后**的口径为准，不要照抄第一轮。
- 议题文件控制在 ~5KB：塞全文简历/全文 JD 会推高超时概率，蒸馏成条款+打分表即可。
- **有效票数必须标出来**：五引擎派发常只有 2 票有效（codex/codebuddy/trae 批量超时是常态）。结论首行写「有效票 N/M，超时不计票」，绝不把两票写成「多引擎共识」。
- 议题文件先放**本机工具链实测表**（能力 / 版本 / 缺什么）。引擎对「已实测」的事实会给可执行建议，对空泛背景只会复述常识——先实测再开会，比会后再补数据省一轮。
- 用户后续常拿结论直接行动：行动清单必须带优先级/时限/完成标志，岗位类结论按既有格式（判定表 + 红线表 + 本周清单）。
