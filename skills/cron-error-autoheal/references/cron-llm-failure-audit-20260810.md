# Cron LLM 调用失败 — 多维度审计记录（2026-08-10）

**error_key:** provider timeout / idle for 600s / waiting for non-streaming API response / rc=28
**source:** GitHub周报 (dfd6008d5985), Hermes版本检查 (fe21c6582d3a), 体质提醒 (30acac824ab5)
**resolved_count:** 3

## 完整根因链（多轮审计确认）

1. **表面**：cron 报 "provider timeout. Fallback chain exhausted"
2. **实际错误**：`Cron job idle for 600s (limit 600s) — waiting for non-streaming API response`
   → 不是 deepseek 报错，是 Hermes 的 cron inactivity 超时（600s）先触发
3. **为什么卡 600s**：单请求超时未配置（providers: {}），请求挂起只能靠 cron 兜底
4. **为什么重试无效**：`api_max_retries: 3` 短间隔（5s/10s/20s），故障窗口几分钟则全部撞死；
   长退避表（30/60/90/120s）是死代码——只对 Z.AI 429 生效，且默认 ceiling 走不到
5. **为什么现在又恢复**：瞬时网络/API 抖动，几分钟后正常（实测 0.157s）

## 关键结论

- **不是 deepseek 持续故障**，是调用机制缺陷：
  a. 单请求超时未配置 → 挂起只能靠 cron 600s 兜底
  b. 重试全是短间隔，无"延迟重试"覆盖分钟级故障窗口
  c. cron agent 上下文过大（工具定义几十个）→ 请求体量大
- **自检盲区**：provider 挂时 agent 起不来，异常检测无法执行

## 修复方案（已实施）

| 修复 | 位置 | 状态 |
|:-----|:-----|:------|
| enabled_toolsets=["terminal"] | 两个失败 cron | ✅ 已改 |
| api_max_retries 3→6 | config.yaml | ✅ 已改 |
| providers.deepseek.request_timeout_seconds=240 | config.yaml | ✅ 已改 |
| providers.deepseek.stale_timeout_seconds=240 | config.yaml | ✅ 已改 |
| HERMES_CRON_TIMEOUT=900 | .env（重启生效） | ✅ 已写 |
| github_trending.py 重试+退避+代理 | 脚本 | ✅ 已改 |
| tcm_health.py timeout 30→120 | 脚本 | ✅ 已改 |
| API_SERVER_ENABLED=0 | .env | ✅ 已改 |

## 其他发现（第二轮审计）

1. **API_SERVER_KEY 弱（10字符）** → 已禁用 API server（用户未使用）
2. **fallback 同源**：GEMINI 被墙、KIMI_CN key 无效 → 无法配真 fallback
3. **GITHUB_TOKEN 401**：token 过期，GitHub API 不可用（需用户更新）
4. **GitHub 网页被墙**：github.com/raw 超时，trending 需代理（ghproxy 不支持动态页，r.jina.ai 也被墙）

## 验证方法

修复后 30 分钟跑验证 cron：能推送任何内容（即使脚本失败的报告）= LLM 环节修复成功。
