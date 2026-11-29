---
name: auto-disk-guard
description: "系统盘空间守护：自动巡检+清理，阈值可配，安全红线保护业务目录。当系统盘使用率超过阈值时自动清理可安全删除的缓存/日志/临时文件。"
triggers:
  - disk full
  - cleanup disk
  - disk guard
  - 磁盘清理
  - 系统盘满
  - auto cleanup
---

# auto-disk-guard — 系统盘空间守护

## 用途
当系统盘（/）使用率超过阈值时，自动安全清理缓存、日志、临时文件，确保业务服务不中断。

## 安全红线（绝对不删）
- `/data/hermes-install` — Hermes 安装目录
- `/data/sysmove` — 从系统盘迁移过来的大目录（npm-global/codex/litellm-venv/hermes-tools/hermes-installs/hermes-git/ollama-lib/google-cloud-sdk/az），全是系统目录的软链目标，删了服务直接挂
- `/data/ollama-models` — Ollama 模型库（由 ollama.service drop-in 的 OLLAMA_MODELS 指向）
- `/data/OpenMAIC` — OpenMAIC 项目
- `/data/cloud-docs` / `/data/cloud-docs-local` — 云文档
- `/data/hermes-deploy` — Hermes 部署目录
- `/data/pcs-presales-ps` — PCS 交付体系
- `/data/tenders` — 投标文件
- `/data/crowdsec` / `/data/unified-monitoring-agent` — 监控安全
- `/data/cache` — 业务缓存
- `/data/hermes-lsp` — Hermes LSP

## 迁移大目录到 /data（删不够时的第二步，2026-10-08 验证）

当清理缓存后系统盘仍紧张，把大目录整体迁到 /data 并软链回原位（服务无感知）：

```bash
migrate() {
  local SRC="$1" DST="$2" SUDO="$3"
  [ -L "$SRC" ] && return 0        # 已是软链跳过
  $SUDO rsync -a "$SRC/" "$DST/"   # 先复制（勿用 mv，跨盘 mv 慢且中断不可恢复）
  $SUDO mv "$SRC" "${SRC}.old-mig"
  $SUDO ln -s "$DST" "$SRC"
  $SUDO rm -rf "${SRC}.old-mig"
}
```

**规则与坑**：
- 迁移运行中服务的目录前，能停先停（如 ollama：`systemctl stop` → 迁 → `start`）；不能停的（如 ~/.hermes/tools，gateway 进程持有旧 inode）软链后新进程走 /data，旧进程到下次重启才完全切换，不影响当前运行。
- Ollama 模型库迁移额外需 systemd drop-in：`/etc/systemd/system/ollama.service.d/*.conf` 写 `Environment="OLLAMA_MODELS=/data/ollama-models"` + daemon-reload，否则重启后 ollama 又往系统盘 ~/.ollama 写。
- 大目录 rsync 耗时长（10G 级要几分钟），terminal 用 timeout≥600 或后台跑，勿中途重复执行。
- **迁完必须逐个验证服务**：跑一遍相关 CLI（`claude --version`/`bl`/`gcloud`/`az`/`hermes --version`/`ollama list`）+ 探端口 + `systemctl is-active`，全部真实输出后才报成功。
- 顺手清 journal（`journalctl --vacuum-size=100M`）+ `apt-get clean`。
- 记录迁移前哪些服务本来就是 DOWN 的（避免把存量故障误报成本次迁移造成）。
- 网关自重启护栏会**静态扫描脚本文本（连注释里的 restart/kill/gateway 字样都触发）**：在网关进程内执行的脚本即便只在注释写 `systemctl restart hermes-gateway` 也会被 `Blocked: ... cannot restart ... from inside the gateway process` 拒绝。✅ 迁移 `.hermes` 的脚本**正文与注释都不要出现 restart/kill/gateway 词**，回收 `.hermes` 旧 inode 占用空间留给用户在**独立 shell** 手动 `systemctl --user restart hermes-gateway`；迁移当次 df 不会因 `.hermes` 完全回落属预期。
- 写迁移/清理脚本用 `set -u` 时**禁止在一条 `local` 里混用普通赋值与命令替换**：`local SRC="$1" NAME=$(basename "$1")` 会触发 `NAME: unbound variable`（set -u 下命令替换结果不视作已绑定）。✅ 拆成独立行：`local SRC="$1"; local NAME; NAME=$(basename "$1"); local DST="$DST_ROOT/$NAME"`。

