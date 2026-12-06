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

## 扫码登录交接（站点无 vault 凭证可注入时）
中文云控制台（阿里云 / 支付宝 / 钉钉生态）常见只给「阿里云APP扫码」入口。**不要索取账号密码**，改走二维码：agent 负责把码送到用户手机前，用户在手机上扫。
1. 导航到带 oauth_callback 的登录页：`https://account.aliyun.com/login/login.htm?oauth_callback=<目标控制台>`。判登录态看页面是否出现「登录 / 账密登录 / 手机号登录」——出现了就是没登录；别被「欢迎回来，」这种模板文案骗过（未登录也会渲染）。
2. 抓码：二维码在 `<img>` 的 data URL 或 canvas 里。阿里云 `login.htm` 实测选择器是 `img.alipay-qrcode`（**靠 class，没有 alt**），`img[alt=二维码]` 取不到。先量长度 `js("document.querySelector('img.alipay-qrcode').src.length")`，再取全文，在 Python 里 `base64.b64decode` 写 PNG 到 scratch，打印路径 + 字节数确认不是空图（正常几十 KB；几百字节是空占位图）。要按坐标裁切时先取 `getBoundingClientRect()` 再用 PIL 裁，别把 rect 直接当 viewport 截图坐标——dpr≠1 时会偏。
   **二维码宁可放大、不要裁切**：页面上的码元素常只有 144×144，按 rect 裁切很容易只框到一半（用户回「二维码只有一半」）；正确做法是直接取 `img` 的 data URL 原图，PIL 最近邻放大 4 倍（168→672）再发，发前确认四角定位点齐全。缩放后模糊就重新抓一次 src（码会刷新），别用旧图凑。
3. `js()` 只喂**单行表达式**：塞多行 IIFE 会被 wrapper 弄坏，报 `SyntaxError: Invalid regular expression: missing /`；遇到就拆成一条条单行 JS 再拼，别原样重试。
4. 视口太小时（page_info 显示 `w:780 h:437` 而 `pw:1280`）先 `cdp('Emulation.setDeviceMetricsOverride', width=1280, height=900, deviceScaleFactor=1, mobile=False)` 再截图/找按钮。
5. 送图（二维码 2–3 分钟过期，先送图再解释）：Telegram / 飞书 / 微信 / Discord 走 `hermes send --to <platform> "MEDIA:/path/qr.png"`；**钉钉的 `hermes send` 不支持 MEDIA**，改走 CLI：`cd <png 所在目录> && dws chat +messages-send --as user --file ./qr.png --msg-type file`。钉钉 `--file` 只接受 file/audio/video，图片类型要 mediaId（拿不到），所以用 file 发 PNG，用户点开就能看。
6. 交代扫码路径＋回执约定：保存图片到相册 → 对应 APP 扫一扫 → 右下角「相册」选图；让用户答一句「好了」再继续，超时就立刻重发新码。
7. 扫码成功后落到开通/下单页时：活动文案的「完成产品开通」常指付费版；用户选免费版时先让用户向活动方确认口径，**不擅自下单付款**。
8. 判「服务是否已开通」只看页面正文一处：`js('document.body.innerText')` 抓一轮——只有「购买服务 / 立即购买」入口、没有实例或工作台 → 未开通；出现实例列表/工作台 → 已开通。SPA 控制台别按截图猜。
9. 用户说「登录了」而页面仍停在登录页 / 显示「二维码已失效」时别急着下结论：扫码后 SPA 常自行跳走，登录页文案停在旧态。但判登录态**只认控制台正文**——导航到目标控制台读 `document.body.innerText`，出现工作台/实例才算成；同时看 cookie 里有没有会话票据（阿里云：有 `login_aliyunid_csrf` 却没有 `login_aliyunid_ticket`/`tfstk` = 确实没登进去，重新出码）。
10. 用户问「开通后能关吗 / 能免费吗」时按事实分档答：免费版通常不算活动方核验的「开通」（他们核的是付费订单记录）；付费版锁费用靠**关自动续费 + 到期失效**，别把「五天无理由退订」说成确定可用的兜底——商品白名单事先没核实就要明说不确定。

## 登录后 SPA 操作坑（QuickSight/Quick 等 React 控制台）
- React 受控输入框**必须用 `fill_input`（真实键盘）填**；JS `el.value=` + input/change 事件（含 native setter）不更新 React state，确认按钮会静默 no-op。
- 填任何输入框前先确认**弹窗已打开**并把选择器限定到 modal 内——页面常驻的可见 text input 往往是聊天框，误填可能直接发消息产生副作用；填后读回 value 验证，误填立即清空。
- 操作后必须**读回列表文本验证**结果出现（如新建的 folder 名），不能只看按钮点击成功。

## 用户说「读我桌面浏览器 / 用我的 Edge」时分诊

agent 能驱动的只有**本机起的、暴露了 CDP 端口的浏览器**；远端 Linux 读不到用户本地 Windows/Mac 的 Edge/Chrome。

1. 先 `cdp('Target.getTargets')` 逐个看 `url`/`title`。页签全是本次会话自己导航过的域名（AIDBS、Quick 之类）→ 直接告诉用户「这是我开的无头浏览器，不是你桌面那个」，别假装读到了。
2. 真要接管对方本机浏览器：用户本机完全退出浏览器 → `msedge.exe --remote-debugging-port=9222 --user-data-dir=<独立目录>`（Chrome 同理）→ 把 9222 回连本机（SSH `-R 9222:127.0.0.1:9222` 或 cloudflared）→ `browser.cdp_url` 指过去。做不到就别继续折腾。
3. 兜底：让用户截图发来，比让他开调试口快十倍。
4. 这属于**作用域**问题，不是工具坏了——不要因此声称浏览器工具不可用。

## 代登录的边界：产物归属决定值不值得登

- 先判**产物挂谁账号**：活动登记、UID 核验、报告截图、订单记录这类要交给第三方核对的产物，必须由用户本人账号下真实产生。agent 登进去也交不出合格件（账号 UID 不同，核验直接拒），所以这类请求**不要代登录**——把可粘贴的提问词、操作路径、要截哪一屏给用户，让他在自己浏览器完成。
- 用户说「我给你登录」「已经给你授权了」时先分清作用域：他在本机 Edge/Chrome 登录只写他那台机器的 cookie，agent 的 headless 会话是另一个 profile，会话不传递。判登录态只认目标控制台正文 + 会话票据 cookie（见扫码登录第 9 条），别把用户这句话当成登录成功，更不要为它反复重出二维码。
- 值得代登录的只有一种情形：agent 自己要读这个站点的数据或替自己操作。替用户证明「他开通过 / 他跑过 / 这是他的记录」永远不值得。

## references/
- `references/aws-builder-id.md` — AWS Quick / Builder ID 登录链路与 MFA 管理细节（与 IAM MFA 的区别、彻底关闭条件）。
- `scripts/totp.py` — 标准库 TOTP 三窗口生成器（诊断比对用，密钥走环境变量）。
