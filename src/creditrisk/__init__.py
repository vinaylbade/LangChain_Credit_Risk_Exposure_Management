"""Prototype agentic counterparty credit-risk exposure & limits management."""


def __getattr__(name):  # lazy: keep the deterministic core importable without LangChain
    if name in ("build_graph", "run_workflow"):
        from . import workflow
        return getattr(workflow, name)
    raise AttributeError(name)
