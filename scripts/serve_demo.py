# -*- coding: utf-8 -*-
"""Offline web demo server: business API + Vue demo page, no API key needed.

Run:  D:\\codex\\agent-base\\.venv\\Scripts\\python.exe scripts\\serve_demo.py
Then open http://localhost:8010
"""
import json
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "tools"))

import uvicorn
from fastapi.staticfiles import StaticFiles

from pbutler.api import create_app
from pbutler.report_pipeline import MockExtractor


class DemoProvider:
    """Offline stand-in for qwen-plus: really calls the guideline tool, then
    composes a reply from the tool result. Red flags never reach this class."""

    def chat(self, messages, tools=None, temperature=0.3):
        # only consider the current turn: messages after the last user message
        last_user = max(i for i, m in enumerate(messages) if m.get("role") == "user")
        turn = messages[last_user + 1:]
        has_tool_result = any(m.get("role") == "tool" for m in turn)
        if not has_tool_result and tools:
            user = messages[last_user].get("content", "")
            return {"role": "assistant", "content": "",
                    "tool_calls": [{"id": "demo-1", "type": "function",
                                    "function": {"name": "search_guideline",
                                                 "arguments": json.dumps({"query": user},
                                                                         ensure_ascii=False)}}]}
        hits = []
        for m in turn:
            if m.get("role") == "tool":
                try:
                    hits += json.loads(m.get("content", "{}")).get("hits", [])
                except (ValueError, TypeError):
                    pass
        if hits:
            h = hits[0]
            text = (f"（离线演示回复）关于你的问题，指南建议：{h['text']}\n"
                    f"来源：{h['source']}（{h['version']}）。请结合产检医生的意见执行。")
        else:
            text = "（离线演示回复）这个问题我没有检索到指南依据，不能给出结论，建议咨询你的产检医生。"
        return {"role": "assistant", "content": text}


def main():
    data_dir = PROJECT / "data" / "webdemo"
    data_dir.mkdir(parents=True, exist_ok=True)
    app = create_app(data_dir / "pbutler.db", PROJECT / "agents" / "pregnancy.yaml",
                     provider=DemoProvider(), extractor=MockExtractor(),
                     data_dir=data_dir / "agent")
    app.mount("/", StaticFiles(directory=str(PROJECT / "web"), html=True), name="web")
    uvicorn.run(app, host="127.0.0.1", port=8010)


if __name__ == "__main__":
    main()
