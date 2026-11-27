"""Chat service: pre-check -> profile injection -> AgentLoop -> post-filter.

Kernel is untouched: per-request we clone the AgentSpec with
dataclasses.replace and render the profile summary into {profile_summary}.
Red-flag hits never reach the model.
"""
from __future__ import annotations

import dataclasses
from datetime import date
from pathlib import Path

from agentbase.config import AgentSpec, load_agent
from agentbase.loop import AgentLoop
from agentbase.memory import SessionStore
from agentbase.providers import build_provider

from . import db, safety, summary


class ChatService:
    def __init__(self, spec: AgentSpec, db_path: str | Path, provider=None,
                 data_dir: str | Path | None = None):
        self.spec = spec
        self.db_path = str(db_path)
        self.provider = provider if provider is not None else build_provider(spec.model)
        self.store = SessionStore(data_dir)

    @classmethod
    def from_yaml(cls, yaml_path: str | Path, db_path: str | Path, provider=None,
                  data_dir: str | Path | None = None) -> "ChatService":
        return cls(load_agent(yaml_path), db_path, provider, data_dir)

    def chat(self, user_id: str, message: str, today: date | None = None) -> dict:
        conn = db.connect(self.db_path)
        # 1) red-flag pre-check: deterministic, zero model dependency
        hit = safety.precheck(message)
        if hit:
            db.log_triage(conn, user_id, message, hit["rule_id"], hit["level"],
                          hit["script_version"])
            return {"reply": hit["reply"], "session_id": None, "red_flag": True,
                    "rule_id": hit["rule_id"], "steps": 0, "violations": []}
        # 2) inject profile summary without touching the kernel
        profile_summary = summary.render(conn, user_id, today)
        prompt = self.spec.system_prompt.replace("{profile_summary}", profile_summary)
        spec = dataclasses.replace(self.spec, system_prompt=prompt)
        # 3) run the base AgentLoop; one session per user
        loop = AgentLoop(spec, provider=self.provider, store=self.store)
        result = loop.run(message, session_id=f"u-{user_id}")
        # 4) post-filter before anything reaches the user
        reply, violations = safety.post_filter(result.reply)
        return {"reply": reply, "session_id": result.session_id, "red_flag": False,
                "rule_id": None, "steps": result.steps, "violations": violations,
                "tool_calls": result.tool_calls}
