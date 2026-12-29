# -*- coding: utf-8 -*-
"""
视触觉情报站 · DeepSeek 每日值守脚本（云主机 Linux 版）

流程：抓 RSS/arXiv/官网白名单 -> 抓正文 -> DeepSeek 筛选写条目 -> 校验去重
      -> 备份合并进 data.js -> Python 自检（失败回滚） -> git 提交推送 -> 写日志

用法：
  python3 scripts/gpt_daily.py               # 正式运行
  python3 scripts/gpt_daily.py --no-sync     # 不推 GitHub
  python3 scripts/gpt_daily.py --feeds-only  # 只看线索，不调 API
"""

import argparse
import gzip
import http.client
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
import zlib
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data.js")
SCRIPTS = os.path.join(ROOT, "scripts")
BACKUP = os.path.join(ROOT, "backup")
LOGDIR = os.path.join(ROOT, "logs")
CFG_PATH = os.path.join(SCRIPTS, "gpt_config.json")
SYS_PATH = os.path.join(SCRIPTS, "daily_digest_gpt.md")
COMPANY_CFG = os.path.join(SCRIPTS, "company_pages.json")

TZ = timezone(timedelta(hours=8))
NOW = datetime.now(TZ)
TODAY = NOW.strftime("%Y-%m-%d")
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
ALLOWED = {"funding", "product", "tech", "partnership", "event", "paper"}
LEVELS = {"已证实", "单一来源", "待核实"}

_logs = []


def log(msg):
    line = "[%s] %s" % (NOW.strftime("%H:%M:%S"), msg)
    print(line, flush=True)
    _logs.append(line)


def flush_log():
    try:
        os.makedirs(LOGDIR, exist_ok=True)
        with open(os.path.join(LOGDIR, "%s.log" % TODAY), "a", encoding="utf-8") as f:
            f.write("\n".join(_logs) + "\n")
    except Exception as e:  # noqa
        print("写日志失败：%s" % e)


def http_get(url, timeout=25):
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        "Accept-Encoding": "identity",
    })
    with urllib.request.urlopen(req, timeout=timeout) as r:
        chunks = []
        while True:
            try:
                b = r.read(65536)
            except http.client.IncompleteRead as e:
                chunks.append(e.partial or b"")
                break
            if not b:
                break
            chunks.append(b)
        raw = b"".join(chunks)
        enc = (r.headers.get("Content-Encoding") or "").lower()
    if "gzip" in enc:
        try:
            raw = gzip.decompress(raw)
        except Exception:
            pass
    elif "deflate" in enc:
        try:
            raw = zlib.decompress(raw, -zlib.MAX_WBITS)
        except Exception:
            pass
    for cs in ("utf-8", "gb18030", "latin-1"):
        try:
            return raw.decode(cs)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace")


def strip_html(t):
    t = re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", t)
    t = re.sub(r"(?s)<[^>]+>", " ", t)
    t = (t.replace("&nbsp;", " ").replace("&amp;", "&").replace("&quot;", '"')
          .replace("&#39;", "'").replace("&lt;", "<").replace("&gt;", ">"))
    return re.sub(r"\s+", " ", t).strip()


def page_excerpt(url, limit):
    if "arxiv.org" in url:
        return ""
    box = {}

    def worker():
        try:
            html = http_get(url, timeout=20)
            m = re.search(
                r'(?is)<(?P<tag>article|div|section)[^>]*(?:class|id)="[^"]*'
                r'(?:article|content|detail|news[_-]?text|rich[_-]?media|post[_-]?body|entry)'
                r'[^"]*"[^>]*>(?P<body>.*?)</(?P=tag)>', html)
            full = strip_html(html)
            block = strip_html(m.group("body")) if m else ""
            box["t"] = block if len(block) >= 150 else full
        except Exception as e:  # noqa
            box["err"] = str(e)[:60]

    th = threading.Thread(target=worker, daemon=True)
    th.start()
    th.join(25)
    if "err" in box:
        return "（打开失败：%s）" % box["err"]
    txt = box.get("t", "")
    if not txt:
        return "（超时或空页面）"
    if len(txt) > limit:
        txt = txt[:limit] + " …"
    return txt


