"""
TVBox 源解析引擎
================
支持加载用户配置的 TVBox JSON，调用其中的 CMS API 源（type=1）进行搜索、详情、播放。

不主动爬取视频，只解析配置并代理请求。
"""

import json
import threading
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse

import requests

# 默认超时与重试
REQUEST_TIMEOUT = 15
SEARCH_TIMEOUT = 5  # 搜索单个源的超时更短，快速失败
MAX_RETRIES = 2
MAX_SEARCH_WORKERS = 5

# 本地配置缓存路径
CONFIG_PATH = Path(__file__).parent / "data" / "tvbox_config.json"


def _safe_get(data: dict, *keys, default=None):
    """安全多级取值。"""
    for k in keys:
        if not isinstance(data, dict):
            return default
        data = data.get(k, default)
        if data is None:
            return default
    return data


def _ensure_list(value):
    """确保返回列表。"""
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


class TVBoxSource:
    """单个 TVBox 源站点封装。"""

    def __init__(self, raw: dict):
        self.raw = raw
        self.key = str(raw.get("key", "")).strip()
        self.name = str(raw.get("name", self.key)).strip()
        self.api = str(raw.get("api", "")).strip()
        self.source_type = int(raw.get("type", 1))
        self.searchable = bool(raw.get("searchable", 1))
        self.quick_search = bool(raw.get("quickSearch", 0))
        self.filterable = bool(raw.get("filterable", 0))

    def is_cms(self) -> bool:
        return self.source_type == 1 and self.api.startswith("http")

    def __repr__(self):
        return f"<TVBoxSource {self.key} {self.name}>"


