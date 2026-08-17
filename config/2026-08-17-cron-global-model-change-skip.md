# Cron job 因模型配置漂移被跳过（2026-08-17）

## 背景
全局切换了大模型（deepseek → 火山引擎 custom）后，旧的 cron job "表达训练-每日练习" 失败：
```
⚠️ Cron '表达训练-每日练习' failed: Skipped to prevent unintended spend: global inference config drifted since this job was created (provider 'deepseek' -> 'custom'; model 'deepseek-v4-flash' -> 'ark-code-latest')
```

## 根因
Hermes 有安全机制：**如果全局 provider/model 跟 cron job 记录的不一致，会跳过执行**，目的是防止你不知情的情况下浪费 token（比如原来用 flash 便宜，现在换成 pro 贵）。

## 处理
1. 更新 cron job，**去掉了写死的 provider/model**，让它用全局当前配置
2. 这样以后全局切换模型，所有 cron job 自动跟着切，不会再因为配置漂移被跳过
3. 如果想要某个 cron job 固定用某个模型，保留写死就行，安全机制正常工作

## 结论
- 这是 Hermes 的安全保护，不是 bug，提示合理
- 修复后今晚 20:00 就能正常出题了
- 以后全局切模型，记得把旧 cron job 更新去掉固定配置，否则还会被拦
