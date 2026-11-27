# -*- coding: utf-8 -*-
"""Offline end-to-end demo: no API key needed (MockProvider + MockExtractor).

Run:  D:\\codex\\agent-base\\.venv\\Scripts\\python.exe scripts\\demo_offline.py
"""
import json
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "tools"))

from agentbase.config import load_agent
from agentbase.providers import MockProvider

from pbutler import db, scheduler
from pbutler.chat_service import ChatService
from pbutler.report_pipeline import MockExtractor, process_report, interpretation_message

tmp = Path(tempfile.mkdtemp(prefix="pbutler-demo-"))
db_path = tmp / "pbutler.db"
conn = db.connect(db_path)

print("=" * 60)
print("1) 建档：孕 26 周，GDM 标签")
due = (date.today() + timedelta(weeks=14)).isoformat()
profile = db.create_profile(conn, "demo-user", due, conditions=["GDM"])
print(f"   预产期 {due}，合并症 {profile['conditions']}")

print("=" * 60)
print("2) 上传糖耐报告（MockExtractor 模拟 qwen-vl 抽取）")
result = process_report(conn, "demo-user", "ogtt", date.today().isoformat(), "", MockExtractor())
for m in result["measurements"]:
    print(f"   {m['code']}: {m['value']} {m['unit']} -> {m['status']}")
print(f"   异常项: {result['abnormal']}，自动创建跟进任务 {len(result['tasks_created'])} 条")

print("=" * 60)
print("3) 调度器 tick：产检计划 + 到期提醒")
notes = scheduler.tick(conn)
for n in notes:
    print(f"   [{'加急' if n['urgent'] else '常规'}] {n['text']}")
if not notes:
    print("   （当前无 3 天内到期任务；糖耐窗口任务已入档）")
for t in db.open_tasks(conn, "demo-user"):
    print(f"   待办: {t['title']}  到期 {t['due_date']}  触发={t['trigger_type']}")

print("=" * 60)
print("4) 对话：报告解读（MockProvider 脚本化模型响应）")
provider = MockProvider([
    {"role": "assistant", "content": "",
     "tool_calls": [{"id": "c1", "type": "function",
                     "function": {"name": "search_guideline",
                                  "arguments": json.dumps({"query": "糖耐 OGTT 血糖 界值"})}}]},
    {"role": "assistant", "content":
        "你的糖耐结果：空腹 4.8 正常；2 小时 8.9，超过 8.5 的界值，提示需要产科进一步评估。"
        "已为你安排 2 天后的复查提醒。建议挂产科门诊，由医生结合你的 GDM 标签制定饮食与监测方案。"
        "来源：中华医学会围产医学分会妊娠期高血糖诊治指南（草案摘要，待审核）。"},
])
svc = ChatService(load_agent(PROJECT / "agents" / "pregnancy.yaml"), db_path,
                  provider=provider, data_dir=tmp / "agentdata")
out = svc.chat("demo-user", interpretation_message(result))
print("   Agent:", out["reply"].replace("\n", "\n   "))
print(f"   步数={out['steps']}，安全过滤命中={out['violations']}")

print("=" * 60)
print("5) 红旗症状：规则引擎直接拦截，不调用模型")
out = svc.chat("demo-user", "我刚才出血了，还伴着腹痛")
print(f"   red_flag={out['red_flag']} rule={out['rule_id']} steps={out['steps']}")
print("   固定话术:", out["reply"])

print("=" * 60)
print(f"演示完成。数据目录: {tmp}")