# ---------------- 线索源 ----------------
FEEDS = (
    ("IT之家", "https://www.ithome.com/rss/"),
    ("36氪", "https://www.36kr.com/feed"),
    ("钛媒体", "https://www.tmtpost.com/feed"),
    ("雷锋网", "https://www.leiphone.com/feed"),
    ("量子位", "https://www.qbitai.com/feed"),
    ("IEEE Spectrum", "https://spectrum.ieee.org/feeds/feed.rss"),
    ("EE Times", "https://www.eetimes.com/feed/"),
)
ARXIV_Q = ("all:tactile", "all:haptic", "all:visuotactile", 'all:"electronic skin"')

BLOCK_DOMAIN = (
    "baike.baidu.com", "zdic.net", "hanyuguoxue.com", "yixue.com", "health.baidu.com",
    "v.qq.com", "iqiyi.com", "youku.com", "douban.com", "chinatax.gov.cn", "wenku.baidu.com",
    "zhidao.baidu.com", "baidu.com/link", "so.com", "sogou.com", "bing.com",
    "dictionary.cambridge.org", "iciba.com", "youdao.com", "dict.cn", "collinsdictionary.com",
    "merriam-webster.com", "aiqicha.baidu.com", "qcc.com", "tianyancha.com",
    "quote.eastmoney.com", "xueqiu.com", "translate.", "fanyi.",
    "koolearn.com", "cidian", "zidian", "hanzi.", "chazidian",
)
STRONG_KW = ("视触觉", "触觉传感", "电子皮肤", "柔性传感", "灵巧手", "六维力", "多维触觉",
             "触感", "haptic", "tactile", "e-skin", "electronic skin", "gelsight",
             "帕西尼", "戴盟", "千觉", "他山", "汉威", "能斯达", "钛深", "纽迪瑞",
             "华威科", "坤维", "蓝点触控", "宇立", "鑫精诚", "paxini", "daimon")
WEAK_KW = ("融资", "亿元", "千万", "估值", "轮", "发布", "量产", "出货", "合作", "签约",
           "专利", "标准", "立项", "征求意见", "论文", "arxiv", "launch", "funding",
           "series", "partnership", "sensor", "传感器")


def _published(s):
    s = (s or "").strip()
    if not s:
        return ""
    try:
        from email.utils import parsedate_to_datetime
        return parsedate_to_datetime(s).astimezone(TZ).strftime("%Y-%m-%d")
    except Exception:
        m = re.match(r"(\d{4}-\d{2}-\d{2})", s)
        return m.group(1) if m else ""


def parse_feed(url, source, days_back=3, maxitems=40):
    import xml.etree.ElementTree as ET
    ns = {"a": "http://www.w3.org/2005/Atom"}
    out = []
    root = None
    for attempt in (1, 2):
        try:
            root = ET.fromstring(http_get(url, timeout=25).encode("utf-8"))
            break
        except Exception as e:  # noqa
            if attempt == 2:
                log("  RSS 抓取失败（%s）：%s" % (source, str(e)[:60]))
                return out
    cutoff = (NOW - timedelta(days=days_back)).strftime("%Y-%m-%d")

    def push(title, link, desc, date):
        title = re.sub(r"\s+", " ", title or "").strip()
        desc = strip_html(desc or "")
        date = _published(date)
        if not title or not str(link).startswith("http"):
            return
        if date and date < cutoff:
            return
        out.append({"title": title, "url": str(link).strip(),
                    "snippet": desc[:220], "date": date, "source": source})

    for it in root.iter("item"):
        push(it.findtext("title"), it.findtext("link"),
             it.findtext("description"), it.findtext("pubDate"))
        if len(out) >= maxitems:
            break
    if not out:
        for e in root.findall("a:entry", ns):
            link = ""
            for l in e.findall("a:link", ns):
                if l.get("rel") in (None, "alternate"):
                    link = l.get("href") or ""
                    break
            push(e.findtext("a:title", "", ns), link,
                 e.findtext("a:summary", "", ns) or e.findtext("a:content", "", ns),
                 e.findtext("a:published", "", ns) or e.findtext("a:updated", "", ns))
            if len(out) >= maxitems:
                break
    return out


