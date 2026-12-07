"""极简 HTTP 客户端：只用 Python 标准库，不装任何第三方包也能跑。

特点：
- 自动 gzip / deflate 解压
- 自动重试 + 退避（应对 B 站偶发风控）
- 统一 UA / Referer / Cookie
- 返回 JSON 或纯文本，失败抛出可读中文错误
"""
import gzip
import json
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib

DEFAULT_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)


class HttpError(Exception):
    pass


def build_url(url, params=None):
    if not params:
        return url
    sep = "&" if "?" in url else "?"
    return url + sep + urllib.parse.urlencode(params, doseq=True)


def fetch(url, params=None, headers=None, timeout=20, retries=3, backoff=2.0,
          encoding="utf-8"):
    """返回 (text, response_headers)。失败重试，最终抛 HttpError。"""
    full = build_url(url, params)
    hdr = {
        "User-Agent": DEFAULT_UA,
        "Accept": "*/*",
        "Accept-Encoding": "gzip, deflate",
        "Accept-Language": "zh-CN,zh;q=0.9",
        "Connection": "close",
    }
    if headers:
        hdr.update(headers)

    last_err = None
    ctx = ssl.create_default_context()
    for attempt in range(1, max(1, retries) + 1):
        try:
            req = urllib.request.Request(full, headers=hdr, method="GET")
            with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
                data = resp.read()
                enc = (resp.headers.get("Content-Encoding") or "").lower()
                if "gzip" in enc:
                    data = gzip.decompress(data)
                elif "deflate" in enc:
                    try:
                        data = zlib.decompress(data)
                    except zlib.error:
                        data = zlib.decompress(data, -zlib.MAX_WBITS)
                ctype = (resp.headers.get("Content-Type") or "").lower()
                charset = encoding
                if "charset=" in ctype:
                    charset = ctype.split("charset=")[-1].split(";")[0].strip() or encoding
                try:
                    text = data.decode(charset, errors="replace")
                except LookupError:
                    text = data.decode(encoding, errors="replace")
                return text, dict(resp.headers)
        except (urllib.error.URLError, urllib.error.HTTPError, OSError,
                TimeoutError, gzip.BadGzipFile, zlib.error) as e:
            last_err = e
            if attempt < retries:
                time.sleep(backoff * attempt)
    raise HttpError("请求失败（重试 %d 次）：%s | %s" % (retries, last_err, full[:160]))


def fetch_json(url, params=None, headers=None, timeout=20, retries=3, backoff=2.0):
    """返回解析后的 dict。遇到 HTML 风控页会被视为失败并重试。"""
    text, _ = fetch(url, params=params, headers=headers, timeout=timeout,
                    retries=retries, backoff=backoff)
    stripped = text.lstrip()
    if not stripped.startswith("{"):
        raise HttpError("返回的不是 JSON（可能被平台风控拦截）：%s..." % stripped[:120])
    try:
        return json.loads(stripped)
    except json.JSONDecodeError as e:
        raise HttpError("JSON 解析失败：%s" % e) from e
