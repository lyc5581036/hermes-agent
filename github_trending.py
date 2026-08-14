#!/usr/bin/env python3
"""
GitHub 趋势榜监控脚本 — 爬取 github.com/trending 获取本周/本月趋势项目
输出格式：项目名 | ⭐ Stars | 本周涨星 | 简介 | 语言
"""
import json
import re
import subprocess
import sys
from datetime import datetime


def fetch_page(url: str, max_retries: int = 3) -> str:
    """Fetch HTML page with retry + backoff + proxy fallback."""
    import time
    # Proxy fallback list (GitHub 直连不稳定，国内服务器走代理)
    proxies = [
        None,  # 直连优先
        "https://ghproxy.net/https://raw.githubusercontent.com/",  # 仅 raw，不适用 trending
    ]
    # Trending 页面代理需要走镜像，先直连重试，失败后尝试 ghproxy 通用代理
    candidates = [url]
    if "github.com/trending" in url:
        candidates.append("https://ghproxy.net/" + url)

    last_err = ""
    for target_url in candidates:
        for attempt in range(1, max_retries + 1):
            try:
                result = subprocess.run(
                    ['curl', '-sL', '--max-time', '30', target_url],
                    capture_output=True, text=True, timeout=35
                )
                if result.returncode == 0 and result.stdout:
                    return result.stdout
                last_err = f"rc={result.returncode}"
                print(f"  [WARN] {target_url} attempt {attempt}/{max_retries} failed ({last_err})", file=sys.stderr)
            except subprocess.TimeoutExpired:
                last_err = "timeout"
                print(f"  [WARN] {target_url} attempt {attempt}/{max_retries} timed out", file=sys.stderr)
            except Exception as e:
                last_err = str(e)
                print(f"  [WARN] {target_url} attempt {attempt}/{max_retries} error: {e}", file=sys.stderr)
            if attempt < max_retries:
                time.sleep(2 ** attempt)
        print(f"  [INFO] 直连失败({last_err})，尝试代理: {target_url}", file=sys.stderr)
    print(f"  [ERROR] All attempts failed: {last_err}", file=sys.stderr)
    return ""


def parse_trending(html: str) -> list:
    """Parse GitHub Trending page HTML into repo dicts."""
    repos = []
    # Split by article tags
    articles = re.split(r'<article\s+class="Box-row"', html)
    
    for art in articles[1:]:  # Skip the leading part before first article
        repo = {}
        
        # Extract owner/name from <h2> link (handles <span> inside <a>)
        m = re.search(r'href="/([^/"]+)/([^/"]+)"[^>]*>.*?</a>\s*</h2>', art, re.DOTALL)
        if m:
            repo["owner"] = m.group(1)
            repo["name"] = m.group(2)
            repo["full_name"] = f"{m.group(1)}/{m.group(2)}"
        else:
            continue
        
        # Extract description
        m = re.search(r'<p\s+class="col-9 color-fg-muted[^"]*"[^>]*>\s*(.*?)\s*</p>', art, re.DOTALL)
        if m:
            repo["description"] = re.sub(r'<[^>]+>', '', m.group(1)).strip()
        else:
            repo["description"] = ""
        
        # Extract language
        m = re.search(r'<span\s+itemprop="programmingLanguage">([^<]+)</span>', art)
        repo["language"] = m.group(1) if m else ""
        
        # Extract total stars (from stargazers link)
        m = re.search(r'/(stargazers|stargazers\?)[^>]*>.*?octicon-star[^>]*>.*?</svg>\s*([\d,]+)', art, re.DOTALL)
        if m:
            repo["stars"] = int(m.group(2).replace(",", ""))
        else:
            repo["stars"] = 0
        
        # Extract weekly/monthly stars badge
        m = re.search(r'([\d,]+)\s+stars\s+this\s+(week|month)', art)
        if m:
            repo["period_stars"] = int(m.group(1).replace(",", ""))
        else:
            repo["period_stars"] = 0
        
        if repo.get("full_name"):
            repos.append(repo)
    
    return repos


# ── 用户画像（用于判断相关性） ──────────────────────────
USER_PROFILE = {
    "role": "助理测试开发 → AI应用开发工程师",
    "tech_stack": ["Python", "Java", "AI/LLM", "RAG", "Agent", "自动化测试"],
    "interests": [
        "RAG", "LangChain", "LangGraph", "Agent", "Function Calling",
        "LoRA微调", "向量数据库", "Prompt Engineering", "多模态",
        "测试自动化", "AI测试", "MCP协议", "AI工作流"
    ],
    "target_role": "AI应用开发工程师",
}

# ── 相关性关键词权重 ──────────────────────────────────
RELEVANCE_KEYWORDS = {
    "high": [
        "rag", "langchain", "langgraph", "agent", "ai agent", "llm agent",
        "function calling", "function-calling", "mcp", "model context protocol",
        "vector database", "vectordb", "embedding", "rerank",
        "lora", "fine-tuning", "finetune", "fine tuning",
        "prompt engineering", "prompt-engineering",
        "multimodal", "multi-modal", "vlm", "vision-language",
        "ai testing", "test automation", "ai test",
        "ai workflow", "workflow engine",
        "ai application", "ai app", "llm app",
        "knowledge base", "kbqa",
        "guardrails", "ai safety",
        "llm", "gpt", "claude", "openai", "anthropic",
        "copilot", "codex", "cursor", "cline",
        "ai coding", "coding agent",
    ],
    "medium": [
        "pytorch", "tensorflow", "transformers", "huggingface",
        "vllm", "ollama", "llama.cpp", "gguf",
        "mlops", "llmops", "aiops",
        "spring ai", "spring boot", "springboot",
        "java", "jvm", "微服务", "microservice",
        "docker", "kubernetes", "k8s",
        "clickhouse", "elasticsearch", "redis",
        "kafka", "rabbitmq", "mq",
        "mysql", "postgresql",
        "typescript", "javascript",
    ],
    "low": [
        "python", "golang", "rust",
        "react", "vue", "next.js", "node.js",
        "api", "rest", "graphql",
        "monitoring", "observability",
        "cli", "terminal",
    ],
}


