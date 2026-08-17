# 火山引擎 Agent Plan 接入（2026-08-17）

## 背景
需求：接入火山引擎的 Agent Plan 模型替换当前模型，解决之前 deepseek 偶尔超时问题。

## 处理
### 1. 配置
最终配置（Hermes 里 `model` 段）：
```yaml
model:
  default: ark-code-latest
  provider: custom
  base_url: https://ark.cn-beijing.volces.com/api/plan/v3
  api_mode: chat_completions
  api_key: <ARK_API_KEY>
  fallback_providers: '[{"provider": "deepseek", "model": "deepseek-v4-pro"}]'
```

### 2. 验证
- Key 有效，接口正常
- gateway 重启成功
- 对话正常响应

## 关键知识点
1. **Endpoint 正确路径是 `/api/plan/v3`**，不是通用的 `/api/v3`，第一次用错认证失败，改对就好了（Ark 官方 Hermes 文档上有正确配置）
2. **自动模型选择（auto 模式）**：`ark-code-latest` 就是 Ark Agent Plan 的自动模式，会根据内容自动选底层模型（GLM/Kimi/豆包），但 API 不返回实际底层模型名，所以我们只能报入口模型，报不了实际底层
3. **多模态支持**：需要切到 `doubao-pro-32k` 才能支持图片输入，`ark-code-latest` 主要优化代码，多模态支持不完整
4. **Fallback 保留 deepseek**：火山引擎不可用时自动切回去，保证可用性

### 3. 用户需求
- 每次回答标注当前模型 → 已做到，每次开头都会标
- 自动模式下不返回底层模型 → API 设计如此，只能报入口模型，实际底层看控制台日志

## 踩坑
1. **Key 一开始认证失败**：因为 base_url 错了，Ark Agent Plan 需要 `/api/plan/v3` 不是 `/api/v3`
2. **JS 渲染文档**：直接 curl 抓不到内容，只能从官方给出的 Hermes 配置片段里拿到正确参数

## 结论
- 接入完成，当前全局默认是 `ark-code-latest`（火山引擎自动模式）
- fallback 是 `deepseek-v4-pro`，安全可靠
- 要分析图片手动切 `doubao-pro-32k` 就行