def arxiv_recent(q, days_back=6, maxresults=40):
    import xml.etree.ElementTree as ET
    ns = {"a": "http://www.w3.org/2005/Atom"}
    url = ("http://export.arxiv.org/api/query?search_query=" + urllib.parse.quote(q) +
           "&sortBy=submittedDate&sortOrder=descending&max_results=%d" % maxresults)
    out = []
    try:
        root = ET.fromstring(http_get(url, timeout=30).encode("utf-8"))
    except Exception as e:  # noqa
        log("  arXiv 抓取失败（%s）：%s" % (q, str(e)[:60]))
        return out
    cutoff = (NOW - timedelta(days=days_back)).strftime("%Y-%m-%d")
    for e in root.findall("a:entry", ns):
        title = re.sub(r"\s+", " ", (e.findtext("a:title", "", ns) or "")).strip()
        link = (e.findtext("a:id", "", ns) or "").strip()
        summ = re.sub(r"\s+", " ", (e.findtext("a:summary", "", ns) or "")).strip()
        date = _published(e.findtext("a:published", "", ns))
        if not title or not link.startswith("http"):
            continue
        if date and date < cutoff:
            continue
        out.append({"title": "[arXiv] " + title, "url": link, "snippet": summ[:260],
                    "date": date, "source": "arXiv"})
    return out


def gather_feeds(days_back=3):
    items, seen = [], set()
    for name, url in FEEDS:
        got = parse_feed(url, name, days_back=days_back)
        for it in got:
            if it["url"] in seen:
                continue
            seen.add(it["url"])
            items.append(it)
        log("  RSS %s -> %d 条，累计 %d 条" % (name, len(got), len(items)))
    for q in ARXIV_Q:
        got = arxiv_recent(q)
        for it in got:
            if it["url"] in seen:
                continue
            seen.add(it["url"])
            items.append(it)
        log("  arXiv %s -> %d 条，累计 %d 条" % (q, len(got), len(items)))
    return items


# ---------------- 官网白名单 ----------------
NEWS_PATH_RE = re.compile(r"(news|article|detail|press|blog|update|zixun|dongtai|gonggao|media)", re.I)
BAD_PATH_RE = re.compile(r"(product|chanpin|/shop|store|cart|/p/\d|download|login|career|job|safe_detail|resolve_detail|solution|fangan|case|about|contact)", re.I)
EVENT_TITLE_RE = re.compile(r"(发布|推出|融资|轮|合作|签约|量产|出货|获批|亮相|上市|新品|中标|交付|落成|揭牌|获奖|入选)")
NAV_SKIP = ("首页", "关于我们", "联系我们", "加入我们", "人才招聘", "网站地图", "隐私",
            "登录", "注册", "English", "中文", "版权所有", "更多", "Learn more")


def extract_links(html, base):
    out = []
    for m in re.finditer(r'(?is)<a\s+[^>]*href="([^"#]+)"[^>]*>(.*?)</a>', html):
        href, inner = m.group(1), strip_html(m.group(2))
        if not inner or len(inner) < 6 or len(inner) > 80:
            continue
        if any(s in inner for s in NAV_SKIP):
            continue
        url = urllib.parse.urljoin(base, href)
        if not url.startswith("http"):
            continue
        out.append({"title": inner, "url": url})
    return out


