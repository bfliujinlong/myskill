---
name: resume-optimizer
description: 简历优化与多平台投递辅助（个人区 skill，与 work 技能隔离）。覆盖：简历起草/优化（中文智联51job猎聘、海外 LinkedIn/Workday）、按平台格式适配、AI 起草求职信与打招呼话术、投递进度追踪。铁律：只做「AI 起草 + 你逐条确认发送」，严禁无人值守批量自动投递（违反各平台 ToS、必封号）。触发词：优化简历/更新简历/帮我投/智联/51job/猎聘/LinkedIn/Workday/海外求职/打招呼话术。
version: 0.1.0
author: Hermes Agent
license: MIT
category: personal
tags: [简历, 求职, 投递, 个人]
related_skills: [personal-life]
---

# 简历优化与多平台投递辅助（Resume Optimizer）

帮助用户优化简历、按平台适配格式、起草求职信/打招呼话术，并**辅助**投递。
属于 personal/ 生活区，与 work 技能（售前/云迁移/FDE/商务）隔离。

## ⚠️ 铁律（不可违反）
- **只做「AI 起草 + 用户逐条确认发送」**。
- **严禁无人值守批量自动投递**：脚本后台自动投 1000 份 / 睡眠时自动投 = 明确违反 LinkedIn ToS clause 8.2 / 智联51job猎聘反爬风控，必封号且属灰产。本 skill 不提供此能力。
- 投递动作必须由用户本人点击 Send / 提交。AI 最多生成"填表内容建议"供用户复制粘贴。

## When to Use
- 「优化/更新简历」→ 读取 `~/personal/resume/` 源文件，按平台重写
- 「帮我投智联/51job/猎聘」→ 生成该平台版简历文本 + 打招呼话术，用户自行登录平台粘贴提交
- 「LinkedIn/Workday 海外求职」→ 生成英文 resume + cover letter，用户自行在平台提交
- 「写打招呼话术」→ 按岗位 JD 生成个性化消息

## 平台格式适配要点
| 平台 | 语言 | 格式要点 |
|------|------|---------|
| 智联/51job/猎聘 | 中文 | 结构化（个人信息/求职意向/工作经历/项目/教育），控制 2 页内，关键词匹配 JD |
| LinkedIn | 英文 | 摘要式 headline + experience bullets（量化成果），适配 ATS |
| Workday | 英文 | 按各公司独立字段填，经历用 action verb + 量化 |
| 海外通用 | 英文 | 1 页 resume + cover letter |

## 工作流
1. 确认 `~/personal/resume/` 是否有源文件；无则向用户索取或基于职业画像起草
2. 读取目标岗位 JD（用户给链接/原文）
3. 按平台生成适配版简历 + 求职信/话术（写入 `~/personal/resume/<平台>_<日期>.md` 或 .docx）
4. **交还用户**：明确告知"请登录平台自行粘贴提交"，不代投
5. 维护 `~/personal/resume/投递追踪.md` 记录投递状态

## JD 适配快评与婉拒（高频请求）
用户丢来 JD/猎头 InMail 问「合适吗」时，不必开圆桌，直接快评：
1. 读 `~/personal/resume/KimLiu_Resume_CN_Baseline.md` 作事实基线（不凭记忆）。
2. 输出对照表：JD 要求 | 用户实际情况 | ✅⚠️❌，逐条判定。
3. **硬性需求一票否决**：核心技能域缺失（如要求 ERP 实施而只有 CRM 支持经验）直接 NO-GO，不被软性匹配（年限/语言/PMP）拉高；建议夸简历=埋雷，绝不提出。
4. 隐性成本必须算给用户：时区重叠折算成上海作息（EST 白天班=通宵）、C2C/合同制折算自担税社保后的实得、与该资历市场价对比判断报价诚意、recruiter 所在地暗示的目标人群（如 TN visa=拉美近岸价）。
5. 结论三档：GO / 边缘 / NO-GO；「边缘」或重大决策再升级 panel4 圆桌。
6. 用户要婉拒 → 英文草稿三段式：感谢 + 具体不匹配原因（方向/时区，点到为止不贬低对方）+ 留门（写明欢迎哪类岗位再联系，如 cloud migration/architecture/TAM）。落款 Jinlong (Kim) Liu。**不代发**，交用户自行回复。
7. **可发送文本一律用 ```text 代码块交付**：婉拒信、回复猎头私信等用户要一键复制的草稿，不放在引用块里、不夹格式解说；首次交付后若用户说「直接让我可以复制」，重发纯代码块版即可，不重写内容。
8. **打分证据边界**：job-agent（`~/personal/job-agent/`，引擎 `scripts/codex-job`）五维打分只能引用 `base/` 简历原文，base 里没有的真实经历（如在做的企业 AI 项目）不得计入。若分数偏低是因 base 简历缺真实经历，正确顺序是：事实清单给用户确认 → 走去 AI 味闸门（doc-forge 强制）更新 base 简历 → 重打；重打必须盲评（prompt 明言不参考旧分数避免锚定，先 cp 旧分为 score-v1.* 对照），绝不在证据不变时拔高分。用户拍板婉拒后跑 `append_event.py --to rejected --by user` 记账（sent 及之后状态只能 by=user）。

## 输出位置
- 源/产物：`~/personal/resume/`
- 投递记录：`~/personal/resume/投递追踪.md`

## 注意
- 不碰用户密码、不登录任何招聘平台账号（本机也无浏览器持久会话）
- 简历含个人信息，仅存本地 `~/personal/`，不外发工作区
- 量化成果须真实，不编造数据（编造=失信风险）
