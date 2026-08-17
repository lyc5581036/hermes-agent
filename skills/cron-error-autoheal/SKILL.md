---
name: cron-error-autoheal
description: 定时任务推送前异常检测 + 自动修复 + 知识库沉淀
---

# 定时任务异常检测自动修复流程

## 触发条件
每次 cron job 执行后、推送内容给用户之前。

## 检测步骤

1. **检查执行结果**
   - 脚本 exit_code 是否为 0
   - 输出中是否包含 ERROR / Traceback / TimeoutError / Failed 等关键词
   - 输出是否为空或明显不完整

2. **查重：是否已知异常**
   - 搜索技能库中是否已有该错误特征码/错误关键字的处理方案
   - 如果有 → 直接按已知方案修复，不走 LLM
   - 如果没有 → 走第 3 步

3. **分析根因 + 修复**
   - 用模型分析错误原因
   - 尝试修复：重试、改参数、切 API、降级方案等
   - 修复成功 → 推送内容 + 开头注明「⚠️ 本次推送触发了异常自动修复」
   - 修复失败 → 告知用户具体问题 + 建议操作

## 根因分析铁律（用户明确要求）

1. **错误消息先读原文，不信表面**。`provider timeout / Fallback chain was exhausted` 这类消息**不一定是 provider 故障**——先去 cron output 目录看完整错误（`~/.hermes/cron/output/<job_id>/`），常见陷阱：
   - `Cron job idle for 600s (limit 600s)` = Hermes 自己的 inactivity 超时杀掉了任务，不是 provider 报错
   - "waiting for non-streaming API response" = 请求发出后一直没响应被兜底杀
2. **不接受"瞬时故障/网络抖动"这类模糊解释**。用户会质疑：如果真瞬时，几秒后的重试就该成功。全失败说明要么故障持续了几分钟，要么是请求路径本身的问题。必须给精确根因。
3. **用证据链说话**，按顺序查：
   ```
   ① cron output 目录 → 读错误原文
   ② curl 直测 provider 可用性（对比当前是否恢复）
   ③ config.yaml → model / fallback_providers（看 fallback 是否同 provider）
   ④ .env → 有哪些 provider key
   ⑤ 代码/重试策略（retry_utils.py 等）→ 重试间隔、超时阈值
   ⑥ 时间吻合分析：重试次数 × 单请求超时 ≈ 是否撞上 cron inactivity 上限
   ```
4. **重试机制认知**（避免误判）：
   - `api_max_retries: 3` 默认是短间隔（~5s/10s/20s），对"卡死/持续无响应"的请求无效——重试走同一条坏路径
   - 长退避表（30s/60s/90s/120s）在默认配置下是死代码，且常只对特定 provider 生效
   - 单请求超时（如 120s）× 尝试次数可能正好撞上 cron 600s inactivity 上限 → 表现为"provider timeout"实际是本地超时链
   - 修复方向按优先级：精简 cron 上下文（如不注入 AGENTS.md）> 调大单请求超时 > 加不同 provider fallback > 失败后手动补跑
5. **enabled_toolsets 是精简 cron 上下文的第一手段**（2026-08-10 实战验证）：
   - cronjob 工具支持 `enabled_toolsets` 参数，只加载指定工具集，几十个工具定义砍到 1-2 个，输入 token 大幅下降
   - 纯跑脚本的任务用 `enabled_toolsets=["terminal"]` 即可（周报/版本检查这类）
   - 需要搜索的加 `"web"`，以此类推——**只带需求相关的工具，不要把全部上下文丢进去**（用户原话要求）
   - 同时注意 cron 任务不要设 workdir 指向含 AGENTS.md 的目录（如 hermes-agent 仓库），否则注入 7 万+ 字符
6. **单请求超时配置**（config.yaml 不能直接改，用 hermes config set）：
   ```bash
   hermes config set providers.deepseek.request_timeout_seconds 240
   hermes config set providers.deepseek.stale_timeout_seconds 240
   # providers 默认 {} 时 = 无单请求超时，请求挂起只能靠 cron inactivity 兜底（600s）——必须显式配置
   ```
7. **重试次数调大**：`hermes config set agent.api_max_retries 6`（3→6，配合 jittered_backoff 覆盖约 4.5 分钟）
8. **cron inactivity 超时**：`HERMES_CRON_TIMEOUT=900` 写入 ~/.hermes/.env（默认 600s，重启 gateway 生效；从 gateway 内重启会断会话，写 .env 后下次自然重启生效）

## 报告内容真实性铁律（用户质疑后固化，2026-08-17）

1. **没有用户本周真实输入，禁止编造"对比/持平/趋势"结论**。cron agent 看到 records 里两条相同分数就脑补"本周和上周完全持平""分数没动说明光看不练"——这是编造，用户会问"你都没问我，你的依据呢"。
2. **判断数据是否真实采集**：脚本是读了用户主动提交的数据，还是复制旧数据？判断方法：检查 records/数据文件的写入路径——`full` 模式（用户答题）才产生真实评估；`advice` 模式只读旧数据。
3. **修复模式**（体质周报实战）：把"只读旧数据生成建议"改成"真实交互"：
   - 脚本加 `quick` 模式：输出 N 个自查问题给用户
   - 脚本加 `apply` 模式：接收用户 y/n 回答 → 按映射更新分数 → 保存记录
   - cron 只推问题，禁止自己编答案、自己更新分数
   - `advice` 模式不再 save_record（避免制造假"新记录"）
4. **定时任务推送前检查清单**：除了 exit_code/报错关键词，还要检查**输出是否有真实数据支撑**——没有用户输入的报告要注明"基于 XX 评估"，不得声称"本周实测"。

## 错误特征库
   - 每次成功修复后，用 `skill_manage action='write_file'` 将异常处理记录追加到技能的 `references/` 目录下
   - 记录格式：
     ```yaml
     error_key: <错误关键字或特征码>
     source: <哪个 cron / 哪个脚本>
     root_cause: <根因>
     fix: <修复方案>
     discovered: <日期>
     resolved_count: <已成功处理次数>
     ```

## 错误特征库

存放位置：`skill_manage action='write_file' name='cron-error-autoheal' file_path='references/{error_key}.md'`
