#!/usr/bin/env python3
"""
TCM Constitution Health Advisor
基于《中医体质分类与判定》(ZYYXH/T157-2009) 国家标准
- 体质评估（完整 27 题 / 快速复查）
- DeepSeek 个性化建议（饮品/饮食/忌口/运动）
- 体质变化追踪
"""

import json
import os
import sys
from datetime import datetime

# ─── 9 种体质枚举 ───
PING_HE = "PingHe"   # 平和质
QI_XU   = "QiXu"     # 气虚质
YANG_XU = "YangXu"   # 阳虚质
YIN_XU  = "YinXu"    # 阴虚质
TAN_SHI = "TanShi"   # 痰湿质
SHI_RE  = "ShiRe"    # 湿热质
XUE_YU  = "XueYu"    # 血瘀质
QI_YU   = "QiYu"     # 气郁质
TE_BING = "TeBing"   # 特禀质

ALL_TYPES = [PING_HE, QI_XU, YANG_XU, YIN_XU, TAN_SHI, SHI_RE, XUE_YU, QI_YU, TE_BING]

CONSTITUTION_NAMES = {
    PING_HE: "平和质",
    QI_XU:   "气虚质",
    YANG_XU: "阳虚质",
    YIN_XU:  "阴虚质",
    TAN_SHI: "痰湿质",
    SHI_RE:  "湿热质",
    XUE_YU:  "血瘀质",
    QI_YU:   "气郁质",
    TE_BING: "特禀质",
}

CONSTITUTION_DESC = {
    PING_HE: "体质平和，阴阳气血调和。面色红润，精力充沛，睡眠良好，适应能力强。",
    QI_XU:   "元气不足。容易疲乏，气短，自汗，肌肉松软，性格内向，易感冒。",
    YANG_XU: "阳气不足，以畏寒怕冷为主要特征。手脚冰凉，喜热饮食，精神不振。",
    YIN_XU:  "阴液亏少，以口燥咽干、手足心热为主要特征。性情急躁，外向好动。",
    TAN_SHI: "痰湿凝聚。体形肥胖，腹部肥满，口黏苔腻，面部油脂较多。",
    SHI_RE:  "湿热内蕴。面垢油光，易生痤疮，口苦口臭，身重困倦，性情急躁。",
    XUE_YU:  "血行不畅。肤色晦暗，色素沉着，容易出现瘀斑，口唇黯淡。",
    QI_YU:   "气机郁滞。神情抑郁，忧虑脆弱，经常叹气，肋骨部位胀痛。",
    TE_BING: "先天失常，以生理缺陷、过敏反应等为主要特征。易患哮喘、荨麻疹。",
}

