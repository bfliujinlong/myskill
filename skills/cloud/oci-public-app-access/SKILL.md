---
name: oci-public-app-access
description: "Expose a local web app on OCI Always Free VM to the internet"
version: "1.0"
author: hermes-agent
license: MIT
platforms: [linux]
metadata:
  hermes:
    tags: [oci, networking, security-list, iptables, public-access]
    related_skills: [oci-always-free-ops, dsh-deploy]
---

# Public App Access on OCI Always Free VM

## When to use
- Deploy a web app (OpenMAIC, dsh, Node/Python service) on OCI Always Free VM
- App runs on localhost but `curl http://<public-ip>:<port>` times out or returns 000

## The three layers that must ALL pass

```
Browser → OCI Security List → Host iptables → App listen address
```

## Step 1: Find the security list

```bash
INSTANCE_OCID=<instance_ocid>
VNIC_OCID=$(oci compute vnic-attachment list --compartment-id <tid> --instance-id $INSTANCE_OCID --query 'data[0]."vnic-id"' --raw-output)
SUBNET_OCID=$(oci network vnic get --vnic-id $VNIC_OCID --query 'data."subnet-id"' --raw-output)
SL_OCID=$(oci network subnet get --subnet-id $SUBNET_OCID --query 'data."security-list-ids"[0]' --raw-output)
```

## Step 2: Check for NSG vs Security List

```bash
oci network subnet get --subnet-id $SUBNET_OCID | python3 -c "import sys,json;d=json.load(sys.stdin)['data'];print('NSGs:',d.get('nsg-ids',[]));print('SLs:',d.get('security-list-ids',[]))"
```
- If NSG: `oci network nsg rules add` (additive, safe)
- If Security List: `oci network security-list update --force` (replaces ALL rules)

## Step 3: Add the port

**Security List** (⚠️ include SSH 22 or you get locked out):
```bash
oci network security-list update \
  --security-list-id $SL_OCID \
  --ingress-security-rules '[{"protocol":6,"source":"0.0.0.0/0","tcp-options":{"destination-port-range":{"max":3000,"min":3000}}},{"protocol":6,"source":"0.0.0.0/0","tcp-options":{"destination-port-range":{"max":22,"min":22}}}]' \
  --force
```

**NSG** (additive):
```bash
oci network nsg rules add --nsg-id <nsg> --direction=INGRESS --protocol=6 --source=0.0.0.0/0 --destination-port-range=3000-3000
```

## Step 4: Open host iptables

```bash
sudo iptables -L INPUT -n --line-numbers
# Find the REJECT rule, insert BEFORE it
sudo iptables -I INPUT 4 -p tcp --dport 3000 -j ACCEPT
```

**Persist**: `sudo apt install iptables-persistent && sudo netfilter-persistent save`

## Step 5: Configure app listen address

| Scenario | Config |
|---|---|
| Direct access | `--host 0.0.0.0` |
| nginx proxy | App on `127.0.0.1:<port>`, nginx on `:80` |
| Cloudflare tunnel | No port opening, use tunnel URL |

**dsh specific**: change `--host 127.0.0.1` to `--host 0.0.0.0` + add `--trusted-host <public-ip>` in `/etc/systemd/system/dsh.service`

## Step 6: Verify

```bash
curl -s -o /dev/null -w "%{http_code}" http://<public-ip>:<port>/
# 200 = success; 000 = still blocked
```

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| Works locally, times out outside | iptables | Add rule before REJECT |
| HTTP 403 | Trust fence | Add IP to app's trusted-host |
| Connection refused | App not listening | Check `ss -tlnp` |

## Cloudflare named tunnel: expose any local HTTP service (webhooks, APIs, SMS forwarders)

Named tunnels can expose **any** local HTTP service — not just web apps. Used in this session to expose a Twilio SMS webhook forwarder:

```yaml
# /home/ubuntu/.cloudflared/config.yml
ingress:
  - hostname: sms.aihubcloud.cn
    service: http://127.0.0.1:9999
  - service: http_status:404
```

**先判断 ingress 来源——这一步决定后面所有改配置的动作是否有意义。** 看 `systemctl cat cloudflared | grep ExecStart`：

| ExecStart 形态 | ingress 实际来自 | 改哪里 |
|---|---|---|
| `tunnel run --token <...>` / `--token-file <...>` | **Cloudflare 控制台/API 远程下发** | 本地 `config.yml` 被彻底忽略，改文件必无效（表现为无论怎么重启都 530/502）。必须走 API，见 `references/cloudflared-remote-ingress.md` |
| `tunnel run <name>` / `--config <file>` | 本地配置文件 | 改文件 + `systemctl restart cloudflared` |