def crawl_company_pages():
    if not os.path.exists(COMPANY_CFG):
        return []
    try:
        pages = json.load(open(COMPANY_CFG, encoding="utf-8")).get("pages", [])
    except Exception as e:  # noqa
        log("  公司白名单读不了：%s" % str(e)[:60])
        return []
    items, seen = [], set()
    for p in pages:
        name, base = p.get("name") or "未知公司", p.get("url") or ""
        if p.get("enabled") is False:
            continue
        if p.get("news_url"):
            base = p["news_url"]
        if not base.startswith("http"):
            continue
        try:
            html = http_get(base, timeout=18)
        except Exception as e:  # noqa
            log("  官网抓取失败（%s）：%s" % (name, str(e)[:40]))
            continue
        picked = []
        base_host = urllib.parse.urlparse(base).netloc.replace("www.", "")
        for l in extract_links(html, base):
            host = urllib.parse.urlparse(l["url"]).netloc.replace("www.", "")
            path = urllib.parse.urlparse(l["url"]).path
            if host != base_host:
                continue
            if BAD_PATH_RE.search(path):
                continue
            if not (NEWS_PATH_RE.search(path) or EVENT_TITLE_RE.search(l["title"])):
                continue
            if l["url"] in seen or l["url"].rstrip("/") == base.rstrip("/"):
                continue
            if any(x["url"] == l["url"] for x in picked):
                continue
            picked.append(l)
            if len(picked) >= 4:
                break
        for l in picked:
            seen.add(l["url"])
            items.append({"title": l["title"], "url": l["url"],
                          "snippet": "%s 官网页面（标题即线索，需打开核对日期与数字）" % name,
                          "date": "", "source": name + "官网", "trusted": True})
        log("  官网 %s -> %d 条链接，累计 %d 条" % (name, len(picked), len(items)))
    return items


def pick_candidates(cands, cap):
    scored, seen = [], set()
    for idx, c in enumerate(cands):
        u = c["url"]
        low = u.lower()
        if any(b in low for b in BLOCK_DOMAIN):
            continue
        try:
            path = low.split("://", 1)[1]
            path = path[path.find("/"):] if "/" in path else "/"
        except Exception:
            path = "/"
        if len(path) < 4 or path.rstrip("/") in ("", "/"):
            continue
        if c.get("trusted"):
            scored.append((10, idx, c))
            continue
        text = (c["title"] + " " + c["snippet"]).lower()
        strong = sum(1 for k in STRONG_KW if k.lower() in text)
        if strong == 0:
            continue
        score = strong * 3 + min(3, sum(1 for k in WEAK_KW if k.lower() in text))
        d = c.get("date") or ""
        if re.match(r"^\d{4}-\d{2}-\d{2}$", d):
            age = (NOW.date() - datetime.strptime(d, "%Y-%m-%d").date()).days
            score += max(0, 5 - age)
        norm = re.sub(r"\W+", "", c["title"])[:20]
        if norm and norm in seen:
            continue
        seen.add(norm)
        scored.append((score, idx, c))
    scored.sort(key=lambda x: (-x[0], x[1]))
    picked = [c for _, _, c in scored[:cap]]
    if not picked:
        picked = cands[:cap]
    return picked


# ---------------- DeepSeek ----------------
def call_llm(system, user, cfg, timeout=600):
    base = cfg["base_url"].rstrip("/")
    url = base + "/chat/completions"
    body = {
        "model": cfg.get("model", "deepseek-flash"),
        "messages": [{"role": "system", "content": system},
                     {"role": "user", "content": user}],
        "temperature": cfg.get("temperature", 0.2),
    }
    if cfg.get("json_mode", True):
        body["response_format"] = {"type": "json_object"}
    if cfg.get("max_tokens"):
        body["max_tokens"] = int(cfg["max_tokens"])
    data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST", headers={
        "Authorization": "Bearer " + cfg["api_key"],
        "Content-Type": "application/json",
    })
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            res = json.loads(r.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:600]
        raise SystemExit("API 返回 HTTP %s：%s" % (e.code, detail))
    except Exception as e:  # noqa
        raise SystemExit("API 请求失败（网络不通或 base_url 不可达）：%s" % e)
    try:
        return res["choices"][0]["message"]["content"]
    except Exception:
        raise SystemExit("API 返回格式不认识：%s" % json.dumps(res, ensure_ascii=False)[:600])


