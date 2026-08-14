# GitHub 热搜/趋势周报脚本

基于 GitHub Trending 的 AI+Java 趋势监控脚本，用于 Hermes cron 定时推送。

## 文件
- github_trending.py — 趋势抓取+相关性分级（🔥强相关/👀关注/📌参考/❌无关）
- gh_weekly_combined.sh — 周报入口（cron 周一 9:00）
- gh_monthly.sh — 月报入口（cron 每月 1 号 9:00）

## 特性
- 抓取 github.com/trending（周榜/月榜）
- 用户画像相关性评估（AI/Java/后端）
- 3 次重试 + 指数退避 + 代理兜底（2026-08-10 加固）
