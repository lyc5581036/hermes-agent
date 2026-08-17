# 体质周报造假 → 真交互改造（2026-08-17）

**error_key:** 报告编造对比 / records 数据复制 / 用户质疑"你的依据呢"
**source:** 体质-每周提醒 (30acac824ab5) → tcm_health.py
**resolved_count:** 1

## 问题
cron 推送的体质周报声称"本周和上周完全持平""分数没动说明光看不练没效果"。
用户质疑：没问过我本周状态，凭什么说相同？依据是什么？

## 根因
1. records.json 里 14 条记录分数全一样（阳虚75/气虚58.3/痰湿58.3/湿热33.3）——
   只有第一条 6/29 是用户真实答题（full 模式），其余全是 cron 跑 `advice` 模式复制旧分数存出来的假记录
2. `advice` 模式：读 records[-1] 分数 → 生成建议 → **save_record 又存一条相同分数** = 造假记录
3. cron agent 看到两条相同记录 → 脑补"持平/趋势"结论 = 编造
4. 脚本原有 `quick` 模式是半成品：只 print 问题、没实现交互，cron 只能走 advice

## 修复（三处）
1. **advice 模式去掉 save_record**——不再制造假"新记录"，records.json 只存真实评估
2. **quick 模式改为出题**：输出 5 个自查问题（大便/脚汗/招蚊子/睡眠/小肚子）+ 当前分数
3. **新增 apply 模式**：接收用户 y/n 回答 → 按 SYMPTOM_CHECK 映射减分 → 重建 main_types/tendencies → save_record
   ```bash
   python3 tcm_health.py quick                      # 出题（cron 推送用）
   python3 tcm_health.py apply y n n y n            # 收答案更新分数
   ```
4. **cron 更新**：prompt 只推问题、禁止编造答案/自己更新分数；attach_to_session=true 支持用户回复延续会话

## 症状→体质映射（SYMPTOM_CHECK）
| 问题 | 体质 | 改善(n)时减分 |
|:-----|:-----|:-------------|
| s1 大便还偏稀？ | 痰湿 | 4 |
| s2 脚汗/脚臭改善？ | 湿热 | 4 |
| s3 还招蚊子？ | 湿热 | 3 |
| s4 睡眠变好？ | 气虚 | 3 |
| s5 小肚子小了？ | 痰湿 | 4 |

## 验证
`apply y n y y n`（s2/s5 改善）→ 湿热 33→29↓、痰湿 58→54↓，记录正常保存。
测试后需手动删除测试生成的假记录，恢复真实数据。

## 教训
任何"每周报告"类 cron：分数/状态必须来自用户真实输入，否则就是编造。
用户对"没问我就说变化"零容忍。
