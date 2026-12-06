# 多端进度同步：契约与验收

## 数据结构
端上每个库一份进度，写进 localStorage 时同步盖时间戳：

```json
{"ans": {"101": {"sel":[0],"ok":1}, "102": {"ok":0}}, "fav": [101], "__ts": 1796478258000}
```

`__ts` 用毫秒（`Date.now()`）。服务端存秒，落库时转换，别两边混用单位。

## 接口

| 方法 | 路径 | 鉴权 | 说明 |
|---|---|---|---|
| POST | `api/auth/register` | - | `{phone, password}` → `{token, user}` |
| POST | `api/auth/login` | - | 未注册回 `401 {code:'not_registered'}`，端上同口令自动注册再登录 |
| GET | `api/auth/me` | Bearer | 静默探测登录态 |
| GET | `api/progress` | Bearer | `{ok, progress:{bank:...}, updated:{bank:秒水位}}` |
| POST | `api/progress` | Bearer | `{bank, progress, ts}` → `{ok, applied}` |

`applied:false` 的含义是「服务端有一条比你新的」，不是错误；端上收到就必须反向拉取。

## 服务端写入规则

```python
row = c.execute("SELECT updated_at FROM progress WHERE phone=? AND bank=?", (phone, bank)).fetchone()
if row and float(row["updated_at"] or 0) > tsv:
    return False          # 旧档不许盖新档
c.execute("INSERT OR REPLACE INTO progress(phone, bank, data, updated_at) VALUES(?,?,?,?)", ...)
return True
```

- 不用「记录条数取大」或「逐题 merge」代替水位：条数只增不减，错题永远移不出去。
- 老客户端不带 ts（tsv<=0）当现在处理，永远可写，避免升级期全员写不进去。
- 单库数据脏（`json.loads` 抛异常）只跳该库并 continue，不能让一条坏行拖挂整个 `GET`。

## 前端两条路径

```js
function scheduleSync() { clearTimeout(syncTimer); syncTimer = setTimeout(syncProgressNow, 1500); }

function syncProgressNow() {
  if (!lsGet(LS.token, null)) return;                 // 未登录不发请求
  apiFetch('api/progress', { method:'POST',
    body: JSON.stringify({ bank: bankKey, progress: progress, ts: progress.__ts || Date.now() })})
  .then(r => r.json())
  .then(d => { if (d && d.applied === false) pullServerProgress(); })  // 服务端新则反拉
  .catch(() => {});                                   // 静默失败，本地进度已在，不阻塞答题
}

function pullServerProgress() {
  if (!lsGet(LS.token, null)) return;
  apiFetch('api/progress').then(r => r.json()).then(d => {
    if (!d || !d.ok) return;
    Object.keys(d.progress || {}).forEach(k => {
      if (!DATA.B[k]) return;                         // 端上没这个库就跳过，不凭空造
      const local = lsGet(LS.prog(k), null) || { ans:{}, fav:[] };
      if ((local.__ts || 0) >= (d.updated[k] || 0)) return;   // 本地更新就不覆盖
      const p = d.progress[k] || local;
      p.__ts = d.updated[k] || Date.now();
      lsSet(LS.prog(k), p);
    });
    progress = loadProgress();
  }).catch(() => {});                                 // 拉取失败就用本地，绝不阻塞答题
}
```

## 验收序列（curl，真跑不许口述）

```bash
B=https://<host>/aif
tok=$(curl -s -X POST $B/api/auth/register -H 'Content-Type: application/json' \
  -d '{"phone":"13800138001","password":"test1234"}' | python3 -c 'import sys,json;print(json.load(sys.stdin)["token"])')

# A 端写入 101/102 + 收藏 101
curl -s -X POST $B/api/progress -H "Authorization: Bearer $tok" -H 'Content-Type: application/json' \
  -d '{"bank":"a","progress":{"ans":{"101":{"ok":1},"102":{"ok":0}},"fav":[101]},"ts":<now_ms>}'
# → {"ok":true,"applied":true}

# B 端拉取：ans 应有 101/102，fav 应有 101
curl -s $B/api/progress -H "Authorization: Bearer $tok"

# B 端补写 103 + 收藏 102，A 端复查应看到三条
# 带陈旧 ts 硬写 → 必须 {"applied":false}，复查数据未变
# 不带 Bearer 拉取 → 401
```

断言清单：写入 applied true / 跨端可见 / 反写后双方一致 / 陈旧水位被拒 / 未登录 401。少一条都不算验完。

## 上线时的入口切换

- 子路径挂到根路径服务：`location /aif/ { rewrite ^/aif/(.*)$ /$1 break; proxy_pass http://127.0.0.1:8787; proxy_set_header Host $host; }`
- 少斜杠 301：`location = /aif { return 301 /aif/; }`
- 根路径继续回旧静态版，保住已发出的链接；要不要切根路径问用户，别自己决定。
- 改完 `nginx -t && nginx -s reload`，再打公网 `/aif/api/health`、`/aif/api/progress`（应 401）、首页标题三项核对。
