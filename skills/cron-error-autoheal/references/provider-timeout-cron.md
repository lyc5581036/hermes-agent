# Provider Timeout / Fallback Chain Exhausted — Cron 失败

**error_key:** provider timeout / fallback chain exhausted / Fallback chain was exhausted or unavailable / Cron job idle for Ns
**source:** GitHub周报-AI+Java (dfd6008d5985), 2026-08-10
**resolved_count:** 1（2026-08-10 深入诊断修正）

## 表面错误 vs 真实错误

**表面（用户看到的）：**
```
⚠️ Cron 'GitHub周报-AI+Java' failed: provider timeout. Fallback chain was exhausted or unavailable.
```

**真实（cron output 原文）：**
```
TimeoutError: Cron job 'GitHub周报-AI+Java' idle for 600s (limit 600s) —
last activity: waiting for non-streaming API response
```

**关键教训：`provider timeout` 是 Hermes 自己的 cron inactivity 超时（默认 600s）强杀，不是 deepseek 报错。**
判断方法：错误里带 `idle for Ns (limit Ns)` 就是本地 inactivity 超时；`waiting for non-streaming API response` 说明请求发出后一直无响应。
⚠️ 早期把根因写成"deepseek 瞬时故障"是错的——用户实测 09:21 deepseek 0.157s 正常，推翻了这个结论。

## 时间吻合分析（为什么"重试也没用"）

```
主请求（deepseek-v4-flash）: 120s 超时 → 失败
重试1: 120s → 失败（累计 240s）
重试2: 120s → 失败（360s）
重试3: 120s → 失败（480s）
fallback（deepseek-v4-pro，同一 provider）: 120s → 失败（600s）
cron inactivity 超时 600s 触发 → 强杀 → 报 "provider timeout"
```

- 单请求超时 120s（agent/auxiliary_client.py，注释提及）
- api_max_retries: 3 + 1 次 fallback = 5 次尝试 × 120s ≈ 600s，正好撞上 cron 上限
- **重试走同一条坏路径**（同样的大请求上下文、同样的连接），所以全失败——不是"重试间隔太短"，是路径本身有问题

## 为什么 provider 实测正常但 cron 失败

09:21 手动 `curl https://api.deepseek.com/v1/models` 返回 200 / 0.157s。
差异在请求体量：cron agent 的系统提示注入 SOUL.md + 全部工具定义 + AGENTS.md（本仓库 ~7 万字符），上下文巨大；手动 curl 是空请求。大请求路径更易触发 provider 端超时/风控/限流。

## 诊断命令

```bash
# ① 看 cron 输出目录（真实错误在这里）
find ~/.hermes/cron/output/<job_id>/ -type f -mmin -180
cat ~/.hermes/cron/output/<job_id>/<最新文件>.md   # 找 "## Error" 段

# ② 直测 provider 可用性
date '+%Y-%m-%d %H:%M:%S'
curl -s --max-time 15 -o /dev/null -w "HTTP %{http_code} 耗时 %{time_total}s\n" \
  https://api.deepseek.com/v1/models \
  -H "Authorization: Bearer $(grep DEEPSEEK_API_KEY ~/.hermes/.env | cut -d= -f2)"

# ③ 看 model / fallback 配置（fallback 是否同一 provider）
grep -A 15 "^model:" ~/.hermes/config.yaml

# ④ 看有哪些 provider key
grep -oP '^[A-Z_]*(KEY|TOKEN|API)[A-Z_]*=' ~/.hermes/.env

# ⑤ 重试策略代码
agent/retry_utils.py   # jittered_backoff: 5s/10s/20s(+jitter)，默认 3 次
                        # 长退避表(30/60/90/120s)默认是死代码，且常只对特定 provider 生效
agent/auxiliary_client.py  # 单请求超时 120s 附近；SDK 内部重试被禁用(max_retries=0)，Hermes 自管重试

# ⑥ cron inactivity 超时
grep -n "HERMES_CRON_TIMEOUT" hermes-agent/cron/scheduler.py  # 默认 600s，可用 env 覆盖
```

## 修复方案（按优先级）

1. **精简 cron 上下文**：cron 任务不注入 AGENTS.md（可省 7 万字符），请求体量砍半，最可能治本
2. **调大单请求超时**：120s → 240s，避免正常大请求被误杀
3. **加不同 provider 的 fallback**：fallback 不要配同一 provider 的另一个模型（deepseek 挂则全挂）
4. **失败后手动补跑**：`cronjob action='run'`；脚本 raw 数据仍在 cron output 可人工加工
5. **考虑 HERMES_CRON_TIMEOUT=900**：给大请求缓冲（兜底，非治本）

## 配置位置
~/.hermes/config.yaml → model.fallback_providers
