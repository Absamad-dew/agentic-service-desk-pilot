from __future__ import annotations

import asyncio
from pathlib import Path

import pytest
from ruagent_compat import ToolCall, ToolExecutor
from ruagent_compat.errors import ToolExecutionError

from service_desk.knowledge import KnowledgeBase
from service_desk.storage import SQLiteStore
from service_desk.workflow import ServiceDeskWorkflow


def test_action_proposal_requires_retrieved_source(tmp_path: Path) -> None:
    project_root = Path(__file__).resolve().parents[1]
    workflow = ServiceDeskWorkflow(
        store=SQLiteStore(tmp_path / "boundary.sqlite3"),
        knowledge=KnowledgeBase(project_root / "data" / "knowledge-base.md"),
    )
    executor = ToolExecutor(workflow._planning_registry(), state={})
    call = ToolCall(
        call_id="proposal-without-search",
        name="propose_action",
        arguments={
            "type": "create_ticket",
            "category": "delivery_clarification",
            "summary": "Synthetic request",
            "reason": "No retrieval was performed",
            "source_ids": ["KB-DELIVERY"],
        },
    )

    with pytest.raises(ToolExecutionError, match="requires source IDs"):
        asyncio.run(executor.execute(call))

    assert executor.state == {}