def parse_json_block(text):
    text = (text or "").strip()
    text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.M).strip()
    try:
        return json.loads(text)
    except Exception:
        pass
    i, j = text.find("{"), text.rfind("}")
    if i >= 0 and j > i:
        return json.loads(text[i:j + 1])
    raise ValueError("模型没有返回可解析的 JSON")


def normalize(entries, existing_urls, existing_titles):
    kept, dropped = [], []
    for e in entries or []:
        t = (e.get("title") or "").strip()
        if e.get("category") not in ALLOWED:
            dropped.append("%s（category 非法）" % t[:30]); continue
        srcs = [s for s in (e.get("sources") or [])
                if isinstance(s, dict) and str(s.get("url", "")).startswith("http")]
        if not srcs:
            dropped.append("%s（无有效来源）" % t[:30]); continue
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", str(e.get("date", ""))):
            dropped.append("%s（date 非法）" % t[:30]); continue
        if e["date"] < (NOW - timedelta(days=7)).strftime("%Y-%m-%d"):
            dropped.append("%s（日期过旧 %s）" % (t[:30], e["date"])); continue
        if not (e.get("summary") or "").strip():
            dropped.append("%s（缺 summary）" % t[:30]); continue
        if any(s["url"] in existing_urls for s in srcs):
            dropped.append("%s（来源已收录）" % t[:30]); continue
        key = re.sub(r"[^\w\u4e00-\u9fa5]", "", t)[:24]
        if key and any(key in x for x in existing_titles):
            dropped.append("%s（标题重复）" % t[:30]); continue
        for s in srcs:
            s["tier"] = s.get("tier") if s.get("tier") in ("A", "B", "C") else "B"
        e["confidence"] = e.get("confidence") if e.get("confidence") in LEVELS else "单一来源"
        e["metrics"] = e.get("metrics") if isinstance(e.get("metrics"), dict) else {}
        e["tags"] = e.get("tags") if isinstance(e.get("tags"), list) else []
        if not str(e.get("id", "")).strip():
            slug = re.sub(r"[^a-zA-Z0-9]+", "-", str(e.get("company", "item"))).strip("-").lower()[:18] or "item"
            e["id"] = "%s-%s" % (e["date"], slug)
        kept.append(e)
        existing_urls.update(s["url"] for s in srcs)
        existing_titles.add(key)
    return kept, dropped


def load_digest():
    raw = open(DATA, encoding="utf-8").read()
    i, j = raw.find("{"), raw.rfind("}")
    if i < 0 or j <= i:
        raise SystemExit("data.js 结构异常：找不到 JSON 对象")
    return raw, json.loads(raw[i:j + 1])


def recent_lines(obj, days=14):
    start = (NOW - timedelta(days=days)).strftime("%Y-%m-%d")
    out = []
    for it in obj.get("items", []):
        d = it.get("date", "")
        if start <= d <= TODAY:
            out.append("%s | %s | %s" % (d, it.get("company", ""), it.get("title", "")))
    return out


def write_digest(raw, obj):
    prefix = raw[:raw.find("window.DIGEST")]
    body = json.dumps(obj, ensure_ascii=False, indent=2)
    with open(DATA, "w", encoding="utf-8", newline="\n") as f:
        f.write(prefix + "window.DIGEST = " + body + ";\n")


