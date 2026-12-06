---
name: mobile-web-app-delivery
description: "Use when 交付移动优先原生 JS H5/PWA：接口分层+内核同源+离线验收"
version: "1.0"
author: hermes-agent
license: MIT
platforms: [linux, macos]
metadata:
  hermes:
    tags: [pwa, vanilla-js, mobile-first, api-contract, offline]
    related_skills: [oci-public-app-access, dogfood, test-driven-development]
---

# 移动优先 H5 / PWA 交付

## 何时加载
- 要一个手机上的刷题、问卷、工具卡、单页小应用（须能装到桌面、断网可答）
- 已有单页应用要补登录、进度同步、错题本/收藏、离线
- 首页一次性拉 2–3 MB JSON，需要瘦身但不想上构建工具

## 硬约束（先对齐再动手）
- 纯原生 HTML/CSS/JS。**禁** React/Vue/打包器/外部 CDN——交付给客户或演示的产物，双击即可跑、离线不塌。
- localStorage 键统一前缀（如 `aifv2_`），一个前缀就能看出这些键属于谁。
- 主色禁蓝。深灰 + 米白 + 一个强调色（暗红 `#C00000` / 墨绿 `#14614E`），不堆渐变。
- 移动优先：390px 宽必须完美显示，再向上自适应。
- 大文件不内嵌：数据走相对路径 `fetch('api/banks')`，绝不把几 MB 题目塞进 HTML。

## 交付步骤

### 1. 数据分层（先分层再写界面）
| 层 | 接口 | 体积 | 用途 |
|---|---|---|---|
| 元信息 | `GET api/banks?meta=1` → `{v, banks:[{k,name,count,hash}]}` | 几 KB | 版本号驱动缓存，题库没变不重下 |
| 单库精简 | `GET api/banks?bank=a&lite=1` | 180–340 KB（gzip 半数以下） | 首屏可答 |
| 逐题解析 | `GET api/explain?bank=a&ids=1,2,3`（ids ≤ 50，超限 400） | 按需几 KB | 点开才拉 |
| 参考表等公共字典 | 独立 `GET api/refs` | 30 KB | 异步补，不阻塞首题 |

体积数字**必须脚本实测**后写进 `spec/`，禁口头值。同一份题库「单库」和「三库合计」能差 2 倍，先定义口径再争论。字段白名单、负数断言见 `references/api-layering.md`。

### 2. 业务内核双端同源
判分/计分/排序这类核心逻辑抽成 UMD 单文件（`web/quiz-core.js`）：H5 用 `<script>`、小程序 `require`、Node 测试 `require` 共用一份。
- UMD 里**只用 `globalThis`**，别用 `this`——严格模式和 ESM 下 `this` 是 undefined。
- 内核抽出来后，拿全量数据跑新旧实现逐题 diff，**diff 必须为 0** 才允许切换。这是「重构不改行为」的唯一证据。
- 每题型至少 3 条 golden 用例进 `test/`，用 `node --test`。

### 3. 接口契约测试写在 curl 脚本里
`test/contract.sh` 用 curl + python 解析，**必带负数断言**：不存在的库→404、超量 ids→400、无 token→401、生产模式不回验证码。正向断言永远能过，负向才抓回归。

### 4. 服务端生产化（口令登录是零成本主路径）

短信验证码在零费用前提下接不通，所以**手机号 + 自设口令**是主登录路径，验证码只作为开发模式下的旁路。口令即找回凭证：登录时未注册则自动注册，之后同号同口令换设备即可拉回进度。
- SQLite（标准库零依赖）+ WAL + `busy_timeout` + 每线程连接 + 全局写锁，否则 `ThreadingHTTPServer` 并发写偶发 `database is locked`。进度表按 `ts` 水位后写覆盖，**不要用条数/最大值合并**，否则错题永远移不出去。
- 口令 PBKDF2-HMAC-SHA256 20 万轮 + 16B 盐；token 只存 `sha256`；TTL 滑动 30 天。
- **登录必须限流**：高迭代 KDF 约 100–200ms CPU，10 个并发就打满——不限流则「防爆破措施自己变成 DoS」。`Semaphore(3–4)` + 连续失败 5 次锁 300s，失败计数落库。
- `DEV_MODE` 一律读环境变量、默认 0；开发码回显只允许本地。
- systemd `Restart=always`：验收标准是 `kill -9` 后旧 token 仍 200、进度一条不少。

