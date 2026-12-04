"""robots.txt compliance checker. Reads robots.txt before crawling any path."""
import sys
from pathlib import Path
from urllib.robotparser import RobotFileParser
import requests

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE = "https://www.alloschool.com"
UA = "AlloschoolScraper/1.0 educational-research (+contact@project.ma)"
CACHE = Path(__file__).resolve().parent.parent / "discovery" / "evidence" / "robots.txt"


class RobotsChecker:
    def __init__(self, user_agent: str = UA, cache_path: Path = CACHE):
        self.user_agent = user_agent
        self.parser = RobotFileParser()
        if cache_path.exists():
            self.parser.parse(cache_path.read_text(encoding="utf-8").splitlines())
            self.crawl_delay = self.parser.crawl_delay(self.user_agent) or 10
        else:
            resp = requests.get(BASE + "/robots.txt", timeout=40,
                                 headers={"User-Agent": user_agent})
            resp.raise_for_status()
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            cache_path.write_bytes(resp.content)
            self.parser.parse(resp.text.splitlines())
            self.crawl_delay = self.parser.crawl_delay(self.user_agent) or 10
        # observed live value on 2026-12-01 was 10s; never go below it
        self.crawl_delay = max(10.0, float(self.crawl_delay))

    def can_fetch(self, url: str) -> bool:
        return self.parser.can_fetch(self.user_agent, url)

    def delay(self) -> float:
        return self.crawl_delay