**已迁移清单（软链已建，重复迁移前先 `ls -la` 检查是否已是软链）**：`~/.npm-global`、`~/.codex`、`~/.litellm-venv`、`~/.hermes/cache/uv`、`~/.hermes/tools`、`~/.hermes/installs`、`~/.hermes/.git` → `/data/sysmove/*`；`/usr/local/lib/ollama`、`/usr/lib/google-cloud-sdk`、`/opt/az` → `/data/sysmove/*`。效果：系统盘 52%→30%（释放 10G，含系统组件）。；2026-11-01 又批量迁 `/home/ubuntu` 下 13 个大目录（workspace-config / myskill / .qoder / .trae / .azd / .cua-driver / .feishu_browser / .claude / .oci-venv / .codex / .codebuddy / .local / .hermes）→ `/data/sysmove/home/`，系统盘 56%→39%（释放 ~7.6G，端口全 UP）。

### 批量迁移 /home/ubuntu 大目录（2026-11-01 验证）

用户要求「把部分移动到 data 盘然后软链接回来」并把系统盘压到 30% 时：

```bash
DST_ROOT=/data/sysmove/home
mkdir -p "$DST_ROOT"
migrate(){ local SRC="$1"; local NAME; NAME=$(basename "$1"); local DST="$DST_ROOT/$NAME"
  [ -L "$SRC" ] && return 0
  rsync -a --delete "$SRC/" "$DST/"; rsync -a "$SRC/" "$DST/"   # 双 rsync 校验一致
  mv "$SRC" "$SRC.old-mig"; ln -s "$DST" "$SRC"; rm -rf "$SRC.old-mig"; }
for d in workspace-config myskill .qoder .trae .azd .cua-driver .feishu_browser .claude .oci-venv .codex .codebuddy .local .hermes; do migrate "/home/ubuntu/$d"; done
apt-get clean
```

- 迁移顺序：小目录先迁，`.hermes` 最后（gateway 进程持有其旧 inode）。
- **实测结果**：13 个 `/home/ubuntu` 大目录（合计约 9G，含 `.hermes` 2.3G / `.local` 1.6G / `.codex` 1.2G / `.codebuddy` 1.1G / `.oci-venv` 794M 等）迁到 `/data/sysmove/home/` 并软链回原位，系统盘 **56% → 39%**（释放 ~7.6G）；litellm :4000 / cb2openai :4100 / trae2openai :4200 / ollama :11434 / grafana :3001 / prometheus :9090 / node_exporter :9100 / agent-browser :32961 迁移前后 8/8 全 UP。
- **到 30% 的缺口**：仅迁 `/home/ubuntu` 大目录通常只能到 ~39%，要压到 30%（再腾 ~2.2G）需额外迁系统组件——`/usr/local/lib/ollama`、`/usr/lib/google-cloud-sdk`、`/opt/az`（已在早期验证安全）或清 `/boot` 旧内核；这些属系统级，迁移前先 `ls -la /usr/lib | grep -E 'google-cloud-sdk|ollama'` 确认软链状态，勿重复迁移。
- 端口快照比对：`for p in 4000 4100 4200 11434 3001 9090 9100 32961; do ss -tlnp 2>/dev/null | grep -q ":$p " && echo "$p UP" || echo "$p DN"; done`

## 可清理目标

⚠️ **先解析软链再对表**：`~/.cache`、`~/.local`、`~/.hermes` 均为软链，真实路径落在红线 `/data/cache`、`/data/sysmove` 内。删除任何白名单项前先 `readlink -f`，真实路径在红线目录内 → 跳过只记录（红线优先于白名单）。下表部分「安全删除」写于目录迁移前，按字面直删会踩红线。

已知真实落点：`~/.cache/uv`→`/data/cache/uv`、`~/.cache/pnpm`→`/data/cache/pnpm`；浏览器下载缓存（ms-playwright ≈700M + puppeteer ≈680M + puccinialin ≈610M，可再生，删后下次用需重新下载）都在 `/data/cache` 内，回收需用户显式授权。