def check_data():
    """Python 版自检，等价于 check_data.ps1"""
    try:
        raw = open(DATA, encoding="utf-8").read()
        i, j = raw.find("{"), raw.rfind("}")
        if i < 0 or j <= i:
            return False, "找不到 JSON 对象"
        obj = json.loads(raw[i:j + 1])
    except Exception as e:  # noqa
        return False, "JSON 解析失败：%s" % e
    if not obj.get("items"):
        return False, "缺少 items 数组"
    problems = []
    latest = ""
    for it in obj["items"]:
        label = it.get("title", "（无标题）")[:30]
        if it.get("category") not in ALLOWED:
            problems.append("category 非法：%s" % label)
        if not it.get("title") or not it.get("summary"):
            problems.append("缺 title/summary：%s" % label)
        d = it.get("date", "")
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", d):
            problems.append("date 格式错：%s" % label)
        elif d > latest:
            latest = d
        has_url = any(str(s.get("url", "")).startswith("http") for s in (it.get("sources") or []))
        if not has_url:
            problems.append("无有效来源：%s" % label)
    if problems:
        return False, "；".join(problems[:5])
    return True, "OK 共 %d 条，最新日期 %s，updated %s，checked %s" % (
        len(obj["items"]), latest, obj.get("updated"), obj.get("checked"))


def git_sync():
    """提交并推送 data.js（有变化才推）。
    PAT 从环境变量 GH_TOKEN 或 .github_token（未跟踪文件）读取，绝不入库。"""
    token = os.environ.get("GH_TOKEN", "").strip()
    token_file = os.path.join(ROOT, ".github_token")
    if not token and os.path.exists(token_file):
        token = open(token_file, encoding="utf-8").read().strip()

    def run(cmd, masked=None):
        p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=120)
        out = (p.stdout + p.stderr).strip()
        if masked:
            out = out.replace(masked, "***")
        return p.returncode, out

    code, out = run(["git", "config", "user.email", "vbts-bot@users.noreply.github.com"])
    run(["git", "config", "user.name", "VBTS Daily Bot"])

    code, out = run(["git", "status", "--porcelain", "data.js"])
    if not out.strip():
        log("  git：data.js 无变化，跳过")
        return 0
    for cmd in (["git", "add", "data.js"],
                ["git", "commit", "-m", "daily: %s DeepSeek 更新" % TODAY]):
        code, out = run(cmd)
        if code != 0:
            log("  git 失败：%s -> %s" % (" ".join(cmd), out[:300]))
            return 1
        log("  git：%s OK" % " ".join(cmd))
    if not token:
        log("  git push 跳过：未配置 GH_TOKEN / .github_token")
        return 1
    push_url = "https://x-access-token:%s@github.com/larryroffee-collab/VBTS.git" % token
    code, out = run(["git", "push", push_url, "HEAD:main"], masked=token)
    if code != 0:
        log("  git push 失败：%s" % out[:300])
        return 1
    log("  git：push main OK")
    return 0


def _wecom_post(url, payload):
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read().decode("utf-8", "ignore")


