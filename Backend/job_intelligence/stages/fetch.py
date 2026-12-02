"""Page fetching stage and fetcher interface."""

import sys
from pathlib import Path
from typing import Protocol

from ..support.pipeline_config import PipelineConfig


class Fetcher(Protocol):
    def fetch(self, url: str) -> str: ...


class PersistentChromeFetcher:
    """Attach to the apply agent's existing logged-in Chrome over CDP."""

    def __init__(self, cdp_url: str | None = None):
        self.cdp_url = cdp_url or PipelineConfig.CHROME_CDP

    def fetch(self, url: str) -> str:
        try:
            apply_agent_dir = Path(__file__).resolve().parents[3] / "apply_agent"
            apply_agent_path = str(apply_agent_dir)
            if apply_agent_path not in sys.path:
                sys.path.insert(0, apply_agent_path)
            from apply_agent import ensure_chrome
        except ImportError as exc:
            raise RuntimeError(
                "Run the JD pipeline from Backend so it can reuse apply_agent.ensure_chrome."
            ) from exc
        finally:
            if "apply_agent_path" in locals() and sys.path[0] == apply_agent_path:
                sys.path.pop(0)

        with ensure_chrome() as context:
            page = context.new_page()
            try:
                page.goto(url, wait_until="domcontentloaded", timeout=45000)
                try:
                    page.wait_for_load_state("networkidle", timeout=5000)
                except Exception:
                    pass
                return page.content()
            finally:
                page.close()
