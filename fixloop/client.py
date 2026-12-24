"""Small client for the Grok Responses API (standard library only)."""
import json
import os
import time
import urllib.error
import urllib.request

BASE_URL = "https://api.grok.com/v1"
MODEL = "grok-4.7"
# USD per 1M tokens for prompts under 200k. Check docs.grok.com/docs/models before relying on it.
PRICE = {"input": 2.00, "cached": 0.50, "output": 6.00}


class GrokError(RuntimeError):
    pass


class GrokClient:
    def __init__(self, api_key=None, base_url=None, model=None, retries=3, timeout=120):
        self.api_key = api_key or os.environ.get("XAI_API_KEY")
        if not self.api_key:
            raise GrokError("Set XAI_API_KEY first.")
        self.base_url = (base_url or os.environ.get("GROK_BASE_URL") or BASE_URL).rstrip("/")
        self.model = model or os.environ.get("GROK_MODEL") or MODEL
        self.retries, self.timeout = retries, timeout

    def respond(self, items, tools, previous_response_id=None):
        body = {"model": self.model, "input": items, "tools": tools}
        if previous_response_id:
            body["previous_response_id"] = previous_response_id
        request = urllib.request.Request(
            self.base_url + "/responses",
            data=json.dumps(body).encode(),
            headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json",
                     "User-Agent": "fixloop"},
        )
        for attempt in range(self.retries + 1):
            try:
                with urllib.request.urlopen(request, timeout=self.timeout) as reply:
                    return json.load(reply)
            except urllib.error.HTTPError as err:
                detail = err.read().decode(errors="replace")[:500]
                if err.code not in (429, 500, 502, 503, 504) or attempt == self.retries:
                    raise GrokError(f"HTTP {err.code}: {detail}") from err
            except (urllib.error.URLError, TimeoutError) as err:
                if attempt == self.retries:
                    raise GrokError(f"Could not reach the API: {err}") from err
            time.sleep(2 ** attempt)


def cost_usd(usage):
    cached = usage["cached"]
    return ((usage["input"] - cached) * PRICE["input"] + cached * PRICE["cached"]
            + usage["output"] * PRICE["output"]) / 1_000_000
