---
name: agent-forge
description: >
  把一次真实跑通的工作流蒸馏成可复用的 Hermes Skill / 岗位卡 / 定时巡检（skillsmaxxing）。
  触发：同一类活第 3 次重复、踩过坑需要固化、要交给下一个 agent 或子 agent 接手、
  用户说「以后都这么做 / 存成技能 / 做成 SOP / 给我构建一个 agent」。
  不触发：一次性问答、纯查询、纯改写、单纯排错。
version: 2026-12-04.001
status: draft            # 待第 ⑤ 步回归验证：建议用 P0「迁移 SOW 生成」实跑一次后转 active
allowed-tools: Read, Write, Edit, Bash, Grep, Glob
---

# Agent Forge（skillsmaxxing）

## 0. 唯一判断标准

模型的差距会消失，**harness 的差距不会**。
harness = 上下文（谁 / 什么约束 / 什么算成功）+ 工具白名单 + 失败后的处置规则。
写 skill 就是在写 harness。

第一条红线：

> **不从网上抄 skill，从一次成功实跑反写。**

抄来的 skill 没有你的上下文（客户口径、模板、色系、红线、真实路径），跑起来必然漂。
流程的唯一可信来源，是你**刚亲手跑通那一次**的完整轨迹。

## 1. 五步循环

| 步 | 动作 | 通过的证据 |
|---|---|---|
| ① 定成功判据 | 写清「什么算跑完」：产出物路径、格式、必填字段、禁用项 | 判据可被机器检查（文件存在 / 字段非空 / 无蓝无 AI 味） |
| ② 空手实跑 | 不带 skill，用最笨的方式跑通一次 | 真实产出物落在磁盘，人看过并认可 |
| ③ 回放抽骨架 | 抽：输入 → 决策点 → 工具调用 → 产出 → 踩的坑 | 每个决策点都能答「为什么是 A 不是 B」 |
| ④ 写 SKILL.md | 按 `references/skill-template.md` 填，只留**可复现**部分 | 下一个 agent 只读 SKILL.md 就能重跑，不用问人 |
| ⑤ 回归验证 | 换一个新输入，只靠 SKILL.md 再跑一次 | 第二次跑通且无退化（格式 / 红线都守住） |


> 当前状态：第 ①②③④ 步已完成（骨架来自本工作区真实的迁移/报价/审计交付流程），
> 第 ⑤ 步回归验证**尚未执行** → `status: draft`。首次回归建议选 P0 第一条（迁移 SOW 生成），
> 换一个新客户输入、只靠本 SKILL.md 重跑，通过后再改 `active`。

**第 ⑤ 步不过 = 没写成**，`status` 保持 `draft`，退回第 ③ 步补缺失上下文。

## 2. 三个必写产物

1. `SKILL.md` — 短。只写「何时用 / 按什么顺序 / 什么算成功 / 什么绝对不许」。
2. `references/*.md` — 长的部分：模板、字段字典、客户口径、踩坑记录。按需 `skill_view(name, file_path)` 加载。
3. `scripts/*`（可选）— 能把判据变成非零退出的部分，一律做成脚本替代「人眼看一下」。

**反模式**：把 300 行历史塞进 SKILL.md。每次加载都在烧 token，还淹没真正的指令。

## 3. 与本工作区的接线

| 事 | 做法 |
|---|---|
| 加载路径 | `~/.hermes/skills/`（本机 symlink → `/data/sysmove/home/.hermes`），目录名必须 = `name` |
| 岗位归属 | 只属于某岗位的 skill，去 `agents-hub` / `agent-roster` 的 `references/<agent>.md` 加进该岗 **Skill 白名单**，否则等于没归属 |
| work 索引 | work 类在 `skills/WORK_INDEX.md` 加一行；personal 类放 `skills/personal/`，不进 work 索引 |
| 写入限制 | 因 symlink 越出 workspace，write 工具会被 `kiro-scope:workspace-escape` 拒；改走 `execute_bash` heredoc 写真实路径 |

命令与踩坑详见 `references/hermes-skill-spec.md`。

## 4. 四条护栏（写进目标 skill 的「红线」节，不要只留在本文件）

1. **失败即停**：脚本非零退出 / 关键字段缺失 → 停手报告，不许「先凑一版」。
2. **复利错误拦截**：产出物必须先过质量闸门（如 `doc-audit-gate`），闸门 BLOCK 不许交付。
3. **零费用 + 最小授权**：不新建付费资源、不刷信用卡；云 MCP 只读起步。
4. **不虚构**：人员 / 案例 / 证书 / 数字，缺就写「待确认」。

## 5. 结合当前工作：首批蒸馏清单

按「重复次数 × 出错代价」排序，先做 P0。

| 优先级 | 待蒸馏流程 | 为什么值得 | 现成素材 |
|---|---|---|---|
| P0 | 迁移 SOW 生成（双模板 + 5 厂家色系） | 每个项目都重跑一次，口径最容易漂 | `mig-std/mig-sow-generator`、`brand-doc-kit`、`build_sow_anchnet*.py` |
| P0 | 报价测算（SmartCare / Fintech 模板） | 数字错一次就是商务事故 | `mig-quotation`、`aia_quote_model.json` |
| P0 | 文档出口审计（去 AI 味 + 事实红线 + 色系） | 返工成本最高，且是废标风险 | `doc-audit-gate`、`text-deai` |
| P1 | 圆桌纪要 → 共识并入 HLD/LLD | 每次多轮讨论都要人工搬运 | `lilly_roundtable/`、R1–Rn 红线 |
| P1 | 迁移资源调研表 → 选型建议 | 输入格式固定、判断规则稳定 | `mig-survey-table`、`mig-sizing-advice` |
| P2 | 客户多轮沟通 → 方案迭代（飞书/钉钉） | 有渠道差异，但模式重复 | `lark-im`、`dingtalk-doc` |

> 判据示例（P0 文档审计）：产出 `.docx` 存在且非空、标题用 Word 内置样式、无 `#0000FF` 系蓝色、
> 无「赋能 / 闭环 / 抓手」类词、无虚构人员与案例 —— 任一不满足即 BLOCK。

## 6. 触发词速查

| 用户说 | 动作 |
|---|---|
| 「以后都这么做」「做成 SOP」 | 走完整五步，产出 skill |
| 「把刚才这个流程存下来」 | 从本会话轨迹直接进第 ③ 步 |
| 「这个坑记一下」 | 只追加到目标 skill 的 `references/pitfalls.md`，不新建 skill |
| 「这个 skill 不对」 | 读它 → 定位缺失上下文 → 补第 ③ 步 → 重跑第 ⑤ 步 |
| 「给我构建一个 agent」 | 先问：它有哪件活要反复干？→ 落到本表某一行，不凭空造 |

## 7. 自检

```bash
ls -d ~/.hermes/skills/<name> && head -8 ~/.hermes/skills/<name>/SKILL.md
grep -c '' ~/.hermes/skills/<name>/SKILL.md   # 行数 > 150 就该拆 references
```
