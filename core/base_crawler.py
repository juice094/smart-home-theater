"""
通用爬虫框架 (BaseCrawler)
===========================
可复用基类，支持：
  - 配置化请求头 / Cookie 持久化
  - 速率控制（延时 + 批次冷却）
  - 中间结果自动保存（CSV/JSON）
  - 反爬策略：重试 / User-Agent 轮换 / 代理支持
  - 与 Selenium 集成接口

用法：
  class MyCrawler(BaseCrawler):
      PLATFORM = "bilibili"
      BASE_URL = "https://api.bilibili.com"

      def parse_list(self, data): ...
      def fetch_detail(self, id): ...

  crawler = MyCrawler()
  crawler.run()
"""

import csv
import hashlib
import json
import pickle
import random
import re
import time
from abc import ABC, abstractmethod
from pathlib import Path

import requests

# ============================================================
# 配置常量
# ============================================================

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36 Edg/126.0.0.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
]


# ============================================================
# 基类
# ============================================================


class BaseCrawler(ABC):
    """通用爬虫基类。子类需定义 PLATFORM 和 BASE_URL。"""

    # ---- 子类必须定义 ----
    PLATFORM: str = "generic"  # 平台名（用于目录命名）
    BASE_URL: str = ""  # 基础 URL

    # ---- 可覆盖的配置 ----
    REQUEST_DELAY: tuple = (1.0, 3.0)  # 请求间隔 (min, max) 秒
    BATCH_SIZE: int = 20  # 每批请求数
    BATCH_COOLDOWN: int = 30  # 批次间隔 秒
    MAX_RETRIES: int = 3  # 最大重试次数
    TIMEOUT: int = 15  # 请求超时 秒
    OUTPUT_FORMAT: str = "csv"  # csv | json

    def __init__(self, data_dir: Path | None = None, verify_ssl: bool = True):
        self.verify_ssl = verify_ssl
        self._setup_dirs(data_dir)
        self._setup_session()
        self.results: list[dict] = []
        self.failed: list[str] = []

    # ---- 目录设置 ----

    def _setup_dirs(self, data_dir: Path | None):
        base = data_dir or (Path(__file__).parent.parent / "data" / self.PLATFORM)
        self.cookie_dir = base / "cookies"
        self.output_dir = base / "output"
        self.cache_dir = base / "cache"
        for d in [self.cookie_dir, self.output_dir, self.cache_dir]:
            d.mkdir(parents=True, exist_ok=True)

    # ---- HTTP Session ----

    def _setup_session(self):
        self.session = requests.Session()
        self._rotate_ua()

    def _rotate_ua(self):
        self.session.headers.update(
            {
                "User-Agent": random.choice(USER_AGENTS),
                "Accept": "application/json, text/html, */*",
                "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            }
        )

    # ---- Cookie 持久化 ----

    @property
    def cookie_path(self) -> Path:
        return self.cookie_dir / f"{self.PLATFORM}.pkl"

    def save_cookies(self):
        with open(self.cookie_path, "wb") as f:
            pickle.dump(self.session.cookies, f)

    def load_cookies(self) -> bool:
        if not self.cookie_path.exists():
            return False
        try:
            with open(self.cookie_path, "rb") as f:
                self.session.cookies.update(pickle.load(f))
            return True
        except Exception:
            return False

    # ---- 请求方法 ----

    def get(self, url: str, params: dict = None, **kwargs) -> requests.Response | None:
        """带重试和延时的 GET 请求。"""
        self._rotate_ua()
        kwargs.setdefault("timeout", self.TIMEOUT)
        kwargs.setdefault("verify", self.verify_ssl)
        for attempt in range(self.MAX_RETRIES):
            try:
                resp = self.session.get(url, params=params, **kwargs)
                if resp.status_code == 429:
                    wait = (attempt + 1) * 10
                    print(f"  ⚠️ 429 限流，等待 {wait}s...")
                    time.sleep(wait)
                    continue
                resp.raise_for_status()
                return resp
            except requests.RequestException as e:
                if attempt < self.MAX_RETRIES - 1:
                    time.sleep(2**attempt)
                else:
                    print(f"  ❌ 请求失败 [{url[:60]}]: {e}")
                    return None
        return None

    def get_json(self, url: str, params: dict = None, **kwargs) -> dict | None:
        """GET 并解析 JSON。"""
        resp = self.get(url, params, **kwargs)
        if resp:
            try:
                return resp.json()
            except json.JSONDecodeError:
                pass
        return None

    def post_json(self, url: str, data: dict = None, **kwargs) -> dict | None:
        """POST JSON 并解析返回。"""
        self._rotate_ua()
        kwargs.setdefault("timeout", self.TIMEOUT)
        kwargs.setdefault("verify", self.verify_ssl)
        try:
            resp = self.session.post(url, json=data, **kwargs)
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            print(f"  ❌ POST 失败 [{url[:60]}]: {e}")
            return None

    # ---- 速率控制 ----

    def delay(self):
        time.sleep(random.uniform(*self.REQUEST_DELAY))

    def batch_cooldown(self):
        print(f"  ⏸️  批次冷却 {self.BATCH_COOLDOWN}s...")
        time.sleep(self.BATCH_COOLDOWN)

    # ---- 中间结果保存 ----

    def save_results(self, filename: str = None):
        """保存当前结果到文件。"""
        name = filename or f"{self.PLATFORM}_results"
        if self.OUTPUT_FORMAT == "csv" and self.results:
            self._save_csv(name)
        else:
            self._save_json(name)

        if self.failed:
            fail_path = self.output_dir / f"{name}_failed.json"
            with open(fail_path, "w", encoding="utf-8") as f:
                json.dump(self.failed, f, ensure_ascii=False, indent=2)

    def _save_csv(self, name: str):
        if not self.results:
            return
        path = self.output_dir / f"{name}.csv"
        columns = list(self.results[0].keys())
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=columns)
            writer.writeheader()
            writer.writerows(self.results)
        print(f"  💾 已保存 {len(self.results)} 条 → {path}")

    def _save_json(self, name: str):
        path = self.output_dir / f"{name}.json"
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.results, f, ensure_ascii=False, indent=2)
        print(f"  💾 已保存 {len(self.results)} 条 → {path}")

    # ---- 缓存 ----

    def cache_get(self, key: str) -> dict | None:
        path = self.cache_dir / f"{key}.json"
        if path.exists():
            with open(path, encoding="utf-8") as f:
                return json.load(f)
        return None

    def cache_set(self, key: str, data: dict):
        with open(self.cache_dir / f"{key}.json", "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)

    @staticmethod
    def cache_key(*args) -> str:
        raw = "|".join(str(a) for a in args)
        return hashlib.md5(raw.encode()).hexdigest()[:12]

    # ---- 工具 ----

    @staticmethod
    def clean_text(text: str) -> str:
        if not isinstance(text, str):
            text = str(text)
        for ch in ["\xa0", "　", "​", "﻿", "\r"]:
            text = text.replace(ch, " ")
        return " ".join(text.split())

    @staticmethod
    def extract_id(url: str, pattern: str = r"/(\d+)/?") -> str | None:
        m = re.search(pattern, url)
        return m.group(1) if m else None

    # ---- 主流程（子类实现） ----

    @abstractmethod
    def collect_list(self, page: int = 1) -> list[dict]:
        """获取一页列表数据。返回 dict 列表。"""
        ...

    @abstractmethod
    def collect_detail(self, item: dict) -> dict:
        """获取单项详情。返回补充后的 dict。"""
        ...

    def run(self, pages: int = 1, collect_details: bool = True):
        """主运行流程。"""
        print(f"\n{'=' * 60}")
        print(f"  🕷️ {self.PLATFORM} 爬虫启动")
        print(f"  页数: {pages} | 详情: {collect_details}")
        print(f"{'=' * 60}")

        total = 0
        for p in range(1, pages + 1):
            print(f"\n[第 {p}/{pages} 页]")
            items = self.collect_list(page=p)
            print(f"  📄 列表: {len(items)} 条")

            enriched = []
            for i, item in enumerate(items):
                if collect_details:
                    detail = self.collect_detail(item)
                    item.update(detail)
                    self.delay()
                enriched.append(item)

                if (i + 1) % 10 == 0:
                    print(f"    ... {i + 1}/{len(items)}")

            total += len(enriched)
            self.results.extend(enriched)
            self.save_results()

            if p < pages:
                self.batch_cooldown()

        print(f"\n{'=' * 60}")
        print(f"  ✅ 完成！共 {total} 条")
        print(f"{'=' * 60}")


# ============================================================
# Selenium 辅助
# ============================================================


class SeleniumHelper:
    """Selenium 辅助类 — Cookie 导入导出、登录检测。"""

    @staticmethod
    def create_edge(headless: bool = False):
        from selenium import webdriver
        from selenium.webdriver.edge.options import Options

        opts = Options()
        if headless:
            opts.add_argument("--headless=new")
        opts.add_argument("--disable-blink-features=AutomationControlled")
        opts.add_experimental_option("excludeSwitches", ["enable-automation"])
        opts.add_argument("--window-size=1400,900")
        driver = webdriver.Edge(options=opts)
        driver.execute_cdp_cmd(
            "Page.addScriptToEvaluateOnNewDocument",
            {"source": "Object.defineProperty(navigator, 'webdriver', {get: () => undefined});"},
        )
        return driver

    @staticmethod
    def save_cookies(driver, path: Path):
        cookies = driver.get_cookies()
        with open(path, "wb") as f:
            pickle.dump(cookies, f)
        print(f"  💾 Cookie → {path}")

    @staticmethod
    def load_cookies(driver, path: Path) -> bool:
        if not path.exists():
            return False
        with open(path, "rb") as f:
            cookies = pickle.load(f)
        for c in cookies:
            try:
                if "sameSite" in c:
                    del c["sameSite"]
                driver.add_cookie(c)
            except Exception:
                pass
        return len(cookies) > 0


# ============================================================
# 测试入口
# ============================================================

if __name__ == "__main__":
    print("BaseCrawler — 通用爬虫框架")
    print("用法: 继承 BaseCrawler，实现 collect_list() 和 collect_detail()")
    print()
    print("内置工具:")
    print("  - Session 管理 + Cookie 持久化 (pickle)")
    print("  - 自动重试 + User-Agent 轮换")
    print("  - 速率控制 (延时 + 批次冷却)")
    print("  - 中间结果保存 (CSV/JSON)")
    print("  - 请求缓存 (cache_get/set)")
    print("  - Selenium 辅助 (SeleniumHelper)")