# ─── 27 道标准问卷（基于 ZYYXH/T157-2009）───
QUESTIONS = [
    # 气虚质
    {"id": 1,  "type": QI_XU,   "text": "您容易疲乏或气短吗？",
     "explain": "疲乏：精神疲惫，全身乏力。气短：呼吸短促，接不上气。"},
    {"id": 2,  "type": QI_XU,   "text": "您容易感冒吗？",
     "explain": "指每年感冒次数较多，或者感冒后不容易好。"},
    {"id": 3,  "type": QI_XU,   "text": "您活动量稍大就容易出汗吗？",
     "explain": "指非因天气炎热、衣被过厚或剧烈活动而容易出汗（自汗）。"},
    # 阳虚质
    {"id": 4,  "type": YANG_XU, "text": "您手脚平时经常发凉吗？",
     "explain": "指手足温度明显低于常人，或感觉冰凉。"},
    {"id": 5,  "type": YANG_XU, "text": "您吃凉的东西会感到胃部不舒服吗？",
     "explain": "指进食生冷食物或饮料后，容易出现胃痛、腹胀或拉肚子。"},
    {"id": 6,  "type": YANG_XU, "text": "您比一般人更怕冷吗？",
     "explain": "在同样的温度下，比周围人穿得厚，或更不耐寒。"},
    # 阴虚质
    {"id": 7,  "type": YIN_XU,  "text": "您感到手心脚心发热吗？",
     "explain": "自觉手心、脚心发烫，有时伴有胸口烦热。"},
    {"id": 8,  "type": YIN_XU,  "text": "您感到口干咽燥吗？",
     "explain": "经常感觉口渴，或者喉咙干涩。"},
    {"id": 9,  "type": YIN_XU,  "text": "您经常大便干燥吗？",
     "explain": "指大便干结，排便困难。"},
    # 痰湿质
    {"id": 10, "type": TAN_SHI, "text": "您感到胸闷或腹部胀满吗？",
     "explain": "自觉胸部憋闷，甚至呼吸不畅；或腹部胀满不适。"},
    {"id": 11, "type": TAN_SHI, "text": "您感到痰多吗？",
     "explain": "指咽喉部经常有痰，或感觉喉咙不清爽。"},
    {"id": 12, "type": TAN_SHI, "text": "您觉得身体沉重不轻松吗？",
     "explain": "感觉身体沉重，懒得动弹，像穿了湿衣服一样。"},
    # 湿热质
    {"id": 13, "type": SHI_RE,  "text": "您面部鼻部有油腻感吗？",
     "explain": "指面部油脂分泌旺盛，洗脸后不久又油光满面。"},
    {"id": 14, "type": SHI_RE,  "text": "您易生痤疮或疮疖吗？",
     "explain": "指面部或背部容易出现红肿疼痛的痘痘或脓包。"},
    {"id": 15, "type": SHI_RE,  "text": "您常感到口苦吗？",
     "explain": "指口中有苦味，早晨起床时尤为明显。"},
    # 血瘀质
    {"id": 16, "type": XUE_YU,  "text": "您的皮肤晦暗或有色斑吗？",
     "explain": "指面色发暗无光泽，或眼眶周围发黑，或面部有褐斑。"},
    {"id": 17, "type": XUE_YU,  "text": "您身上容易出现淤青吗？",
     "explain": "指不知不觉中皮肤出现青紫斑块，或轻微磕碰后易留淤青。"},
    {"id": 18, "type": XUE_YU,  "text": "您容易健忘吗？",
     "explain": "指近期记忆力减退，刚刚做过的事或说过的话转头就忘。"},
    # 气郁质
    {"id": 19, "type": QI_YU,   "text": "您经常感到闷闷不乐吗？",
     "explain": "指情绪低落，心情不愉快，或容易焦虑。"},
    {"id": 20, "type": QI_YU,   "text": "您经常无意识叹气吗？",
     "explain": "指经常不自觉地长出气（叹气），感觉这样舒服一些。"},
    {"id": 21, "type": QI_YU,   "text": "您感到两胁（肋骨侧）胀痛吗？",
     "explain": "指胸廓两侧（肋骨部位）感觉胀满、疼痛或不适。"},
    # 特禀质
    {"id": 22, "type": TE_BING, "text": "您没有感冒时也容易打喷嚏、流鼻涕吗？",
     "explain": "指过敏性鼻炎症状，接触粉尘、冷空气等易发作。"},
    {"id": 23, "type": TE_BING, "text": "您的皮肤容易起荨麻疹吗？",
     "explain": "指皮肤容易出现风团（风疹块），瘙痒剧烈。"},
    {"id": 24, "type": TE_BING, "text": "您对花粉、季节或某种食物过敏吗？",
     "explain": "指已知的过敏源，如花粉症、海鲜过敏等。"},
    # 平和质
    {"id": 25, "type": PING_HE, "text": "您平时精力充沛吗？",
     "explain": "指精神饱满，充满活力，不觉得疲累。"},
    {"id": 26, "type": PING_HE, "text": "您睡眠质量好吗？",
     "explain": "指入睡容易，夜间梦少，醒后头脑清醒。"},
    {"id": 27, "type": PING_HE, "text": "您胃口好吗？",
     "explain": "指食欲正常，进食津津有味。"},
]

# 答案选项
ANSWER_OPTIONS = [
    (1, "没有（根本不）"),
    (2, "很少（有一点）"),
    (3, "有时（有些）"),
    (4, "经常（相当）"),
    (5, "总是（非常）"),
]


