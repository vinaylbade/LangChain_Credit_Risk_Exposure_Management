# Agentic Counterparty Exposure & Limits Management (prototype)

Hypothetical prototype: BNY monitors its exposure to counterparties (Citigroup, JPMorgan, Goldman Sachs, Deutsche Bank, ...)
across **deposits, loans, repo and trading**, today and projected 1/3/6/12 months out. When a limit is breached (or is
forecast to be), a LangGraph/LangChain workflow recommends an action and assigns a limits-management task to a user.

**All data is invented. Bank names are labels only; this is not real exposure, limit or rating data.**

## Workflow (src/creditrisk/workflow.py)
```
load_exposures -> detect_breaches -> any? --yes--> analyse_breaches -> assign_tasks -> report
                                         \--no----------------------------------------^
```
| Module | Role |
|---|---|
| `data.py` | synthetic portfolio, limits, projections (repo/trading net of collateral) |
| `limits.py` | deterministic aggregation + breach detection (CURRENT / PROJECTED / WARNING, severity) |
| `analyst.py` | LangChain Runnable: rules playbook (default) or LLM structured output, with rules fallback |
| `tasks.py` | task store (JSON), de-duplication, assignee + SLA routing by severity/product |
| `tools.py` | LangChain `@tool`s (exposure profile, utilisation, breaches, create task) |
| `agent_chat.py` | optional tool-calling agent (`create_agent`) for ad-hoc Q&A and task creation |

Design choice: breach detection and routing are deterministic and auditable; the LLM only drafts the recommendation.

## Run
```
pip install -e .            # add .[llm] for Anthropic, .[dev] for pytest
creditrisk run --reset      # or: python -m creditrisk run --reset
creditrisk tasks
set CREDIT_RISK_LLM=anthropic & set ANTHROPIC_API_KEY=... & creditrisk run --llm
creditrisk chat             # needs the LLM extras
pytest
```
Tasks are written to `output/tasks.json`; re-running does not duplicate open tasks.

## Next steps toward production
Real exposure feeds (PFE/EAD engine, collateral system), limit approvals/hierarchies, Jira/ServiceNow task integration,
checkpointing + human-in-the-loop approval via LangGraph interrupts, audit log, scheduled runs.
