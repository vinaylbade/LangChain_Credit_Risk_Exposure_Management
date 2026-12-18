"""Optional interactive agent: a tool-calling LangChain agent for ad-hoc questions and task creation.
Requires `pip install langchain-anthropic` and ANTHROPIC_API_KEY. (Not exercised by the offline tests.)"""
from __future__ import annotations

from .data import build_portfolio
from .tasks import TaskStore
from .tools import make_tools

SYSTEM = ("You are a counterparty credit risk assistant for BNY. Use the tools for every number; never invent figures. "
          "When asked, create limits-management tasks via create_limit_task. All data is hypothetical.")


def build_agent(task_path: str = "output/tasks.json", model: str = "claude-sonnet-5-5"):
    from langchain.agents import create_agent
    from langchain_anthropic import ChatAnthropic

    return create_agent(ChatAnthropic(model=model, temperature=0), make_tools(build_portfolio(), TaskStore(task_path)),
                        system_prompt=SYSTEM)


def chat() -> None:
    agent = build_agent()
    history: list = []
    while (q := input("you> ").strip()) not in ("", "quit", "exit"):
        history.append(("user", q))
        out = agent.invoke({"messages": history})
        history = out["messages"]
        print(history[-1].content)