# ─── 评分引擎 ───
def calculate(answers: dict[int, int]) -> dict:
    """
    输入：{question_id: score}，score 1-5
    返回：{type: {"score": 标准化得分, "raw": 原始分, "count": 题数}}
    """
    scores = {t: {"raw": 0, "count": 0} for t in ALL_TYPES}
    for q in QUESTIONS:
        s = answers.get(q["id"])
        if s and 1 <= s <= 5:
            scores[q["type"]]["raw"] += s
            scores[q["type"]]["count"] += 1

    results = {}
    for t in ALL_TYPES:
        d = scores[t]
        if d["count"] > 0:
            # 标准化得分 = (原始分 - 题数) / (题数 × 4) × 100
            std = round(((d["raw"] - d["count"]) / (d["count"] * 4)) * 100, 1)
        else:
            std = 0
        results[t] = {"score": std, "raw": d["raw"], "count": d["count"]}

    # 判定主要体质 + 倾向
    patho = {t: r for t, r in results.items() if t != PING_HE}
    main_types, tendencies = [], []

    for t, r in sorted(patho.items(), key=lambda x: -x[1]["score"]):
        if r["score"] >= 40:
            main_types.append(t)
        elif r["score"] >= 30:
            tendencies.append(t)

    # 平和质判定
    ph = results[PING_HE]
    max_patho = max((r["score"] for r in patho.values()), default=0)
    if ph["score"] >= 60 and max_patho < 30:
        main_types.insert(0, PING_HE)

    if not main_types and not tendencies:
        main_types = [PING_HE]

    return {
        "results": results,
        "main_types": main_types,
        "tendencies": tendencies,
    }


# ─── DeepSeek 建议生成 ───
def call_deepseek(prompt: str) -> str:
    """调用 DeepSeek API 生成建议"""
    import urllib.request
    import urllib.error

    # 从 .env 读 API Key
    env_path = os.path.expanduser("~/.hermes/.env")
    api_key = None
    if os.path.exists(env_path):
        with open(env_path) as f:
            for line in f:
                line = line.strip()
                if line.startswith("DEEPSEEK_API_KEY="):
                    api_key = line.split("=", 1)[1].strip().strip('"').strip("'")
                    break

    if not api_key:
        return "⚠️ 未找到 DeepSeek API Key，跳过 AI 建议。"

    data = json.dumps({
        "model": "deepseek-chat",
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 2500,
        "temperature": 0.7,
        "stream": False,
    }).encode()

    req = urllib.request.Request(
        "https://api.deepseek.com/v1/chat/completions",
        data=data,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
    )

    # 带重试
    max_retries = 3
    for attempt in range(max_retries):
        try:
            resp = urllib.request.urlopen(req, timeout=120)
            result = json.loads(resp.read().decode())
            return result["choices"][0]["message"]["content"]
        except (urllib.error.URLError, OSError, json.JSONDecodeError, KeyError) as e:
            if attempt < max_retries - 1:
                import time
                time.sleep(2 * (attempt + 1))
                continue
            return f"⚠️ AI 建议生成失败（{type(e).__name__}），稍后重试。"