def send_wecom(summary_text):
    """通知推送，按优先级：Pushplus 微信 → 企业微信自建应用 → 群机器人 Webhook。
    凭证一律放未跟踪文件（.pushplus_token / .wecom_app.json / .wecom_webhook），不进 Git。"""
    # 1) Pushplus（微信里收，最简单）
    pp_file = os.path.join(ROOT, ".pushplus_token")
    if os.path.exists(pp_file):
        try:
            token = open(pp_file, encoding="utf-8").read().strip()
            body = _wecom_post("https://www.pushplus.plus/send",
                               {"token": token, "title": "视触觉日报 %s" % TODAY,
                                "content": summary_text, "template": "markdown"})
            ok = '"code":200' in body or '"code": 200' in body
            log("  Pushplus：%s" % body[:200])
            return ok
        except Exception as e:  # noqa
            log("  Pushplus 推送失败：%s" % e)
            return False

    # 2) 企业微信自建应用
    app_file = os.path.join(ROOT, ".wecom_app.json")
    if os.path.exists(app_file):
        try:
            conf = json.load(open(app_file, encoding="utf-8"))
            tok_url = ("https://qyapi.weixin.qq.com/cgi-bin/gettoken?corpid=%s&corpsecret=%s"
                       % (conf["corpid"], conf["secret"]))
            with urllib.request.urlopen(tok_url, timeout=20) as r:
                tok = json.loads(r.read().decode("utf-8", "ignore"))
            if tok.get("errcode") != 0:
                log("  企业微信取 access_token 失败：%s" % tok)
                return False
            payload = {"touser": conf.get("touser", "@all"),
                       "msgtype": "text", "agentid": int(conf["agentid"]),
                       "text": {"content": summary_text}, "safe": 0}
            body = _wecom_post("https://qyapi.weixin.qq.com/cgi-bin/message/send?access_token=%s"
                               % tok["access_token"], payload)
            log("  企业微信（自建应用）：%s" % body[:200])
            return json.loads(body).get("errcode") == 0
        except Exception as e:  # noqa
            log("  企业微信自建应用推送失败：%s" % e)
            return False

    hook = os.environ.get("WECOM_WEBHOOK", "").strip()
    hook_file = os.path.join(ROOT, ".wecom_webhook")
    if not hook and os.path.exists(hook_file):
        hook = open(hook_file, encoding="utf-8").read().strip()
    if not hook:
        log("  企业微信：未配置推送凭证，跳过推送")
        return False
    try:
        body = _wecom_post(hook, {"msgtype": "text", "text": {"content": summary_text}})
        log("  企业微信（群机器人）：%s" % body[:200])
        return json.loads(body).get("errcode") == 0
    except Exception as e:  # noqa
        log("  企业微信推送失败：%s" % e)
        return False


RESULT_PATH = os.path.join(ROOT, "scripts", "last_result.json")

