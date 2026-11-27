# pregnancy-butler：孕期健康管家 Agent（MVP 骨架）


> **生态**：底座 [agent-base](https://github.com/tianqishi1/agent-base) · 评测 [eval-pipeline](https://github.com/tianqishi1/eval-pipeline) · 技能 [marketing-skills-cn](https://github.com/tianqishi1/marketing-skills-cn)

基于自研 [agent-base](https://github.com/tianqishi1/agent-base) 底座的孕期健康管家，按《孕期健康管家 Agent 产品方案与技术实现方案 V1.1》落地。
**内核零改动**：一个 YAML + 一个工具文件 + 业务层外围服务。

> ⚠️ 草案状态：红旗清单、参考范围、指南语料均为 MVP 占位内容（代码中标注 DRAFT），
> 上线前必须经产科顾问审核签署，并完成算法备案与鉴权。本骨架不做诊断，只做科普、提醒与就医引导。

## 结构

```
agents/pregnancy.yaml        # agent 定义：人设 + 安全边界 + 工具白名单（qwen-plus）
tools/pregnancy_tools.py     # @tool 业务工具：档案/指标/趋势/指南检索/提醒/分诊
src/pbutler/
  db.py                      # SQLite 七表（按 PG 方言设计，迁移只换连接层）
  reference.py               # 孕周推算 + 孕期特异参考范围 + 危急值（确定性代码）
  safety.py                  # 前置红旗规则（绕过模型）+ 后置过滤器（诊断/剂量/保证性措辞）
  guidelines.py              # 指南 RAG 种子语料 + 确定性检索（V1 换 sqlite-vec/pgvector）
  summary.py                 # 档案摘要渲染（<=800 token 注入 system_prompt）
  chat_service.py            # 前置检查 -> dataclasses.replace 注入档案 -> AgentLoop -> 后置过滤
  report_pipeline.py         # 报告流水线 worker：MockExtractor / VLExtractor(qwen-vl-max)
  scheduler.py               # 孕周计划模板 + 时间/状态触发 + 每周 3 次频控（加急不限）
  api.py                     # 业务 FastAPI：/api/profile /api/chat /api/report /api/tasks /api/scheduler/tick
tests/                       # 26 个离线回归（MockProvider + MockExtractor，无需 API key）
scripts/demo_offline.py      # 端到端离线演示
```

## 快速开始（复用 agent-base 的 venv）

```powershell
agent-base\.venv\Scripts\python.exe -m pip install -e pregnancy-butler --no-deps
agent-base\.venv\Scripts\python.exe -m pip install httpx   # TestClient 需要

# 离线回归（26 个用例）
agent-base\.venv\Scripts\python.exe -m pytest pregnancy-butler\tests -v

# 端到端演示（无需 key）
agent-base\.venv\Scripts\python.exe pregnancy-butler\scripts\demo_offline.py
```

接真实模型：复制 `.env.example` 为 `.env` 填入 `DASHSCOPE_API_KEY`，
报告抽取走 `VLExtractor`（qwen-vl-max），对话走 YAML 中的 qwen-plus。

## 关键设计（与方案文档对应）

- **红旗路径零模型依赖**：`safety.precheck` 在进 AgentLoop 之前拦截，固定话术 + triage_log 落盘。
- **档案注入不改内核**：每次请求 `dataclasses.replace(spec, system_prompt=渲染后模板)`。
- **数值判断全在代码**：参考范围比对、危急值、趋势方向、分诊分级由 `reference.py` / `safety.py` 完成，模型只转述。
- **报告流水线不走对话循环**：一次性结构化任务直调 VL；异常自动建复查任务（状态触发），危急值建加急任务。
- **审计**：复用底座 traces JSONL + triage_log 表。
- **会话即用户**：session_id = `u-<user_id>`，SessionStore 自动续聊。

## 上生产前必做（对应方案 4.9 扩展清单）

1. 底座加 API key 中间件；业务层做微信登录态 -> user_id 映射（当前 API 直接收 user_id，不可公网暴露）。
2. 产科顾问签署：红旗清单、参考范围（含 OGTT 界值）、指南语料替换为审核版。
3. 算法备案与生成式 AI 合规评估；敏感个人信息单独同意流程。
4. 微信订阅消息触达替换 scheduler 的通知列表 stub；V1 加 /chat/stream。
5. SQLite -> PostgreSQL，trace 迁库并加访问审批。

## License

MIT，与 [agent-base](https://github.com/tianqishi1/agent-base) 一致。医学相关内容（红旗清单、参考范围、指南语料）为草案，仅供工程演示，不构成医疗建议。