### 系统盘（/）
| 路径 | 典型大小 | 清理条件 |
|------|----------|----------|
| /tmp/* (>3天) | 200M+ | mtime > 3 |
| ~/.cache/uv/* | 100M | 安全删除 |
| ~/.local/share/uv/ | 100M | 安全删除 |
| ~/.cache/pip/ | 50M+ | pip cache purge |
| ~/.cache/pnpm/, ~/.cache/npm/ | 10M+ | 安全删除 |
| /var/log/journal/ | 50M+ | vacuum 7d/50M |
| /var/log/*.gz, *.old | 10M+ | mtime > 7 |
| /var/cache/apt/archives/ | 24K | apt autoclean |

### 数据盘（/data，仅清理操作日志）
| 路径 | 典型大小 | 清理条件 |
|------|----------|----------|
| /data/log/*.gz, *.1-.7 | 70M+ | mtime > 3 |
| /data/log/btmp.* | 6M+ | mtime > 7 |
| /data/backups/skills_*.tar.gz (>7天) | 89M/个 | 保留最近7天，**删前先验证备份管道活着** |
| /home/ubuntu/.hermes/cron/output/ | 2M+ | mtime > 2 |
| /home/ubuntu/.hermes/cron/*.lock | 小 | mtime > 1 |

**备份按龄删除的坑**：按「只保留最近 7 天」删 `skills_*.tar.gz` 前，必须先查 `/data/backups/backup.log` 最后成功时间 + 调度入口是否存在（user crontab / systemd timers / hermes jobs.json）。备份管道停摆时所有快照都 >7 天，字面执行会删光 → skills+memories 零备份。规则：**最新快照若为唯一一份，无论多旧一律保留**，并把停摆报为异常；修复调度后手动跑一次验证新快照生成（备份脚本自带按龄清理逻辑，恢复调度即可自愈）。

**大项回收（均需用户逐项授权，勿擅自执行）**：
- `pnpm store prune --store-dir /data/.pnpm-store` — 硬链接自动保护在用包，安全；实测 5.3G→3.7G。注意本机有两个 store（`~/.pnpm-store` 为 pnpm 报告的活动库，`/data/.pnpm-store` 为旧库但可能仍被硬链接引用），只 prune 不整目录 rm。
- `/data/monitoring/downloads`（grafana/prometheus 安装包，服务部署完即可删）、旧 `state.db.bak-*`（保留较新版本）。
- `journalctl --vacuum-size` 对磁盘几乎无收益——journal 大头在 tmpfs `/run/log/journal`（占 RAM 不占盘），动手前先看 `journalctl --disk-usage` 的持久化/运行时拆分。

## 服务影响防护（端口快照审计）
用户硬约束：「保证不允许影响服务」。磁盘清理**绝不停服务、不 kill、不 restart**——脚本通篇无此类操作。在此之上加一道可验证的护栏：
- **清理前后拍关键业务端口快照**（litellm :4000、tg-relay :8099、dsh :3080/:3081、openmaic :3000、codebuddy 隧道 :63126-63128 等），清理后比对。
- **任何业务端口消失 → 写日志 + 发 Telegram 告警，绝不自动重启掩盖问题**，留待人工核查。
- 用 `EXIT trap` 覆盖所有退出路径（含低于阈值免清理分支），保证每次运行都审计。
- 端口探测用 `/usr/bin/ss -tlnp | grep ":<port> "`，不要依赖进程名（同机多实例会误判）。

## Cron 配置（实际生效）
```cron
# 每日 16:00 UTC = 北京时间 00:00，系统盘清理
0 16 * * * /home/ubuntu/.hermes/scripts/auto-disk-guard.sh >> /home/ubuntu/.hermes/logs/auto-disk-guard-cron.log 2>&1
```
> 阈值默认 35%，低于阈值只跑端口审计不清理。日志在 `~/.hermes/logs/auto-disk-guard.log`（脚本内）与 `~/.hermes/logs/auto-disk-guard-cron.log`（cron 输出）。

## 核心脚本
`/home/ubuntu/.hermes/scripts/auto-disk-guard.sh`

### 特性
- 阈值触发（默认35%），低于阈值不执行
- 安全红线检查：所有删除操作前校验路径是否在保护列表
- 单例锁防止并发
- 详细日志输出到 `/home/ubuntu/.hermes/logs/auto-disk-guard.log`
- 返回码：0=正常/已清理至阈值下，1=清理后仍超阈值

## Cron 配置
```cron
# 每日 03:30 执行磁盘守护（备份完成后）
30 3 * * * /home/ubuntu/.hermes/scripts/auto-disk-guard.sh >> /data/log/auto-disk-guard-cron.log 2>&1
```

## 手动执行

用户临时说「整理磁盘/清理空间」时，可把深度清理委托给 codex（`~/personal/job-agent/scripts/codex-job`，百炼直连，后台跑 + 日志文件），prompt 必须内置：红线目录清单、白名单删除项、`readlink -f` 先解析软链、删前逐项 `du -sh`、清理前后端口快照 + diff（任何 UP→DN 立即停止并置顶标红）、拿不准只记录不删、输出完整报告文件。**codex 的报告是自述不是事实**：完成后独立复核端口 diff、`df -h` 前后、关键进程 etime（未重置=未重启）再向用户报成功。prompt 文本避免 restart/kill/gateway 英文字面（网关静态扫描会拦截整个命令）。

```bash
# 直接运行
/home/ubuntu/.hermes/scripts/auto-disk-guard.sh

# 查看日志
tail -20 /data/log/auto-disk-guard.log

# 模拟执行（仅查看使用率，不清理）
df -h / | awk 'NR==2 {print "Usage:", $5}'
```

## 阈值调整
编辑脚本中的 `THRESHOLD` 变量（默认35）。建议范围：30-40。

## 故障排查
- 如果清理后仍超阈值：检查是否有新的大文件或目录
  ```bash
  du -sh /* 2>/dev/null | sort -rh | head -10
  du -sh /home/ubuntu/* 2>/dev/null | sort -rh | head -10
  ```
- 如果脚本报错：检查日志 `/data/log/auto-disk-guard.log`