class TVBoxConfig:
    """TVBox 配置管理。"""

    def __init__(self, path: Path = CONFIG_PATH):
        self.path = path
        self.raw: dict = {}
        self.sources: list[TVBoxSource] = []
        self.parses: list[dict] = []
        self.loaded_at: float = 0.0
        self.load()

    @property
    def loaded(self) -> bool:
        return self.loaded_at > 0 and bool(self.sources)

    def load(self) -> bool:
        """从本地缓存加载配置。"""
        if not self.path.exists():
            self.raw = {}
            self.sources = []
            self.parses = []
            return False
        try:
            self.raw = json.loads(self.path.read_text(encoding="utf-8"))
            self._parse()
            self.loaded_at = time.time()
            return True
        except Exception as exc:
            print(f"[TVBox] 加载配置失败: {exc}")
            self.raw = {}
            self.sources = []
            self.parses = []
            return False

    @staticmethod
    def _strip_comments(text: str) -> str:
        """去除 JSON 中的 // 和 /* */ 注释（TVBox 配置常见写法）。"""
        import re

        # 先去除 /* ... */ 多行注释
        text = re.sub(r"/\*.*?\*/", "", text, flags=re.DOTALL)
        # 去除 // 行注释
        lines = []
        for line in text.splitlines():
            stripped = line
            in_string = False
            escape = False
            for i, ch in enumerate(line):
                if escape:
                    escape = False
                    continue
                if ch == "\\":
                    escape = True
                    continue
                if ch == '"':
                    in_string = not in_string
                    continue
                if not in_string and ch == "/" and i + 1 < len(line) and line[i + 1] == "/":
                    stripped = line[:i]
                    break
            lines.append(stripped)
        return "\n".join(lines)

    def load_from_text(self, text: str) -> bool:
        """从文本加载配置并持久化（原子写入，避免并发读取到半截文件）。"""
        try:
            clean = self._strip_comments(text)
            parsed = json.loads(clean)
            self.raw = parsed
            self._parse()
            self.loaded_at = time.time()
            self.path.parent.mkdir(parents=True, exist_ok=True)
            # 原子写入：先写临时文件，再重命名
            tmp_path = self.path.with_suffix(self.path.suffix + ".tmp")
            tmp_path.write_text(clean, encoding="utf-8")
            tmp_path.replace(self.path)
            return True
        except Exception as exc:
            print(f"[TVBox] 解析配置失败: {exc}")
            return False

    def load_from_url(self, url: str, timeout: int = REQUEST_TIMEOUT) -> bool:
        """从 URL 拉取配置并持久化。"""
        try:
            resp = requests.get(url, timeout=timeout)
            resp.raise_for_status()
            return self.load_from_text(resp.text)
        except Exception as exc:
            print(f"[TVBox] 从 URL 加载配置失败: {exc}")
            return False

    def _parse(self):
        """解析 sites 和 parses。"""
        sites = _ensure_list(self.raw.get("sites"))
        self.sources = [TVBoxSource(s) for s in sites]
        self.parses = _ensure_list(self.raw.get("parses"))

    def list_sources(self, only_cms: bool = True, only_searchable: bool = True) -> list[dict]:
        """列出可用源。"""
        result = []
        for s in self.sources:
            if only_cms and not s.is_cms():
                continue
            if only_searchable and not s.searchable:
                continue
            result.append(
                {
                    "key": s.key,
                    "name": s.name,
                    "api": s.api,
                    "type": s.source_type,
                    "searchable": s.searchable,
                }
            )
        return result

    def get_source(self, key: str) -> TVBoxSource | None:
        for s in self.sources:
            if s.key == key:
                return s
        return None

    # ============================================================
    # CMS API 代理
    # ============================================================

    def _cms_request(
        self,
        api: str,
        params: dict,
        timeout: int = REQUEST_TIMEOUT,
        retries: int = MAX_RETRIES,
    ) -> dict | None:
        """向 CMS API 发起请求，自动处理 JSON/XML。"""
        parsed = urlparse(api)
        base = f"{parsed.scheme}://{parsed.netloc}{parsed.path}"
        existing = {k: v[0] if len(v) == 1 else v for k, v in parse_qs(parsed.query).items()}
        merged = {**existing, **params}
        url = f"{base}?{urlencode(merged, doseq=True)}"
        last_exc = None
        for attempt in range(retries + 1):
            try:
                resp = requests.get(url, timeout=timeout)
                resp.raise_for_status()
                text = resp.text.strip()
                if text.startswith("<?xml") or text.startswith("<rss"):
                    return self._parse_xml(text)
                return resp.json()
            except Exception as exc:
                last_exc = exc
                if attempt < retries:
                    time.sleep(0.5 * (attempt + 1))
        print(f"[TVBox] CMS 请求失败: {url} -> {last_exc}")
        return None

    @staticmethod
    def _parse_xml(text: str) -> dict:
        """把苹果 CMS 返回的 XML 转成类 JSON 结构。"""
        root = ET.fromstring(text)
        result = {
            "code": 1,
            "page": 1,
            "pagecount": 0,
            "limit": 0,
            "total": 0,
            "list": [],
        }
        list_elem = root.find("list")
        if list_elem is not None:
            for attr in ["page", "pagecount", "pagesize", "recordcount"]:
                val = list_elem.get(attr)
                if val and val.isdigit():
                    key = {"pagesize": "limit", "recordcount": "total"}.get(attr, attr)
                    result[key] = int(val)
            for video in list_elem.findall("video"):
                item = {child.tag: (child.text or "") for child in video}
                result["list"].append(item)
        detail_elem = root.find("detail") or root.find("vod")
        if detail_elem is not None:
            result["list"] = [{child.tag: (child.text or "") for child in detail_elem}]
        return result

    def _search_source(self, keyword: str, source: TVBoxSource) -> list[dict]:
        """在单个源中搜索影片。搜索场景快速失败，不重试。"""
        if not source.is_cms() or not source.searchable:
            return []
        data = self._cms_request(
            source.api,
            {"ac": "videolist", "wd": keyword},
            timeout=SEARCH_TIMEOUT,
            retries=0,
        )
        if not data:
            return []
        results = []
        for item in _ensure_list(data.get("list", [])):
            item["_source_key"] = source.key
            item["_source_name"] = source.name
            results.append(item)
        return results

    def search(self, keyword: str, source_key: str | None = None) -> list[dict]:
        """搜索影片。多源并发，缩短整体等待时间。"""
        sources = [self.get_source(source_key)] if source_key else self.sources
        sources = [s for s in sources if s is not None]
        if not sources:
            return []

        results: list[dict] = []
        workers = min(len(sources), MAX_SEARCH_WORKERS)
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = {pool.submit(self._search_source, keyword, s): s for s in sources}
            for future in as_completed(futures):
                try:
                    results.extend(future.result())
                except Exception as exc:
                    source = futures[future]
                    print(f"[TVBox] 源 {source.name} 搜索异常: {exc}")
        return results

    def detail(self, source_key: str, vod_id: str) -> dict | None:
        """获取影片详情（含剧集）。"""
        s = self.get_source(source_key)
        if not s or not s.is_cms():
            return None
        data = self._cms_request(s.api, {"ac": "detail", "ids": vod_id})
        if not data:
            return None
        items = _ensure_list(data.get("list", []))
        if not items:
            return None
        item = items[0]
        item["_source_key"] = s.key
        item["_source_name"] = s.name
        # 把 vod_play_url 拆成剧集列表
        item["_episodes"] = self._parse_episodes(item)
        return item

    @staticmethod
    def _parse_episodes(item: dict) -> list[dict]:
        """解析 vod_play_url / vod_play_note 为结构化剧集列表。"""
        play_url = str(item.get("vod_play_url", "")).strip()
        play_from = str(item.get("vod_play_from", "")).strip()
        if not play_url:
            return []

        episodes = []
        # 多个播放源用 $$$ 分隔
        groups = play_url.split("$$$")
        froms = play_from.split("$$$") if play_from else ["默认"]
        for idx, group in enumerate(groups):
            source_name = froms[idx] if idx < len(froms) else f"源{idx + 1}"
            eps = []
            for ep in group.split("#"):
                if "$" not in ep:
                    continue
                name, url = ep.split("$", 1)
                eps.append({"name": name.strip(), "url": url.strip()})
            if eps:
                episodes.append({"flag": source_name, "list": eps})
        return episodes

    # ============================================================
    # 播放链接解析
    # ============================================================

    def resolve_play_url(self, play_page_url: str) -> str | None:
        """
        通过 TVBox parses 解析真实播放地址。
        返回 m3u8/mp4 直链，解析失败返回 None。
        """
        if not play_page_url or not self.parses:
            return None

        for p in self.parses:
            ptype = int(p.get("type", 0))
            pname = p.get("name", "")
            purl = p.get("url", "")
            if not purl:
                continue
            try:
                if ptype == 1:
                    # JSON 解析接口
                    api = purl + play_page_url
                    resp = requests.get(api, timeout=REQUEST_TIMEOUT)
                    resp.raise_for_status()
                    data = resp.json()
                    real = _safe_get(data, "url", default="") or _safe_get(
                        data, "data", "url", default=""
                    )
                    if real:
                        return real
                else:
                    # 网页解析接口：直接构造跳转/解析链接
                    # 典型格式：https://parse.example.com/?url=ENCODED_URL
                    if "{" in purl:
                        # 占位符格式，简单替换
                        api = purl.replace("{url}", play_page_url).replace("{name}", "")
                    else:
                        api = purl + play_page_url
                    # 先尝试 GET 看是否返回 JSON
                    resp = requests.get(api, timeout=REQUEST_TIMEOUT, allow_redirects=True)
                    resp.raise_for_status()
                    text = resp.text.strip()
                    if text.startswith("{"):
                        data = resp.json()
                        real = _safe_get(data, "url", default="") or _safe_get(
                            data, "data", "url", default=""
                        )
                        if real:
                            return real
                    # 否则返回解析页 URL，由前端播放器打开
                    return api
            except Exception as exc:
                print(f"[TVBox] parse {pname} 失败: {exc}")
                continue
        return None