**ingress 顺序就是匹配优先级**：`path` 规则必须写在**同一个 hostname 的兜底规则之前**。兜底规则（无 path）先匹配，path 规则永远不命中——这是「配置看着写对了但 404/502」的头号原因。

改完本地配置（仅本地配置文件情形）重启：`sudo systemctl restart cloudflared.service`

Then external services (Twilio, Stripe, etc.) can send webhooks to `https://sms.aihubcloud.cn/` and the tunnel routes them to your local service.

**Requirements:**
- Domain must be on Cloudflare (aihubcloud.cn is)
- Tunnel must be running (`systemctl status cloudflared`)
- Local service must listen on the specified port

## Cloudflare quick tunnel (UNRELIABLE)

`cloudflared tunnel --url` often fails with ingress hostname conflict. Prefer:
1. Direct port access (this skill)
2. Named tunnel (`cloudflared run --token` + console config)
3. Quick tunnel after `rm -rf /etc/cloudflared /home/ubuntu/.cloudflared`

### Pitfall: quick tunnel DNS can go NXDOMAIN

After `cloudflared tunnel --url` registers a tunnel, `dig <url>` may still return NXDOMAIN for minutes, or indefinitely if Cloudflare rate-limited the account. Before troubleshooting the app, verify: `dig @1.1.1.1 <url> +short` — if empty, the tunnel URL itself is dead, not the app.

### Pitfall: stale cloudflared processes from prior sessions

Old quick tunnels (e.g. `--url http://127.0.0.1:3080`) started days ago can hold the tunnel DNS alive while a new one for a different port registers. Kill all cloudflared processes before starting a new one: `kill $(pgrep -f cloudflared) 2>/dev/null; sleep 2; cloudflared tunnel --url http://127.0.0.1:<port>`

### Pitfall: Next.js dev server HMR breaks over public IP

Next.js `next dev` relies on a WebSocket HMR connection (`/_next/webpack-hmr`). Over a public IP this WebSocket often stalls, leaving the page with `opacity:0` on all elements — HTML renders but UI stays blank. **Fix: build and run production mode:**
```bash
kill $(pgrep -f "next dev\|next-server\|pnpm dev") 2>/dev/null
pnpm build && PORT=3000 HOST=0.0.0.0 pnpm start
```
Production mode renders full HTML without WebSocket dependency.

## Pitfall: Cloudflare tunnel token 不完整导致认证失败

从 CF 控制台复制的 token 可能被截断（显示为 `cfut_ZSxy...`）。完整 token 应 184+ 字符（JWT 格式）。短 token 会导致 `Provided Tunnel token is not valid` 错误。

**验证**：`echo $TOKEN | wc -c` — 若 < 100，token 不完整，需重新从 CF 控制台 Copy token。

## Pitfall: systemd-resolved 不传播 Cloudflare NS

OCI VCN DNS (`169.254.169.254`) 可能未同步新域名的 NS 记录，导致本机 `dig example.com` 返回 NXDOMAIN，但外部 `dig @1.1.1.1 example.com` 正常。

**症状**：浏览器通过 CF 隧道访问正常，但本机服务间调用失败；`curl -sk https://domain` 返回 000。

**修复**：让 systemd-resolved 走 Cloudflare DNS 作为 fallback：
```bash
sudo mkdir -p /etc/systemd/resolved.conf.d
sudo tee /etc/systemd/resolved.conf.d/cf.conf << EOF
[Resolve]
DNS=1.1.1.1 1.0.0.1
FallbackDNS=169.254.169.254
DNSSEC=no
EOF
sudo systemctl restart systemd-resolved
```

## Pitfall: 530 + `error code: 1033` = 隧道没连上，别去查源站

`error code: 1033` 是 Cloudflare 的 Argo Tunnel 错误页：边缘收到请求但没有任何健康的 tunnel 连接。第一步永远是 `journalctl -u cloudflared -n 50 --no-pager`，两种典型：

| 日志 | 含义 | 修法 |
|---|---|---|
| `Failed to read token file: open /etc/cloudflared/token: no such file` | unit 指错 token 文件；`Restart=always` 把它变成无限重启循环（重启计数上万、CPU 空烧、机器被拖慢） | 改 unit 指向真实 token 文件，或 `systemctl disable --now` 掐掉循环 |
| unit 用 `--url http://127.0.0.1:80` | 那是 quick tunnel，临时隧道会过期 | 换成命名隧道 + `--token-file` |

反过来：公网返 **401/403 是好消息**，说明隧道通了、源站认证层活着。别把 401 当故障修。

## Pitfall: curl 默认 UA 被 Cloudflare 拦 403

