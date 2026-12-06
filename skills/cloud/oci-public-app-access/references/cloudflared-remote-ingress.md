# 改远程下发（token 驱动）隧道的 ingress —— Cloudflare API 配方

当 `cloudflared` 的 ExecStart 是 `tunnel run --token ...` / `--token-file ...`，ingress 由 Cloudflare 侧保存，本地 `config.yml` 被忽略。用 API 直接读写。

## 1. 找 token

按优先级找环境变量：`CLOUDFLARE_API_TOKEN` / `CF_API_TOKEN` / `CLOUDFLARE_API_KEY`（全局 key 需配 `CLOUDFLARE_EMAIL`）。

| 前缀 | 类型 | 备注 |
|---|---|---|
| `cfut` | Account-scoped tunnel token（53 字符） | 可读写隧道配置，**不能**建 DNS 记录 |
| 长 JWT | API Token | 权限取决于创建时勾选 |
| `cfk...`/全局 key | Global API Key | 走 `X-Auth-Email` + `X-Auth-Key` 头 |

只打印 `len` 与 `prefix`，绝不回显 token 值。

## 2. 读当前配置（先 GET，别盲写）

```bash
curl -sS -H "Authorization: Bearer $TOKEN" \
  "https://api.cloudflare.com/client/v4/accounts/$ACCOUNT_ID/cfd_tunnel/$TUNNEL_ID/configurations" \
  | python3 -c "import sys,json;d=json.load(sys.stdin);print(d['success']);print(json.dumps(d['result']['config']['ingress'],ensure_ascii=False,indent=1))"
```

GET 会返回 `source: cloudflare`、`version` 和完整 ingress 数组。**永远基于 GET 回来的数组改，不要凭记忆重建**——远程配置里常有别人加过的 hostname（codebuddy、aif 之类），覆盖式提交会把它们删掉。

## 3. 写回（PUT 整份 ingress）

```python
import json, os, urllib.request
acc, tid, tok = os.environ['ACC'], os.environ['TUNNEL_ID'], os.environ['TOKEN']
url = f"https://api.cloudflare.com/client/v4/accounts/{acc}/cfd_tunnel/{tid}/configurations"
ingress = [
    {"hostname": "example.com", "path": "^/wecom/callback.*", "service": "http://127.0.0.1:8645"},
    {"hostname": "example.com", "path": "^/aif(/.*)?$",     "service": "http://127.0.0.1:8081"},
    {"hostname": "example.com", "service": "http://127.0.0.1:3000"},
    {"service": "http_status:404"},
]
body = json.dumps({"config": {"ingress": ingress, "warp-routing": {"enabled": False}}}).encode()
req = urllib.request.Request(url, data=body, method="PUT",
      headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json"})
print(json.load(urllib.request.urlopen(req))["success"])
```

`ingress` 里 `path` 规则必须排在无 path 的兜底规则**之前**；最后一条必须是 `{"service": "http_status:404"}`。

## 4. 生效与验证

- 不需要重启 cloudflared：远程配置改动由 tunnel 主动拉取，通常数秒内生效；若 30s 内不通再 `systemctl restart cloudflared`。
- 验证顺序固定：本地 `curl 127.0.0.1:<port>` → 公网 `curl -A '<浏览器UA>'` → `md5sum` 比对内容。跳过第一步会把 nginx 问题误判成隧道问题。

## 5. 常见失败

| 返回 | 原因 |
|---|---|
| `Authentication error (10000)` | token 缺该资源权限（DNS 记录需 `Zone.DNS:Edit`，token 类 `cfut` 一定没有） |
| 公网 530 / `error code: 1033` | 没有健康 tunnel 连接，回到 `journalctl -u cloudflared` |
| 公网 404 + 本地 200 | ingress 顺序错，path 规则被兜底吃掉 |
| 域名 NXDOMAIN | DNS 记录根本不存在，隧道配置再对也没用 |
