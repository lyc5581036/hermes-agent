# Cron 治理 + 体质交互脚本（2026-08-17）

本次 cron 体系故障修复与加固的记录：

## 文件
- scripts/tcm_health.py — 体质健康脚本（新增 quick/apply 交互模式，advice 不再伪造记录）
- skills/cron-modify-verify/ — 改完 cron 必验证的 skill（含原子操作铁律）
- skills/cron-error-autoheal/ — cron 异常自愈 skill（含两次审计知识库）

## 背景
- GitHub周报/版本检查 cron 因请求超时失败 → 根因：单请求超时未配置 + 重试全短间隔 + cron 上下文过大
- 修复：enabled_toolsets 限制工具集、api_max_retries 3→6、providers.deepseek 超时 240s、HERMES_CRON_TIMEOUT=900
- 体质周报原本伪造"每周持平"结论 → 改为真交互：每周问 5 个症状问题，基于回答更新分数