公网复测必须带浏览器 UA：`curl -A 'Mozilla/5.0 ...' -o /dev/null -w '%{http_code} %{size_download}'`。若某子域 403 而本地端口直接 `curl 127.0.0.1:<port>` 返 200，先怀疑 CF 的 bot/WAF 规则，不要改源站。

## Pitfall: token 权限不足时加不了 DNS 记录

隧道能改（`cfd_tunnel/<id>/configurations` PUT 成功）不等于能建 DNS。缺 `Zone.DNS:Edit` 的 token 会在建记录时返回 `Authentication error (code 10000)`，与 zone 是否存在无关。独立子域需要用户自己在 CF 控制台加 CNAME `<sub>` → `<tunnel-id>.cfargotunnel.com 并开橙云代理，或换一个带 `Zone.DNS:Edit` 的 token。

## 静态单文件上线（题库 / 报告 / 单页 HTML）标准四步

1. 落盘 `/var/www/<name>/index.html`，`chmod 644`。
2. nginx 新 server 块：`listen 127.0.0.1:<port>; root /var/www/<name>; index index.html; location / { try_files $uri $uri/ /index.html; }` + gzip；`nginx -t` 通过后 `systemctl reload nginx`。nginx 之前是 inactive 就先 `systemctl enable --now nginx`。
3. 加 ingress `path: ^/<prefix>(/.*)?$` → 该端口，写在同 hostname 兜底规则之前（远程下发则走 API）。
4. 带浏览器 UA 从公网打 3 次取 http_code/size，并用 `md5sum` 比对线上文件与源文件逐字节一致——体积一致不等于内容一致（缓存/旧文件常同尺寸）。

## Pitfall: 双 cloudflared 冲突导致流量黑洞

旧 quick tunnel (`cloudflared tunnel --url`) 和新的 named tunnel (`cloudflared run --token`) 同时运行时，CF 边缘可能把流量路由到旧隧道（指向已失效的本地端口），导致域名返回 000。

**规则**：启动新隧道前，必须杀掉所有旧进程：
```bash
pkill -9 -f cloudflared 2>/dev/null; sleep 2
sudo systemctl disable cloudflared-dsh.service 2>/dev/null
sudo systemctl stop cloudflared-dsh.service 2>/dev/null
```

## Pitfall: Next.js dev 模式不适用于公共服务

`next dev` 依赖 WebSocket HMR，在公网 IP 或隧道后常导致页面 `opacity:0` 空白。

**规则**：公共服务必须用 production 模式：
```bash
# 构建
cd /app && npx next build
# 启动（systemd 管理）
ExecStart=/usr/bin/node /app/node_modules/next/dist/bin/next start -p 3000
```

## Pitfall: OpenMAIC TTS 配置需完整的环境变量

OpenMAIC 的 TTS 能力 (`/api/health` 中 `tts: true`) 需要以下环境变量全部设置：
```
TTS_OPENAI_API_KEY=<key>
TTS_OPENAI_BASE_URL=https://openrouter.ai/api/v1
TTS_OPENAI_MODELS=fish-audio/s2.1-pro-free:free
TTS_BROWSER_NATIVE_ENABLED=true
ASR_BROWSER_NATIVE_ENABLED=true
```

缺少任一变量会导致 `tts: false` 或喇叭灰色。

## Pitfall: Fish Audio TTS 需 response_format: 'mp3'

OpenMAIC 的 tts-providers.ts 中 OpenAI TTS 请求必须包含 `response_format: 'mp3'`，否则 fish-audio 返回原始 PCM 而非 MP3。

**修复位置**：`/data/OpenMAIC/lib/audio/tts-providers.ts` line 316

## Pitfall: OpenMAIC 进程无人看管导致频繁断线

直接 `nohup npx next start &` 启动后，进程崩溃不会自动重启；旧进程残留端口导致新进程 `EADDRINUSE`。

**规则**：必须用 systemd 服务管理：
```bash
sudo tee /etc/systemd/system/openmaic.service << 'EOF'
[Unit]
Description=OpenMAIC Web App
After=network.target

[Service]
Type=simple
User=ubuntu
WorkingDirectory=/data/OpenMAIC
Environment=NODE_ENV=production
Environment=PORT=3000
Environment=HOST=127.0.0.1
Environment=OPENAI_API_KEY=<key>
Environment=OPENAI_BASE_URL=https://api.mistral.ai/v1
Environment=OPENAI_MODELS=ministral-8b-2512
ExecStart=/usr/bin/node /data/OpenMAIC/node_modules/next/dist/bin/next start -p 3000
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF
sudo systemctl daemon-reload && sudo systemctl enable --now openmaic
```