### 5. 离线（Service Worker）
- **外壳走 network-first（stale-while-revalidate），不是 cache-first**。外壳 cache-first 最省流量，代价是改完前端老用户永远拿不到新版：页面不报错、按钮点不动、点了像没反应，排查时极易误判成业务 bug（甚至去翻登录逻辑）。断网兜底靠 fetch 失败后 `caches.match(req)` 回落，离线一样可用。
- 改前端必 bump SW 版本号（`aifv2-shell-v3` → `v4`），`activate` 里删旧 cache 并 `clients.claim()`；`index.html` 注册时加 `{updateViaCache:'none'}`，否则浏览器按 HTTP 缓存缓存 sw.js 本身，版本号都送不到。
- 题库接口 network-first，断网落缓存。
- `/api/auth/*`、`/api/progress` **永不缓存**——登录态和进度进缓存等于串号。
- 深链离线兜底 `caches.match('index.html')`。
- 验收三件套：飞行模式能接着答、冷启动 3 秒内出题、Lighthouse 可安装。**外加一条**：改完前端用无头浏览器 dump-dom 抓线上页，比对本地与公网 `app.js`/`index.html` 字节数一致，证明用户跑的是新版。

### 6. 多端同步（换设备接着答）
进度写入契约：端上每次改动作答/收藏都盖 `__ts`（毫秒）随进度一起落 localStorage，防抖 1.5s 静默 `POST api/progress {bank, progress, ts}`；服务端按库存 `updated_at` 水位，**只接受 ts 更新的写入**，更旧的返 `{ok:true, applied:false}`；前端见到 `applied:false` 立刻反向 `GET api/progress` 拉服务端，绝不用旧档盖新档。
- 冷启动若有登录态，先 `GET api/progress`，逐库比较本地 `__ts` 与 `updated[k]`，只有服务端更新才覆盖 localStorage。
- 未登录一律不发进度请求（省掉必然 401 的往返），本地答题零影响，断网照答。
- 口令忘了的兜底是纯前端 base64 进度码（导出/导入，本地已有记录不覆盖），换机找回不依赖短信。
- 验收序列必须全跑：A 登录写入 → B 同号同口令登录拉到 → B 回写 → A 复查见新记录 → 带陈旧 ts 硬写回 `applied:false` → 未登录 `GET` 回 401。契约与脚本片段见 `references/multi-device-sync.md`。
- 只给旧离线单文件页补同步、保留它的原登录与渲染时，走注入路线（清旧块 → 插带标记新块 → `node --check` → 线上 `grep -c` 复核），步骤与坑见 `references/legacy-page-sync-injection.md`。

**旧页面要同步，别换页**：用户认的是老单文件页和旧登录（`liujl` + 原密码），换新前端等于让人重学一遍。做法是往老 HTML 里幂等注入一个版本化同步块，答题逻辑一行不动：
- 同步块带版本标记（`AIF_SYNC_V3`），插在 `</body>` 前；重注入前用正则清掉所有旧块 `AIF_SYNC_V\d`，否则多个块同时写 localStorage、同时 push，进度互相踩。
- 注入前按时间戳备份原文件；注入后把 `<script>` 段抽出来单独 `node --check`——几 MB 的单行 HTML 语法错在浏览器里只表现为白屏，看不出原因。
- 守卫写全：`if (typeof AUTH==='undefined' || typeof store!=='function' || typeof BKEYS==='undefined') return;`，`file:` 协议直接退出。
- 老页面的库没有 `__ts`，**禁用服务端水位覆盖式合并**——那会拿旧档盖掉「做得最多」的那台。改成逐题并集（只增不减）：顺序必须是「先 pull → 并集 → 再 push」，任何一端的单向写入都丢进度。
- 共用同步账号上线前**删掉自己造的测试行**（先快照 DB），否则真实设备的进度会和合成数据混成基线。
- 角落加个 ☁ 托盘显示「本机 N 题 / 云端 M 题」，本机多于云端就自动推成基线；用户能自己看见生效，比藏在后台的定时器可信。
- 合并代码与注入后三件套核验见 `references/multi-device-sync.md`。

### 7. 验收（HTTP 200 ≠ 页面对）
1. 本地/公网跑契约脚本 + 回归脚本，全 PASS。
2. 无头浏览器 `--dump-dom` 断言关键节点存在且有文本（题干、选项数、进度文本），再 390×844 截图。脚本：`scripts/dom-verify.sh`。
3. **截图必须人眼或 vision 复核**。字节数和 200 状态码都看不出「选项只显示一个汉字」这类错。

