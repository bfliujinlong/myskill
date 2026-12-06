---
name: agents-hub
description: Use when 按岗位派活：21 角色卡+team 路由+绑定白名单。
version: 2026-12-03.001
status: active
---

# 岗位角色卡中枢（agents-hub）

`/home/ubuntu/.hermes/agents/*.md` 的正式加载口。Hermes 本身**不读取**该目录
（无 `agents:` 配置段、无 persona 加载器，`/agents` 命令是后台进程状态），
所以这里把 21 份角色卡变成可按需读取的 references —— 索引只占 1 条。

## 怎么用（唯一正确路径）

1. 判定岗位 → 查下表拿到 `agent` 名。
2. `skill_view(name='agents-hub', file_path='references/<agent>.md')` 读该角色卡。
3. 该卡里的「职责边界 / 绑定 MCP 白名单 / 绑定 Skill 白名单」就是本次任务的**约束集**：
   - 白名单内的 skill 才加载，白名单外的 MCP 不启用；
   - 「不负责」的事项不越界处理，转交对应 agent。
4. 需要并行/隔离时用 `delegate_task`，把角色卡正文**整段塞进 `context`**——
   子 agent 看不到本会话，不传就等于没有专业化。

## 硬约束（每张卡都继承）

- 零费用：MCP 只读起步；Azure 只读、不自动停资源；绝不刷信用卡。
- 最小授权：非本岗位必需的云 MCP 一律不开。
- 凭据只落本地 `chmod 600`，不进聊天、不进产物、不进 git。
- 不编造人员/案例/证书/数字；未核实写「待确认」。

# 21 个岗位角色卡（team 归组）

## team: aiops

| agent | 岗位 | 职责 |
|---|---|---|
| `arch-ai` | 架构师·AI 方向 | 架构师·AI 方向 |
| `platform-eng` | 中台工程（Agent/Skill 体系与合规） | 中台工程（Agent/Skill 体系与合规） |

## team: ceo

| agent | 岗位 | 职责 |
|---|---|---|
| `admin` | 行政 | 行政 |
| `ceo` | 经营者（一人公司决策岗） | 经营者（一人公司决策岗） |
| `hr` | 人事 | 人事 |

## team: compliance

| agent | 岗位 | 职责 |
|---|---|---|
| `legal` | 法务合规 | 法务合规 |

## team: coordinator

| agent | 岗位 | 职责 |
|---|---|---|
| `intake` | 统一入口·任务调度 | 统一入口·任务调度 |

## team: data

| agent | 岗位 | 职责 |
|---|---|---|
| `arch-data` | 架构师·数据方向 | 架构师·数据方向 |

## team: delivery

| agent | 岗位 | 职责 |
|---|---|---|
| `delivery-lead` | 交付负责人（中级工程师） | 交付负责人（中级工程师） |
| `pm` | 项目经理 | 项目经理 |

## team: devops

| agent | 岗位 | 职责 |
|---|---|---|
| `arch-dev` | 架构师·开发方向 | 架构师·开发方向 |
| `it` | IT 与内部系统 | IT 与内部系统 |

## team: finops

| agent | 岗位 | 职责 |
|---|---|---|
| `cfo` | 财务负责人（成本/毛利/预算） | 财务负责人（成本/毛利/预算） |
| `finance` | 财务（账务执行） | 财务（账务执行） |

## team: junior-dev

| agent | 岗位 | 职责 |
|---|---|---|
| `eng-junior` | 交付·初级工程师 | 交付·初级工程师 |

## team: migration-architect

| agent | 岗位 | 职责 |
|---|---|---|
| `arch-migration` | 架构师·大数据云迁移 | 架构师·大数据云迁移 |

## team: ops

| agent | 岗位 | 职责 |
|---|---|---|
| `arch-ops` | 架构师·Ops 方向 | 架构师·Ops 方向 |
| `ops-senior` | 运维·中级（故障与调优） | 运维·中级（故障与调优） |

## team: ops-monitoring

| agent | 岗位 | 职责 |
|---|---|---|
| `ops-junior` | 运维·初级（值守） | 运维·初级（值守） |

## team: presales

| agent | 岗位 | 职责 |
|---|---|---|
| `bd` | 商务拓展 | 商务拓展 |
| `presales-architect` | 售前架构师 | 售前架构师 |