def assess_relevance(repo: dict) -> tuple:
    """Judge repo relevance to user. Returns (level, reason)."""
    text = (
        (repo.get("name", "") + " " +
         repo.get("description", "") + " " +
         (repo.get("language") or ""))
    ).lower()

    for kw in RELEVANCE_KEYWORDS["high"]:
        if kw in text:
            return "🔥", f"含{kw}"

    for kw in RELEVANCE_KEYWORDS["medium"]:
        if kw in text:
            return "👀", f"含{kw}"

    for kw in RELEVANCE_KEYWORDS["low"]:
        if kw in text:
            return "📌", f"技术相关({kw})"

    return "❌", "无关"


def format_output(repos: list, period: str, period_label: str) -> str:
    """Format repo list as text."""
    lines = []
    sep = "─" * 45

    # Separate by relevance
    hot, warm, cold, irrelevant = [], [], [], []
    for r in repos:
        level, reason = assess_relevance(r)
        r["level"] = level
        r["reason"] = reason
        if level == "🔥":
            hot.append(r)
        elif level == "👀":
            warm.append(r)
        elif level == "📌":
            cold.append(r)
        else:
            irrelevant.append(r)

    today = datetime.now().strftime("%Y-%m-%d")
    lines.append(f"📊 GitHub 趋势周报 | {period_label} | {today}")
    lines.append("")

    # 🔥
    if hot:
        lines.append(f"🔥 **与你强相关（{len(hot)}个）**")
        lines.append(sep)
        for r in hot:
            lang = f" [{r['language']}]" if r.get("language") else ""
            lines.append(f"  ⭐ {r['stars']}  +{r['period_stars']}  {r['full_name']}{lang}")
            lines.append(f"  📝 {(r.get('description') or '无描述')[:120]}")
            lines.append("")

    # 👀
    if warm:
        lines.append(f"👀 **值得关注（{len(warm)}个）**")
        lines.append(sep)
        for r in warm:
            lang = f" [{r['language']}]" if r.get("language") else ""
            lines.append(f"  ⭐ {r['stars']}  +{r['period_stars']}  {r['full_name']}{lang}")
            lines.append(f"  📝 {(r.get('description') or '无描述')[:120]}")
            lines.append("")

    # 📌
    if cold:
        lines.append(f"📌 **技术参考（{len(cold)}个）**")
        lines.append(sep)
        for r in cold:
            lang = f" [{r['language']}]" if r.get("language") else ""
            lines.append(f"  ⭐ {r['stars']}  +{r['period_stars']}  {r['full_name']}{lang}")
            lines.append(f"  📝 {(r.get('description') or '无描述')[:120]}")
            lines.append("")

    # ❌
    if irrelevant:
        lines.append(f"❌ **关系不大（{len(irrelevant)}个）**")
        lines.append(sep)
        for r in irrelevant:
            lang = f" [{r['language']}]" if r.get("language") else ""
            lines.append(f"  ⭐ {r['stars']}  +{r['period_stars']}  {r['full_name']}{lang}  — {(r.get('description') or '')[:60]}")
        lines.append("")

    lines.append("─" * 45)
    lines.append(f"共 {len(repos)} 个项目 | 🔥{len(hot)} 👀{len(warm)} 📌{len(cold)} ❌{len(irrelevant)}")
    lines.append("数据来源：GitHub Trending")
    lines.append("")

    return "\n".join(lines)


def run(period: str, period_label: str):
    """Main: fetch trending page, parse, filter AI/Java, format output."""
    url = f"https://github.com/trending?since={period}"
    print(f"🔍 抓取: {url}", file=sys.stderr)
    
    try:
        html = fetch_page(url)
        if not html:
            print("❌ 无法获取页面（重试耗尽）", file=sys.stderr)
            sys.exit(1)
        
        all_repos = parse_trending(html)
        print(f"✅ 共 {len(all_repos)} 个项目", file=sys.stderr)
        
        if not all_repos:
            print("⚠️ 解析到 0 个项目——HTML 结构可能变了", file=sys.stderr)
            sys.exit(1)
        
        # Sort by period stars descending
        all_repos.sort(key=lambda r: r.get("period_stars", 0), reverse=True)
        
        output = format_output(all_repos, period, period_label)
        print(output)
    except Exception as e:
        print(f"❌ 脚本异常: {e}", file=sys.stderr)
        sys.exit(1)


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "weekly"
    if mode == "monthly":
        run("monthly", "月榜")
    elif mode == "weekly":
        run("weekly", "周榜")
    else:
        print("Usage: python3 github_trending.py [weekly|monthly]")


if __name__ == "__main__":
    main()
