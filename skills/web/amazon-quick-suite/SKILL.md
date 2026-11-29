---
name: amazon-quick-suite
version: 1.0.0
author: jinlongliu
license: MIT
description: Use when 操作 AWS Quick Suite 做调研/目录管理. SAML入口+Research流程.
metadata:
  hermes:
    tags: [aws, quick, quicksuite, research, browser]
    related_skills: [browser-vault-login, deep-research]
---

# AWS Quick Suite 浏览器操作（Research / 目录 / 会话）

## When to Use
- 用户说「用 quick 调研 X」「调用 quick」「看看 quick 里有多少目录」或要在 Quick 建/管目录。
- Quick = Amazon Quick Suite web 版。本机走本地常驻 Chromium（CDP `http://127.0.0.1:9333`，profile 持久化 cookie），登录态跨会话保留，多数时候不用重登。

## 入口与会话（关键，别走错门）
1. 组织账号入口 = IAM Identity Center access portal：`https://d-90663c9c41.awsapps.com/start`。
2. **用 SAML 直达链接进 Quick**：`https://d-90663c9c41.awsapps.com/start/#/saml/default/AmazonQuick/ins-7223758a6df0f87e`。别指望门户内点击——Applications 标签点击经常不渲染应用列表，门户首页的 AmazonQuick 应用 tile 点击也只改 URL 加个 `#/` 不导航（SPA 事件不触发），一律走 SAML 直达链接。
3. 直接开应用深链 `https://us-east-1.quicksight.aws.amazon.com/sn/account/SunJiaqing` 在会话过期时返回 "We can't find the page you are looking for"——**这不等于被登出**，先走 SAML 直达链接重建会话再判断。
4. 登录态判断分三层（别混）：
   - 门户页文本含用户名（Liu）= 仅说明**门户 cookie 活着**。
   - 门户显示 `Applications: 0` / `AWS accounts: 0`，或 SAML 直达返回 "You don't have access to this application" = **IAM Identity Center 把 AmazonQuick 的应用分配收回了**（管理侧动作），重走登录流程修不好；恢复要管理员在 IAM Identity Center → Applications → AmazonQuick → Assigned users 里重新分配该用户（自己是管理员就直接进控制台加）。实测重新分配后无需重登，SAML 直达立即通。
   - QuickSight 深链 `error=access_denied` / quick.aws.com 落到营销页 = 应用会话死，清 cookie 重走全流程登录，别反复重试 SAML 链接。
   重登：门户密码在 vault 条目 `vault_e67a946c8ad4`（quick 2）；**组织门户的 MFA 码由用户本人验证器生成**——vault 条目 `vault_053ec7ef92ce` 的 otp_secret 实测算不出该门户的有效码（别自动算），走到 MFA 页时让用户发手机上的 6 位码、同一 browser_exec 内立即填入提交（一次性码是红线允许进聊天的唯一例外）。密码/密钥在**同一 browser_exec 进程内** Fernet 解密 `~/.hermes/vault/vault.json.enc`（key 在 `vault.key`），绝不 print、不进聊天。Quick 链路不可用期间，调研任务直接改走 `deep-research` 管线替代。
5. `hermes vault list --json` 输出不是 JSON（是 rich 表格），且 CLI 永不显示密码——脚本里别 parse 它，直接走 Fernet 解密。

## Research 任务生命周期（已实测跑通）
1. Quick 首页有 `textarea[placeholder='Ask a question...']`，上方一排模式 chip：All data / Smart / **Research** / Document / Presentation / Visual。
2. 点 `Research` 模式 chip：页面有多个同名元素，叶子 span/div 点击可能不生效（aria-pressed 仍 false），**点 textContent 恰为 `Research` 且宽度<300 的 BUTTON**（模式条上唯一同名短按钮），点后读回 `aria-pressed=true` 验证激活 → 用 `fill_input` 填研究问题（千字级中文长文没问题）→ 点 `aria-label='Send'` 的按钮提交。提交前确认 textarea 存在且 disabled=false（disabled=额度墙，不是登录问题）。
3. 提交后跳转 `.../start/chat?conversationId=<uuid>`，Research 异步跑约 3-10 分钟（多部分调研题更久）。
4. **轮询**：browser_exec 单次调用有 ~420s 硬超时（timeout_s 设更大也没用）；单次调用内部的轮询循环总预算 ≤5 分钟左右可以跑完（实测 270s 循环正常返回），更久的任务拆多次调用、每次查一遍状态。
5. 完成标志：页面文本出现 `Completed N step` 和 `research report ... is ready for review`。
6. 点 `View` 按钮（限定宽度<400，排除同名长按钮）打开报告 → `document.body.innerText` 一次拿全文（数万字符 OK）。
7. **交付前清洗 UI 杂讯**：抓到的文本混有开头账号名、`Open in research`、**原始 prompt 回显**、结尾 `New message from Quick` 与底部 chip 标签（All data/Advanced/Usage is subject to/AWS Responsible AI Policy）——保留报告标题→Sources 引用列表为止，其余删掉；文件头补标题+日期+conversationId 来源行再落盘。
8. 落盘写**绝对路径**：browser_exec 里相对路径写文件落在 harness daemon 的 cwd（`/data/sysmove/home/.hermes/`），不是结果里报的 workspace 目录；写丢了用 `find <dir> -name '<名>' -mmin -10` 找回。
9. 报告可能是英文（Executive Summary → 主题章节 → Sources 引用）；给用户交付时先 grep 章节标题定位，再提炼成中文摘要（表格+状态符号），原报告文件一并发 Telegram。

## 研究问题撰写模板（决定报告质量）
一段式提交，包含四块：
- **背景**：我方技术栈、部署位置、网络约束（如出站必经 PA 防火墙、无 PrivateLink）、时间约束（如某能力 12 月中旬才上线）。
- **现行实现**：已经在用什么方案、代码层现状。
- **编号调研问题**：逐条列出，要求对比维度明确（优缺点/复杂度/成本/可靠性）。
- **输出格式**：对比表 + 推荐方案 + 代码示例。
背景给足，报告才会针对本项目约束而不是泛泛而谈；会上悬而未决的技术分歧（如状态判定方案选型）直接写成对比题让 Research 裁决。

## 目录 / 文件夹操作
- 左侧导航：My stuff / My folders / Shared folders / Spaces / Recents。My folders 顶层现有 `Lilly-AIOps`、`Project`(MS/PS)。
- 新建 Folder：先检查聊天 textarea 无残留文本（防误发消息）→ 精确点 `New Folder` → 弹窗内 `fill_input` 输名字 → Create → **读回目录列表文本确认新名字出现**，不能只看点击成功。
- 移动条目、删目录等变更动作先问用户确认，不擅自执行。

## 额度
- 页面侧栏显示 Agent hours 用量与重置倒计时；额度耗尽时输入框 disabled，只能等刷新（不是登录问题）。

## 相关
- 登录/MFA/Builder ID 细节：skill `browser-vault-login`（含 aws-builder-id 参考文档，组织账号门户链路在其末尾）。
- Quick 不可用时的替代调研管线：skill `deep-research`。
