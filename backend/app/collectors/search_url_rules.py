from __future__ import annotations

from urllib.parse import urlparse

_X_HOSTS = frozenset({"x.com", "twitter.com", "mobile.twitter.com"})
_WEIBO_HINTS = ("weibo.com", "weibo.cn")
_BILI_HINTS = ("bilibili.com", "b23.tv")


def _host(url: str) -> str:
    host = urlparse(url.strip()).netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    return host


def is_x_url(url: str) -> bool:
    h = _host(url)
    return h in _X_HOSTS or h.endswith(".x.com") or h.endswith(".twitter.com")


def is_weibo_url(url: str) -> bool:
    h = _host(url)
    return any(x in h for x in _WEIBO_HINTS)


def is_bilibili_url(url: str) -> bool:
    h = _host(url)
    return any(x in h for x in _BILI_HINTS)


def search_result_allowed(url: str, plan_id: str) -> bool:
    """搜索引擎常返回挂错计划的结果（如 site:weibo 却给到 x.com），此处按真实 URL 硬校验。"""
    if plan_id == "site_weibo":
        return is_weibo_url(url)
    if plan_id == "site_bilibili":
        return is_bilibili_url(url)
    if plan_id in ("news_general", "news_en"):
        if is_x_url(url) or is_weibo_url(url) or is_bilibili_url(url):
            return False
    return True


def source_for_news_url(url: str) -> str:
    return "search_news"