def build_advice_prompt(assessment: dict, user_info: dict) -> str:
    """构建 DeepSeek prompt"""
    results = assessment["results"]
    main_names = [CONSTITUTION_NAMES[t] for t in assessment["main_types"]]
    tendency_names = [CONSTITUTION_NAMES[t] for t in assessment["tendencies"]]
    score_lines = "\n".join(
        f"- {CONSTITUTION_NAMES[t]}: {r['score']}分"
        for t, r in sorted(results.items(), key=lambda x: -x[1]["score"])
    )

    return f"""你是一位专业的中医健康顾问。请根据以下用户信息，给出详细、可执行的日常生活建议。

## 用户体质
主要体质：{', '.join(main_names)}
倾向体质：{', '.join(tendency_names) if tendency_names else '无'}

## 体质详细得分
{score_lines}

## 用户背景
- 身高：{user_info.get('height', '178')}cm，体重：{user_info.get('weight', '73.5')}kg
- 年龄：{user_info.get('age', '30')}岁（{datetime.now().year - 1996}岁）
- 性别：男
- 当前季节：{'夏季' if datetime.now().month in [6,7,8] else '春季' if datetime.now().month in [3,4,5] else '秋季' if datetime.now().month in [9,10,11] else '冬季'}（{datetime.now().month}月）
- 饮食：吃食堂，不能自己做饭
- 作息：9:00-12:30 / 14:00-18:30 工作，常加班到20-21点
- 目标：减掉小肚子（向心性肥胖），改善睡眠质量
- 已知症状：大便偏稀、脚汗脚臭、容易招蚊子、深睡片段化

## 请从以下四个方面给出建议

### 1️⃣ 喝什么（饮品推荐）
结合当前季节和他的体质，推荐 2-3 种最适合他喝的饮品。
要求：食堂/宿舍能搞定，不需要特殊器具。明确什么不能喝（忌口冷饮等）。

### 2️⃣ 吃什么（饮食建议）
结合吃食堂的现实条件，给出具体的点餐策略：
- 每餐应该多选什么菜
- 应该避开什么菜
- 三餐搭配原则

### 3️⃣ 忌口清单
明确列出他必须避免或少吃的食物/饮品类别，以及为什么（结合体质解释）。

### 4️⃣ 怎么锻炼
结合他的工作时间（常加班到20-21点），给出：
- 适合的运动类型和强度
- 每周频率建议
- 注意事项（比如脾虚者不宜过度出汗等）
- 宿舍就能做的运动

请用中文，语气亲切接地气，每条建议给具体理由，不要只给结论。"""


# ─── 数据持久化 ───
DATA_DIR = os.path.expanduser("~/.hermes/data/tcm")
DATA_FILE = os.path.join(DATA_DIR, "records.json")


def load_records() -> list:
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE) as f:
            return json.load(f)
    return []


def save_record(assessment: dict, advice: str = ""):
    os.makedirs(DATA_DIR, exist_ok=True)
    records = load_records()
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    record = {
        "date": now,
        "season": "夏季" if datetime.now().month in [6,7,8] else "春季" if datetime.now().month in [3,4,5] else "秋季" if datetime.now().month in [9,10,11] else "冬季",
        "assessment": {
            "main_types": [CONSTITUTION_NAMES[t] for t in assessment["main_types"]],
            "tendencies": [CONSTITUTION_NAMES[t] for t in assessment["tendencies"]],
            "scores": {CONSTITUTION_NAMES[t]: r["score"] for t, r in assessment["results"].items()},
        },
        "advice": advice,
    }
    records.append(record)
    with open(DATA_FILE, "w") as f:
        json.dump(records, f, ensure_ascii=False, indent=2)

    # 打印趋势
    if len(records) >= 2:
        last = records[-2]["assessment"]["scores"]
        current = record["assessment"]["scores"]
        print("\n📊 体质变化趋势（与上次对比）：")
        for name in [CONSTITUTION_NAMES[t] for t in ALL_TYPES]:
            if name in last and name in current:
                diff = current[name] - last[name]
                arrow = "↑" if diff > 0 else "↓" if diff < 0 else "→"
                if abs(diff) >= 0.1:
                    print(f"   {name}: {last[name]:.1f} → {current[name]:.1f} {arrow}")


def print_trend():
    """打印历史趋势"""
    records = load_records()
    if len(records) < 2:
        print("（暂无足够数据对比趋势，至少需要2次记录）")
        return

    print(f"\n📈 体质趋势总览（共 {len(records)} 次记录）")
    for r in records:
        scores = r["assessment"]["scores"]
        top_types = [k for k, v in sorted(scores.items(), key=lambda x: -x[1])[:3]]
        print(f"  {r['date']} [{r['season']}] → 主要: {', '.join(top_types[:2])}")
    print()


# ─── 快速复查（基于已知体质，只问关键问题）───
QUICK_CHECK_QUESTIONS = {
    # 对于脾虚湿盛+阳气浮越的用户，最需要关注这几项
    YANG_XU: [5, 6],    # 吃凉的不舒服、怕冷
    TAN_SHI: [10, 12],  # 胸闷腹胀、身体沉重
    QI_XU:   [1, 3],    # 疲乏气短、自汗
}

