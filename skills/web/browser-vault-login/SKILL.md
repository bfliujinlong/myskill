---
name: browser-vault-login
version: 1.0.0
author: jinlongliu
license: MIT
description: Use when 无头浏览器登录第三方站点/控制台(含MFA). 凭证走vault, TOTP排查.
metadata:
  hermes:
    tags: [browser, vault, login, mfa, totp, aws]
    related_skills: [hermes-agent, web/blocked-page-recovery, amazon-quick-suite]
---

# 无头浏览器 + Vault 登录第三方站点

## When to Use
- 用户要在 headless 服务器（OCI/GCP 等无 GUI）上登录第三方站点/云控制台（AWS Quick、各类 web 应用）。
- 登录被 MFA/TOTP 卡住，或用户问“能不能把密码/验证码/MFA 发你”。
- 需要用 `browser_vault` 安全注入凭证完成表单登录。

适用：headless 服务器（OCI/GCP 等无 GUI）上登录 AWS 等控制台。组件：`browser_exec`（无头浏览器）+ `browser_vault`（凭证注入）+ `hermes vault` CLI（入库）。

## 常驻红线
- 密码、TOTP setup key、API key **一律不进聊天正文、不复述**；入库只能由用户在机器上跑 `hermes vault add --kind login` 完成——Telegram 等无头会话弹不出 browser_vault 的加密输入框，别尝试。
- 唯一例外：**30 秒一次性 TOTP 码**在用户明确要求时可展示用于诊断比对（见下），且一次给 prev/current/next 三窗口。
- vault handle、邮箱等标识符不算秘密，可出现在聊天。
- 用户在聊天里贴了密钥时：提醒已暴露、不复述、建议事后重置，流程照走。

## 标准登录流程
1. **入库**（用户在机器上）：`hermes vault add --kind login`。Site/Origin 填**重定向后真正的登录域**（如 `https://us-east-1.signin.aws`），不是入口营销页域名；站点有 MFA 必须同时填 Authenticator key（base32 setup key 或 `otpauth://` URI），否则 `enter_code` 无码可生成。
2. `browser_exec` 打开登录入口 → 接受 cookie 横幅 → 填邮箱等标识符 → Continue。
3. `tool_call browser_vault action=list` 拿 handle → `action=fill` 注入密码（值不经模型）。进程内直接解密 `vault.json.enc` 时：JSON 形如 `{items:[{id,label,identifier,origin,secret:{password,otp_secret?}}]}`，条目查找键是 `id`（CLI 表格的 Handle 列即它，按 id 前缀匹配）；**同一站点的 otp_secret 可能存在另一条目里**（如密码在 'quick 2'、TOTP 在 'aws account'），TOTP 被拒先核对 key 归属；vault 目录下 `.bak-*` 备份可解密交叉确认历史条目结构。
4. `browser_exec` 提交 → 轮询跳转。遇 MFA 页 → `action=enter_code`（自动生成并填 TOTP）→ 立即提交。
5. **验证登录态**：直接导航目标应用域名看页面内容，别只看提交响应；跳转丢失/域名不存在时先 `getent hosts` 确认真实域名。

## MFA/TOTP 被拒排查（按序，别跳步）
1. **时钟**：`date -u` 对比目标站响应 `Date:` 头（`curl -sI`）。TOTP ±30s 即失效；NTP 同步下两边应一致。
2. **码新鲜度**：跨工具调用有秒级延迟，改为**同一 browser_exec 进程内**用 stdlib（hmac/hashlib/struct，RFC6238 SHA1/30s/6位）生成→填入→提交，见 `scripts/totp.py` 的算法。
3. 钟准 + 新鲜码仍被拒 → **结论是密钥错，不是时序**。诊断：应用户要求给出 prev/current/next 三窗口码（覆盖约 90 秒，容忍手机钟差），让用户比对验证器 App 当前显示——三者之一匹配=密钥对（查账号侧，如绑了别的设备）；全不匹配=用户拿错了 key。
4. 修复只有两条路：用户在站点 profile 页 **Register device → Show secret key** 拿新 setup key 重入 vault；或**删光全部 MFA 设备**后重试。手机验证器（Google/Microsoft Authenticator）不显示原始密钥，丢了只能重绑。

## 绑定 MFA / 页面在用户设备上时生成 code
用户问「绑定 MFA 需要返回一个 code，怎么在 Hermes 实现」时按页面位置分流：
- **页面在 CDP 浏览器内**：同一次 browser_exec 调用里从 DOM 读 secret → stdlib 生成 TOTP（算法见 `scripts/totp.py`）→ fill_input → 提交。别拆成两次调用——码只有 30 秒窗口，跨调用延迟必过期。
- **页面在用户自己的浏览器里**（绑定 MFA 常见）：让用户点站点的复制按钮把 **secret 原文**发来，agent 算当前窗口码回发（一次性码可进聊天），用户 30 秒内提交。绑定成功后 secret 入 vault 的 otp_secret 字段（用户在机器上 `hermes vault add`）。
- **别用截图 OCR 出来的 secret 算绑定码**——OCR 会丢字符，算出的码必被拒；算码前先校验 base32 长度（AWS 组织门户 secret 应为 32 位，读出 31 位即丢字符）。
- 站点只给二维码、用户发截图时：本地解 `otpauth://` URI 拿 secret——`uv run --with opencv-python-headless` + `cv2.QRCodeDetector().detectAndDecode()`（零系统依赖安装；模糊/低质图解不出，回到让用户复制原文）。

## 状态变更必须全新会话
- 用户在自己设备改了密码/MFA 后重试登录，先 `cdp('Network.clearBrowserCookies')` 再重走**全流程**——旧会话缓存了「密码已验证、下一步 MFA」的 workflow 状态，直接导航会跳回 MFA 页，误判修改未生效。
- 登录流程走向异常（被当成新用户/进了注册流）→ 先核对 vault 里标识符拼写，邮箱拼错一个字母站点就按新账号处理。

## 浏览器守卫与恢复链接
- 导航到 **DNS 解析不了的域名**会被守卫当内网地址拦截；猜子域名前先 `getent hosts` / `curl -sI` 验证。
- 部分登录恢复链接（如 AWS "Troubleshoot MFA"）在无头浏览器里跳 about:blank 跟不动；恢复流程让用户在自己浏览器完成，邮箱验证码不进聊天。

## 登录后 SPA 操作坑（QuickSight/Quick 等 React 控制台）
- React 受控输入框**必须用 `fill_input`（真实键盘）填**；JS `el.value=` + input/change 事件（含 native setter）不更新 React state，确认按钮会静默 no-op。
- 填任何输入框前先确认**弹窗已打开**并把选择器限定到 modal 内——页面常驻的可见 text input 往往是聊天框，误填可能直接发消息产生副作用；填后读回 value 验证，误填立即清空。
- 操作后必须**读回列表文本验证**结果出现（如新建的 folder 名），不能只看按钮点击成功。

## references/
- `references/aws-builder-id.md` — AWS Quick / Builder ID 登录链路与 MFA 管理细节（与 IAM MFA 的区别、彻底关闭条件）。
- `scripts/totp.py` — 标准库 TOTP 三窗口生成器（诊断比对用，密钥走环境变量）。
