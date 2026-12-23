"""Start the InsightPilot backend for local development on 127.0.0.1:8000.

main.py calls Azure OpenAI once at import time. If Azure is not reachable (for
example, no API key or no network), that call fails and the backend cannot
start. This runner skips only that startup ping. All real AI calls still go to
Azure and fail with a normal error if Azure is unavailable.

Use it only for local development. Run it with the backend virtualenv:
    .venv/Scripts/python.exe scripts/run_backend_local.py   (Windows)
    .venv/bin/python scripts/run_backend_local.py           (Linux/macOS)
"""
import os
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent / "backend"
os.chdir(BACKEND)
sys.path.insert(0, str(BACKEND))

import utils.azure_openai_llm as llm_mod


class _StartupCheckStub:
    def invoke(self, *args, **kwargs):
        return "Azure startup ping skipped in local run"


_orig_create_llm = llm_mod.AzureLLMFactory.create_llm


def _create_llm(streaming=True, **kwargs):
    if streaming is False and not kwargs:
        return _StartupCheckStub()
    return _orig_create_llm(streaming=streaming, **kwargs)


llm_mod.AzureLLMFactory.create_llm = staticmethod(_create_llm)

import uvicorn

if __name__ == "__main__":
    uvicorn.run("main:app", host="127.0.0.1", port=8000, log_level="info")