# 症状自查 → 体质分数调整映射（y=还有问题，n=改善了）
# key -> (体质type, 改善时减分)
SYMPTOM_CHECK = [
    {"id": "s1", "text": "大便是否还偏稀？", "key": "stool",
     "type": TAN_SHI, "improve": 4},
    {"id": "s2", "text": "脚汗/脚臭有没有改善？", "key": "foot_sweat",
     "type": SHI_RE, "improve": 4},
    {"id": "s3", "text": "最近还招蚊子吗？", "key": "mosquito",
     "type": SHI_RE, "improve": 3},
    {"id": "s4", "text": "睡眠质量有没有变好？", "key": "sleep",
     "type": QI_XU, "improve": 3},
    {"id": "s5", "text": "小肚子感觉小了没？", "key": "belly",
     "type": TAN_SHI, "improve": 4},
]


def mode_quick_questions():
    """输出每周自查问题（cron 推送用）"""
    records = load_records()
    if not records:
        print("⚠️ 还没有评估记录，先跑一次 full 完成首次评估。")
        return
    latest = records[-1]["assessment"]["scores"]
    print("📋 体质周查 · 5 个问题")
    print("-" * 30)
    print("（回答 y = 还有这个问题 / n = 改善了）")
    print()
    for q in SYMPTOM_CHECK:
        print(f"{q['id']}. {q['text']}  (y/n)")
    print()
    print("直接把答案发给我，例如：y n n y n")
    print("我会更新你的体质分数并给本周建议。")
    print()
    print("📊 当前分数：", end="")
    top = sorted(latest.items(), key=lambda x: -x[1])[:3]
    print(" / ".join(f"{k}{v:.0f}" for k, v in top))


def mode_apply_answers(answers: str):
    """根据用户 y/n 回答更新最新评估分数并保存记录"""
    records = load_records()
    if not records:
        print("⚠️ 还没有评估记录。")
        return

    # 解析答案: 支持 "y n n y n" 或 "y,n,n,y,n" 或 "yynnyn"
    raw = answers.strip().lower().replace(",", " ").replace("，", " ")
    tokens = [t for t in raw.split() if t in ("y", "n", "是", "否", "没", "有", "改善了", "没有")]
    # 兼容 "yynnyn" 连续串
    if len(raw) >= 5 and all(c in "yn" for c in raw):
        tokens = [c for c in raw]

    if not tokens:
        print("⚠️ 无法解析答案，请用 y/n 回答，例如：y n n y n")
        return

    latest = records[-1]["assessment"]
    scores = dict(latest["scores"])
    changes = []

    for i, q in enumerate(SYMPTOM_CHECK):
        if i >= len(tokens):
            break
        ans = tokens[i]
        improved = ans in ("n", "否", "没", "没有")
        if improved:
            old = scores.get(CONSTITUTION_NAMES[q["type"]], 0)
            new = max(0, old - q["improve"])
            scores[CONSTITUTION_NAMES[q["type"]]] = new
            changes.append(f"{CONSTITUTION_NAMES[q['type']]} {old:.0f}→{new:.0f}↓")

    # 重建 assessment（main_types/tendencies 依据新分数）
    name_to_type = {v: k for k, v in CONSTITUTION_NAMES.items()}
    rev_results = {}
    for name in CONSTITUTION_NAMES.values():
        rev_results[name_to_type[name]] = {
            "score": scores.get(name, 0), "raw": 0, "count": 0
        }
    new_assessment = {
        "results": rev_results,
        "main_types": [],
        "tendencies": [],
    }
    patho = {t: r for t, r in rev_results.items() if t != PING_HE}
    for t, r in sorted(patho.items(), key=lambda x: -x[1]["score"]):
        if r["score"] >= 40:
            new_assessment["main_types"].append(t)
        elif r["score"] >= 30:
            new_assessment["tendencies"].append(t)
    if not new_assessment["main_types"] and not new_assessment["tendencies"]:
        new_assessment["main_types"] = [PING_HE]

    save_record(new_assessment)

    print("✅ 分数已更新（基于你的回答）：")
    for c in changes:
        print(f"  {c}")
    print()
    print("📊 当前主要体质：", ", ".join(CONSTITUTION_NAMES[t] for t in new_assessment["main_types"]))
    if new_assessment["tendencies"]:
        print("   倾向体质：", ", ".join(CONSTITUTION_NAMES[t] for t in new_assessment["tendencies"]))