# 全局单例（线程安全）
_config: TVBoxConfig | None = None
_config_lock = threading.Lock()

# 经验证可用且精简的默认源 URL
_DEFAULT_HEALTHY_SOURCE = "https://dxawi.github.io/0/0.json"
_MAX_SANE_SOURCES = 20  # 超过此数量认为配置膨胀


def get_config() -> TVBoxConfig:
    """获取全局 TVBox 配置实例（线程安全）。

    启动时如果本地缓存的配置膨胀（>20 源），自动替换为精简源，
    避免开机后首次搜索遍历 200+ 死源导致超时；
    如果本地无有效配置，尝试短超时加载默认精简源，失败则保持未加载，
    由前端提示用户手动配置，避免首次点击长时间无响应。
    """
    global _config
    if _config is None:
        with _config_lock:
            if _config is None:
                _config = TVBoxConfig()
                # 情况 1：膨胀配置 → 自动替换为精简源
                if len(_config.sources) > _MAX_SANE_SOURCES:
                    print(f"[TVBox] 检测到膨胀配置 ({len(_config.sources)} 源)，自动切换精简源...")
                    if _config.load_from_url(_DEFAULT_HEALTHY_SOURCE, timeout=8):
                        print(
                            f"[TVBox] 自愈完成: {len(_config.sources)} 源 ({len(_config.list_sources(only_cms=True, only_searchable=True))} 可搜索)"
                        )
                    else:
                        print("[TVBox] 网络自愈失败，请手动加载 TVBox 源")
                # 情况 2：无有效配置 → 短超时加载默认源，避免首次点击长时间卡死
                elif not _config.loaded:
                    print("[TVBox] 本地无有效配置，尝试加载默认源...")
                    _config.load_from_url(_DEFAULT_HEALTHY_SOURCE, timeout=8)
    return _config


def reload_config() -> TVBoxConfig:
    """强制重新加载配置（线程安全）。"""
    global _config
    with _config_lock:
        _config = TVBoxConfig()
    return _config
