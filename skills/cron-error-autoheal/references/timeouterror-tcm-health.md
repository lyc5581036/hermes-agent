# TimeoutError — 体质提醒 AI 建议生成超时

**error_key:** TimeoutError
**source:** tcm_health.py (体质-每周提醒 cron)
**first_seen:** 2026-07-27
**last_seen:** 2026-08-01
**resolved_count:** 2

## 2026-08-01 处理记录
月度复查 cron（agent 模式）运行时检测到 07-27 09:51 记录的 advice 字段为 TimeoutError 失败占位。直接运行 `python3 tcm_health.py advice` 重新生成，DeepSeek 调用成功（约 90 秒内），写入 2026-08-01 10:08 新记录，建议完整（3245 字符）。验证：exit_code=0，无 ERROR/Timeout 关键字。

## 根因
tcm_health.py 脚本内部调用 LLM API 生成「体质建议」时超时（TimeoutError）。脚本是 no_agent 模式，异常直接打印到 stdout 被原样推送。

## 修复方案
将 cron 从 no_agent 模式切换为 agent 模式。脚本仍然运行并提供数据，但 agent 会：
1. 检测到输出中包含错误信息
2. 自行调用 LLM 重新生成体质建议
3. 整合完整报告后推送给用户
4. 开头标注异常自动修复提示

## 配置变更
```
no_agent: true → false
prompt: 运行脚本 tcm_health.py 获取体质数据...
```