# ─── 命令行入口 ───
def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "advice"

    if mode == "full":
        # 完整评估（需要交互输入，通常由 Hermes agent 代为处理）
        print("TCM 体质完整评估")
        print("=" * 40)
        print("请对以下问题回答 1~5：")
        for score, label in ANSWER_OPTIONS:
            print(f"  {score} = {label}")
        print()

        answers = {}
        for q in QUESTIONS:
            while True:
                try:
                    ans = int(input(f"Q{q['id']}. {q['text']}\n（{q['explain']}）\n> "))
                    if 1 <= ans <= 5:
                        answers[q["id"]] = ans
                        break
                    print("请输入 1~5")
                except (ValueError, EOFError):
                    print("输入无效")

        assessment = calculate(answers)

        print("\n" + "=" * 40)
        print("📋 评估结果")
        print("=" * 40)
        print(f"主要体质：{', '.join(CONSTITUTION_NAMES[t] for t in assessment['main_types'])}")
        if assessment['tendencies']:
            print(f"倾向体质：{', '.join(CONSTITUTION_NAMES[t] for t in assessment['tendencies'])}")
        print()
        for t in ALL_TYPES:
            r = assessment["results"][t]
            bar = "█" * int(r["score"] / 5)
            print(f"  {CONSTITUTION_NAMES[t]:6s} {r['score']:5.1f}分 {bar}")

        save_record(assessment)
        print(f"\n✅ 结果已保存到 {DATA_FILE}")

    elif mode == "advice":
        # 读取最近评估生成建议（不重复保存记录，避免制造假"新评估"）
        records = load_records()
        if not records:
            print("⚠️ 还没有评估记录，请先运行 full 模式完成首次评估。")
            return

        latest = records[-1]["assessment"]
        # 把中文名转回 type key
        name_to_type = {v: k for k, v in CONSTITUTION_NAMES.items()}
        rev_results = {}
        for name in CONSTITUTION_NAMES.values():
            if name in latest["scores"]:
                rev_results[name_to_type[name]] = {
                    "score": latest["scores"][name], "raw": 0, "count": 0
                }

        assessment = {
            "results": rev_results,
            "main_types": [name_to_type[n] for n in latest["main_types"] if n in name_to_type],
            "tendencies": [name_to_type[n] for n in latest["tendencies"] if n in name_to_type],
        }

        user_info = {
            "height": "178", "weight": "73.5", "age": "30"
        }

        prompt = build_advice_prompt(assessment, user_info)
        advice = call_deepseek(prompt)

        # 定时模式检测：非终端 = cron 投递
        is_cron = not hasattr(sys.stdout, 'isatty') or not sys.stdout.isatty()
        if is_cron:
            # 去掉开头可能的问候段落，只保留核心建议
            lines = advice.strip().split("\n")
            # 找到第一个 ### 标题
            header_done = False
            output = []
            for line in lines:
                if line.startswith("###"):
                    header_done = True
                if header_done:
                    output.append(line)
            print("\n".join(output) if output else advice)
        else:
            print(advice)

    elif mode == "quick":
        # 每周自查：输出 5 个问题（由 cron 推送，用户回答后走 apply）
        mode_quick_questions()

    elif mode == "apply":
        # 应用用户 y/n 回答，更新分数
        answers = " ".join(sys.argv[2:]) if len(sys.argv) > 2 else ""
        if not answers:
            print("用法: python3 tcm_health.py apply y n n y n")
            return
        mode_apply_answers(answers)

    elif mode == "trend":
        print_trend()

    else:
        print("用法: python3 tcm_health.py [full|advice|quick|trend]")
        print("  full   - 完整体质评估（27题）")
        print("  advice - 根据最近评估生成建议")
        print("  quick  - 快速症状复查")
        print("  trend  - 查看体质变化趋势")


if __name__ == "__main__":
    main()