## 踩过的坑（每条都是真金白银）
- **服务端瘦身后渲染层炸**：lite 把 `o` 从对象数组压成字符串数组，渲染层仍写 `opt[0]`，对字符串取 `[0]` 得到首字符——选项显示成「根」「用」。加一层文本兼容函数（`optText`），两种形态都认，别只在服务端改或只在客户端改。
- **瘦身白名单要带特例**：个别题型（无选项的步骤/匹配题）`o`、`a` 全空，题干和答案全在 `p` 这种特殊字段里。按通用白名单剥掉就是白卡。裁剪按「渲染必需」判，不按「体积」判。
- **`[hidden]` 会被类的 `display` 覆盖**：给 `.modal{display:grid}` 后，元素带 `hidden` 仍然显示，冷启动全屏遮罩盖住整页。全局补 `[hidden]{display:none !important}`。
- **反向代理子路径丢 query string**：nginx `proxy_pass http://127.0.0.1:8787$1;` 里一旦出现变量就不透传参数，`?meta=1` 永远返回全量。必须写 `$1$is_args$args`（裸路径同样要补）。
- **`BaseHTTPRequestHandler` 没有 `do_HEAD`**：HEAD 直接 501，监控和 CF 探测会误判站点故障。加 `do_HEAD` 转 `do_GET` 并在发送处短路 body。
- **契约断言别用 grep 判字段**：`grep '"s"'` 会命中字符串内容里的字母，误报瘦身失败。用 Python `json.loads` 后按题级 key 判。
- **服务进程自重启**：在 gateway 终端里 `systemctl restart` 会要交互认证。取 `systemctl show -p MainPID --value <svc>` 后 `kill <pid>`，靠 `Restart=always` 拉起；重启后先打 `/api/health` 再跑回归。
- **无头 chrome 在 arm64 上的路径**是 `chromium-*/chrome-linux-arm64/chrome`，不是 `chrome-linux/chrome`；用 `chrome-linux*/chrome` 通配，别写死。
- **别 `pkill -f '<自己的脚本名>'`**：匹配到当前 shell 一起杀掉（exit -15）。按端口 `ss -lntp` 或 systemd MainPID 精确取 PID。
- **「点按钮没反应」先测命中，再改逻辑**：对每个热区跑 `document.elementFromPoint(cx, cy).id`，确认没被遮罩/浮动层盖住——元素在 DOM 里存在 ≠ 可点击。命中正常再去查接口和状态分支，省掉一轮盲改。
- **登录失败要能区分原因**：未注册和口令错误返同一句 401 文案，用户只会得出「页面坏了」。后端未注册时回 `401 {code:'not_registered'}`，前端收到该码就用同一口令自动注册并登录（幂等），比让用户先找「注册」按钮少一层流失。
- **界面上不留必然失败的路径**：零成本方案没有短信通道时，登录卡里验证码那一整行必须按 `/api/health` 的 `dev` 标志隐藏。留着必然超时、必然收不到码的按钮，用户会判定为故障。
- **脚本 curl 打 Cloudflare 会返 403 `error code: 1010`**：CF 直接拦无 User-Agent 的请求，浏览器访问却正常。验证公网接口时带 `-A 'Mozilla/5.0'`，否则会把「WAF 拦截」误判成「接口挂了」。
- **验证码/限流会把真人挡在门外**：用户连错 5 次即锁 300s，且库里可能压根没这个号。排障顺序是先查 `users` 有没有该手机号、再查 `login_fails.locked_until`，确认后手动清锁，别先怀疑前端。

- **升级代码后公网还是旧版，先查挂载路径指向哪个服务**：公网子路径（如 `/aif/`）由 nginx 或隧道 ingress 转发，可能仍挂在另一个进程或另一份静态目录上——本地服务升级 ≠ 用户拿到新版。动手前先 `grep` 一遍 `sites-enabled` 与隧道 `ingress` 里该 path 的 `proxy_pass`/`root`，改完打印公网首页标题与 `app.js` 字节数，跟本地逐个比对。
- **剥前缀代理到「以根路径提供 API + 静态」的服务**：`location /aif/ { rewrite ^/aif/(.*)$ /$1 break; proxy_pass http://127.0.0.1:8787; }`。`proxy_pass` 不带变量时不需要 `$is_args$args`（带变量才有 query 丢失坑，见上），另补 `location = /aif { return 301 /aif/; }`，少斜杠时不会落到 `location /` 那个分支。
- **备份文件留在 `sites-enabled/` 里会被通配加载**：`include sites-enabled/*` 把 `.bak-*` 也吃进去，出现 `conflicting server name`、同一端口多个 server 块抢口。nginx 备份一律挪到 `/etc/nginx/backups/`，改完 `nginx -t` 再 reload。
- **无 SW 的静态老页也会被手机缓存**：在对应 `location` 里加 `add_header Cache-Control "no-cache, must-revalidate";`，然后用 `curl -sI` 看响应头有没有出去——用户手机上跑的是缓存旧页，会把「同步没生效」误判成代码问题。
- **换挂载路径等于换 Service Worker 作用域**：老作用域的 SW 不会自动退场，复核新版要在全新会话（清站点数据或无痕窗口）跑，否则看到的是旧外壳。
- **旧入口是资产，别默默 404**：已发出去的长短链可能被收藏、转发、写进群里。切新版时根路径保留老版或显式 301 到新版，把"切不切根路径"当成一个要问用户的问题，而不是顺手改掉。

## 明确做不到（提前告知，别让用户等）
- 不验证题库/数据本身的正确性，只保证新旧判分逻辑一致。
- 小程序端仅在主体、备案、类目、版权四道闸门全绿后才开；H5+PWA 不依赖任何审批，先上线。
- 免费单机无 SLA。
