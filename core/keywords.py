"""关键词 / 产品 / 主题抽取。

设计原则（针对品牌监控场景）：
- 核心关键词来自「产品别名表 + 主题表」，稳定、可解释、不会造出奇怪的碎片词。
- 装了 jieba（可选）时，额外补充自由分词结果，让长尾词更丰富。
- 没装 jieba 时，用「词典词 + 英文词 + 书名号/括号短语」兜底，绝不硬造中文 n-gram 碎片。
"""
import html
import re
from collections import Counter

TAG_RE = re.compile(r"<[^>]+>")
EN_WORD_RE = re.compile(r"[A-Za-z][A-Za-z0-9+\-]{1,15}")
QUOTED_RE = re.compile(r"[【《\[（(]([^】》\]）)]{2,20})[】》\]）)]")
ASCII_ALIAS_RE = re.compile(r"^[A-Za-z0-9+\-\s%]+$")
PUNCT_FRAGMENT_RE = re.compile(r"^(?:附|和|与|的|了|还|也|在|是|把|被|从|对|就|都|又|再).{1,3}$")


def clean_text(text):
    if not text:
        return ""
    text = html.unescape(str(text))
    text = TAG_RE.sub(" ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def _match(alias, lower_text):
    alias = alias.strip().lower()
    if not alias:
        return False
    if ASCII_ALIAS_RE.match(alias) and len(alias) <= 5:
        return re.search(r"\b" + re.escape(alias) + r"\b", lower_text) is not None
    return alias in lower_text


def match_products(text, config):
    lower = clean_text(text).lower()
    hits = []
    for standard, aliases in config.get("products", {}).items():
        for alias in aliases:
            if _match(alias, lower):
                hits.append(standard)
                break
    return hits


def match_topics(text, config):
    lower = clean_text(text).lower()
    return [t for t in config.get("topics", []) if _match(t, lower)]


def _dict_keywords(text, config, stop):
    """词典法：产品别名 → 主题词 → 英文词 → 引号内短语。"""
    original = clean_text(text)
    lower = original.lower()
    found = []
    for standard, aliases in config.get("products", {}).items():
        for alias in aliases:
            if _match(alias, lower):
                found.append(alias.strip().lower())
    for topic in config.get("topics", []):
        if _match(topic, lower):
            found.append(topic.strip().lower())
    for w in EN_WORD_RE.findall(lower):
        if len(w) >= 3 and w not in stop and not w.isdigit() and not PUNCT_FRAGMENT_RE.match(w):
            found.append(w)
    for phrase in QUOTED_RE.findall(original):
        p = phrase.strip().lower()
        if len(p) >= 2 and p not in stop and not PUNCT_FRAGMENT_RE.match(p):
            found.append(p)
    # 去重保序；被更长词包含的短词丢弃（例如 "molly" 与 "space molly" 只留后者）
    out = []
    for w in found:
        if not w or w in out:
            continue
        if any(w in other and w != other for other in out):
            continue
        out = [o for o in out if not (o in w and o != w)] + [w]
        if len(out) >= 12:
            break
    return out[:12]


def _jieba_extra(text, stop, limit=8):
    try:
        import jieba  # type: ignore
    except ImportError:
        return []
    words = []
    for w in jieba.lcut(clean_text(text)):
        wl = w.strip().lower()
        if len(wl) < 2 or wl in stop or wl.isdigit():
            continue
        if not re.search(r"[\u4e00-\u9fffA-Za-z]", wl):
            continue
        if PUNCT_FRAGMENT_RE.match(wl):
            continue
        words.append(wl)
    return [w for w, n in Counter(words).most_common(limit * 2) if n >= 1][:limit]


def analyze(text, config, use_jieba=True):
    """返回 {'products': [...], 'topics': [...], 'keywords': [...]}"""
    stop = set(s.lower() for s in config.get("stopwords", []))
    kws = _dict_keywords(text, config, stop)
    if use_jieba:
        for w in _jieba_extra(text, stop):
            if w not in kws and len(kws) < 12:
                kws.append(w)
    products = match_products(text, config)
    topics = match_topics(text, config)
    # 保证标准化产品名也进入关键词列表（便于词云直接看到 IP 名）
    for p in products:
        label = p.split(" / ")[0].lower()
        if label not in kws:
            kws.insert(0, label)
    return {"products": products, "topics": topics, "keywords": kws[:12]}
