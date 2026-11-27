"""Guideline RAG corpus (seed set) + deterministic keyword retrieval.

DRAFT CONTENT: chunks are summaries written for the MVP skeleton. Production
corpus must only contain advisor-reviewed authoritative guidelines with source
and version. Retrieval is plain keyword scoring for MVP; V1 moves to
sqlite-vec / pgvector behind the same search() interface.
"""
from __future__ import annotations

CORPUS: list[dict] = [
    {"id": "g_ogtt", "topic": "糖耐量试验",
     "source": "中华医学会围产医学分会妊娠期高血糖诊治指南（草案摘要，待审核）", "version": "draft-0.1",
     "keywords": ["糖耐", "OGTT", "血糖", "妊娠糖尿病", "筛查", "24周", "28周"],
     "text": "妊娠 24 至 28 周建议行 75g OGTT 筛查。空腹、服糖后 1 小时、2 小时血糖界值分别为 5.1、10.0、8.5 mmol/L，任一点达到或超过界值提示妊娠期糖尿病，需产科与营养科进一步评估。"},
    {"id": "g_fetal_move", "topic": "数胎动",
     "source": "ACOG 患者教育材料（草案摘要，待审核）", "version": "draft-0.1",
     "keywords": ["胎动", "数胎动", "28周", "胎动减少"],
     "text": "一般建议孕 28 周起关注胎动规律。若胎动较平时明显减少或消失，不要等待，应立即联系医生或前往产科急诊评估。"},
    {"id": "g_checkup", "topic": "产检时间表",
     "source": "孕前和孕期保健指南（草案摘要，待审核）", "version": "draft-0.1",
     "keywords": ["产检", "NT", "大排畸", "超声", "时间表", "11周", "20周", "24周"],
     "text": "常规产检节点：11 至 13+6 周 NT 超声；20 至 24 周系统超声（大排畸）；24 至 28 周糖耐；28 周后每 2 周一次，36 周后每周一次并评估分娩方式。"},
    {"id": "g_bp", "topic": "孕期血压",
     "source": "妊娠期高血压疾病诊治指南（草案摘要，待审核）", "version": "draft-0.1",
     "keywords": ["血压", "高血压", "子痫前期", "140", "160", "蛋白尿"],
     "text": "孕期血压达到或超过 140/90 mmHg 应尽快门诊评估；达到或超过 160/110 mmHg 属重度升高，需立即就医。伴头痛、视物模糊、上腹痛时警惕子痫前期。"},
    {"id": "g_anemia", "topic": "孕期贫血",
     "source": "妊娠期铁缺乏和缺铁性贫血诊治指南（草案摘要，待审核）", "version": "draft-0.1",
     "keywords": ["贫血", "血红蛋白", "Hb", "补铁", "110"],
     "text": "孕期血红蛋白低于 110 g/L 提示贫血，应门诊评估原因并在医生指导下补铁治疗，同时复查血常规观察趋势。"},
    {"id": "g_tsh", "topic": "孕期甲状腺",
     "source": "妊娠和产后甲状腺疾病诊治指南（草案摘要，待审核）", "version": "draft-0.1",
     "keywords": ["TSH", "甲状腺", "甲减", "甲亢", "孕早期"],
     "text": "孕期 TSH 参考范围与孕周相关，孕早期要求更严格。TSH 超出孕期参考范围应内分泌科与产科联合评估，不要自行调整用药。"},
    {"id": "g_labor", "topic": "分娩征兆",
     "source": "ACOG 患者教育材料（草案摘要，待审核）", "version": "draft-0.1",
     "keywords": ["分娩", "宫缩", "见红", "破水", "临产", "待产"],
     "text": "规律宫缩（约 5 分钟一次并持续增强）、破水或大量出血时应前往医院。破水后无论是否宫缩都应立即就医并尽量平卧转运。"},
    {"id": "g_emotion", "topic": "孕期情绪",
     "source": "孕产妇心理健康专家共识（草案摘要，待审核）", "version": "draft-0.1",
     "keywords": ["焦虑", "情绪", "抑郁", "失眠", "压力", "EPDS"],
     "text": "孕期焦虑常见，规律作息、家人陪伴与适度运动有帮助。若情绪低落持续两周以上、影响进食睡眠或出现伤害自己的念头，请尽快寻求专业心理与产科帮助。"},
]


def search(query: str, k: int = 3) -> list[dict]:
    """Deterministic keyword scoring; every result carries source + version."""
    scored = []
    for chunk in CORPUS:
        score = sum(2 for kw in chunk["keywords"] if kw.lower() in query.lower())
        score += sum(1 for ch in set(query) if ch in chunk["topic"])
        if score > 0:
            scored.append((score, chunk))
    scored.sort(key=lambda x: (-x[0], x[1]["id"]))
    return [{"id": c["id"], "topic": c["topic"], "source": c["source"],
             "version": c["version"], "text": c["text"]} for _, c in scored[:k]]
