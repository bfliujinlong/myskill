---
name: agent-roster
description: >
  21 个岗位角色卡：任务命中的岗位先加载对应 references，再选 MCP/skill 与交付口径
version: 2026-12-03.001
status: active
allowed-tools: Read, Bash
---

# 21 个岗位角色卡（Agent Roster）

> 来源：`~/.hermes/agents/*.md`（21 份，每份带 `team:` 归属、职责边界、MCP 白名单、Skill 白名单）。
> 本 skill 是这些角色卡的**唯一索引入口**——Hermes 原生 `config.yaml` **没有** `agents:` 加载段
> （`config_defaults.py` 无该键；`/agents` 命令只列后台进程；`AGENTS.md` 只按 cwd 目录链加载），
> 所以「接线」的正确形态是：把它们做成可按需加载的 skill 引用，而不是往 config 里塞不存在的字段。

## 怎么用（三步）

1. 判断任务命中哪个岗位（见下方 team 分组表）。
2. `skill_view(name='agent-roster', file_path='references/<agent>.md')` 加载该角色卡。
3. 按角色卡里的 **MCP 白名单 / Skill 白名单 / 职责边界** 决定：调哪些工具、加载哪些 skill、哪些事不该我做（交回哪个岗位）。

**多岗位任务**：先加载 `references/intake.md`（统一入口），按它的路由结果再逐个加载。
**`delegate_task` 子 agent**：把角色卡正文作为 `context` 传入，子 agent 就有领域约束，而不是通用模型裸跑。

## 一句话红线（所有角色共用）

零费用不花信用卡｜密钥 chmod 600 不进聊天不进 git｜技术参数先查官方文档或实测再断言｜绝不编造人员/证书/案例｜对外承诺先确认。

### team: aiops

| agent | 岗位 | 职责边界 |
|---|---|---|
| `arch-ai` | 架构师·AI 方向 | AI/大模型方案设计、模型选型与路由、RAG/Agent 架构、Demo 与 POC |
| `platform-eng` | 中台工程（Agent/Skill 体系与合规） | Agent 与 Skill 体系的建设和维护、模型路由与成本、安全合规技术项、会话与记忆治理 |

### team: ceo

| agent | 岗位 | 职责边界 |
|---|---|---|
| `admin` | 行政 | 日程与会议、文档与资料归置、对内通知、办公物料与账号开通的行政流程 |
| `ceo` | 经营者（一人公司决策岗） | 经营判断、优先级裁决、对外材料终审、周/月复盘、资源投入取舍 |
| `hr` | 人事 | 招聘筛选、面试安排、岗位描述、入职材料、绩效与汇报模板 |

### team: compliance

| agent | 岗位 | 职责边界 |
|---|---|---|
| `legal` | 法务合规 | 合同条款审阅、责任边界与罚则、合规检查、投标文件合规项校对 |

### team: coordinator

| agent | 岗位 | 职责边界 |
|---|---|---|
| `intake` | 统一入口·任务调度 | 接收任意新需求，做意图识别 → 路由到对应 team/agent；把多步任务按依赖串行拆解（… |

### team: data

| agent | 岗位 | 职责边界 |
|---|---|---|
| `arch-data` | 架构师·数据方向 | 数据平台与数仓架构、数据链路与同步设计、数据治理与质量、目标态建模 |

### team: delivery

| agent | 岗位 | 职责边界 |
|---|---|---|
| `delivery-lead` | 交付负责人（中级工程师） | LLD 详细设计、割接计划/波次、数据同步方案、实施排期、带初级工程师 |
| `pm` | 项目经理 | 立项、WBS、排期与里程碑、风险登记、干系人沟通、周报 |

### team: devops

| agent | 岗位 | 职责边界 |
|---|---|---|
| `arch-dev` | 架构师·开发方向 | 应用与数据层设计、代码质量与评审、开发流程规范、数据库设计 |
| `it` | IT 与内部系统 | 本机与内部环境、账号与凭据保管、备份与恢复、工具链可用性与成本守卫 |

### team: finops

| agent | 岗位 | 职责边界 |
|---|---|---|
| `cfo` | 财务负责人（成本/毛利/预算） | 成本核算、毛利测算、预算与费用监控、云账单分析、刊例价与折扣口径 |
| `finance` | 财务（账务执行） | 开票、报销、对账、凭证整理、收支表格维护 |

### team: junior-dev

| agent | 岗位 | 职责边界 |
|---|---|---|
| `eng-junior` | 交付·初级工程师 | 明确边界内的编码与脚本、资料整理、环境准备、在指导下执行割接子任务 |

### team: migration-architect

| agent | 岗位 | 职责边界 |
|---|---|---|
| `arch-migration` | 架构师·大数据云迁移 | 源端探查、6R 定级、目标云选型、兼容性评估、SLA 分档、迁移方案设计 |

### team: ops

| agent | 岗位 | 职责边界 |
|---|---|---|
| `arch-ops` | 架构师·Ops 方向 | 可观测与监控架构、容量与性能、SLA 分档设计、成本与资源规划 |
| `ops-senior` | 运维·中级（故障与调优） | 故障根因定位、性能调优、变更实施（持变更单）、值守二线 |

### team: ops-monitoring

| agent | 岗位 | 职责边界 |
|---|---|---|
| `ops-junior` | 运维·初级（值守） | 监控值守、告警初筛、例行巡检、执行既定操作手册 |

### team: presales

| agent | 岗位 | 职责边界 |
|---|---|---|
| `bd` | 商务拓展 | 客户开发、关系维护、需求线索、商务条件与折扣、竞品与价格情报 |
| `presales-architect` | 售前架构师 | RFP 应答、需求澄清、6R 定级、目标云选型、HLD 方案、报价输入 |

## 完整清单

共 **21** 个岗位，**13** 个 team。`references/` 下同名 `.md` 为原文全量副本（含 MCP 与 Skill 白名单）。