def save_result(status, added, note, detail=""):
    """落一份机器可读结果，供定时任务汇报。"""
    data = {"date": TODAY, "time": NOW.strftime("%Y-%m-%d %H:%M:%S+08:00"),
            "status": status, "added": added, "note": note, "detail": detail,
            "site": "https://larryroffee-collab.github.io/VBTS/"}
    with open(RESULT_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-sync", action="store_true")
    ap.add_argument("--feeds-only", action="store_true")
    args = ap.parse_args()

    os.makedirs(BACKUP, exist_ok=True)
    os.makedirs(LOGDIR, exist_ok=True)

    if not os.path.exists(CFG_PATH):
        log("缺少配置文件：%s" % CFG_PATH); flush_log(); return 1
    cfg = json.loads(open(CFG_PATH, encoding="utf-8").read())
    cfg["api_key"] = os.environ.get("OPENAI_API_KEY") or cfg.get("api_key", "")

    feed_items = gather_feeds(days_back=int(cfg.get("days_back", 3)))
    log("RSS/arXiv 线索 %d 条" % len(feed_items))
    cands = list(feed_items)
    company_items = crawl_company_pages()
    cands += company_items
    log("官网白名单线索 %d 条，合计 %d 条" % (len(company_items), len(cands)))

    cap = int(cfg.get("max_candidates", 24))
    cands = pick_candidates(cands, cap)
    log("相关性筛选后送模型 %d 条" % len(cands))

    if args.feeds_only:
        for i, c in enumerate(cands, 1):
            log("%2d. [%s] %s\n    %s" % (i, c.get("date") or "未知", c["title"][:90], c["url"]))
        flush_log(); return 0

    raw, obj = load_digest()
    items = obj.get("items", [])
    log("现有条目 %d 条" % len(items))

    evidence = []
    limit = int(cfg.get("page_chars", 1400))
    for i, c in enumerate(cands, 1):
        body = page_excerpt(c["url"], limit)
        evidence.append("[%d] %s\n链接：%s\n日期：%s｜来源：%s\n搜索摘要：%s\n正文：%s\n" %
                        (i, c["title"], c["url"], c.get("date") or "未知",
                         c.get("source") or "网页搜索", c["snippet"] or "无", body))
        log("  取正文 %d/%d %s" % (i, len(cands), c["url"][:70]))

    if not cfg["api_key"] or len(cfg["api_key"]) < 20:
        log("api_key 没填。编辑 scripts/gpt_config.json 后重跑。"); flush_log(); return 3
    system = open(SYS_PATH, encoding="utf-8").read()
    recent = recent_lines(obj)
    user = ("【近 14 天已有条目（不要重复）】\n" + "\n".join(recent) +
            "\n\n【今天的候选线索与正文证据】\n" + "\n".join(evidence) +
            "\n\n请按系统提示的规则筛选并输出 JSON。")
    log("调用模型 %s（%s），输入约 %d 字…" % (cfg.get("model"), cfg["base_url"], len(user)))
    content = call_llm(system, user, cfg)
    try:
        res = parse_json_block(content)
    except Exception as e:  # noqa
        log("模型输出不是 JSON：%s\n原始输出前 500 字：%s" % (e, content[:500]))
        flush_log(); return 4
    entries = res.get("entries") or []
    note = res.get("note", "")
    log("模型给出 %d 条，note：%s" % (len(entries), note))

    existing_urls = {s.get("url") for it in items for s in (it.get("sources") or [])}
    existing_titles = {re.sub(r"[^\w\u4e00-\u9fa5]", "", it.get("title", ""))[:24] for it in items}
    kept, dropped = normalize(entries, existing_urls, existing_titles)
    for d in dropped:
        log("  丢弃 " + d)
    log("保留 %d 条" % len(kept))

    bak = os.path.join(BACKUP, "data.js.%s_%s.before-gpt.bak" % (TODAY, NOW.strftime("%H%M%S")))
    shutil.copy2(DATA, bak)
    log("已备份到 %s" % os.path.basename(bak))

    if kept:
        obj["items"] = kept + items
        obj["updated"] = NOW.strftime("%Y-%m-%dT%H:%M:%S+08:00")
    obj["checked"] = NOW.strftime("%Y-%m-%dT%H:%M:%S+08:00")
    write_digest(raw, obj)

    ok, msg = check_data()
    if not ok:
        log("体检失败，回滚。原因：" + msg)
        shutil.copy2(bak, DATA)
        flush_log(); return 5
    log("体检通过：" + msg)

    if not args.no_sync:
        code = git_sync()
        if code != 0:
            save_result("git_failed", len(kept), "Git 同步失败")
            send_wecom("【视触觉情报站 %s】Git 同步失败，请查看日志。\n%s" % (TODAY, RESULT_PATH))
            flush_log(); return 6

    if kept:
        summary = "今天新增 %d 条：%s" % (len(kept), "；".join(e["title"][:28] for e in kept[:4]))
        log(summary)
        save_result("ok", len(kept), "新增 %d 条" % len(kept), summary)
        send_wecom("【视触觉情报站 %s】新增 %d 条\n%s\n站点：https://larryroffee-collab.github.io/VBTS/" %
                   (TODAY, len(kept), "\n".join("· " + e["title"] for e in kept)))
    else:
        summary = "今日无新增（只更新了 checked 巡检时间）"
        log(summary)
        save_result("ok", 0, "无新增", summary)
        send_wecom("【视触觉情报站 %s】巡检完成，无符合条件的新增条目。\n站点：https://larryroffee-collab.github.io/VBTS/" % TODAY)
    flush_log()
    return 0


if __name__ == "__main__":
    sys.exit(main())
