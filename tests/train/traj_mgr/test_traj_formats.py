"""Tests for converting swe-agent trajectories to fine-tuning format.

`get_messages` supports both swe-agent output formats: the `messages` field of
trajectories written before swe-agent 1.1.0, and the `query` field written since.
These tests pin that every transform in `MAP_STYLE_TO_FUNC` handles both.
"""

import json

import pytest
from swebench.harness.constants import KEY_INSTANCE_ID

from swesmith.train.traj_mgr.collect_trajs import main as collect_trajs
from swesmith.train.traj_mgr.utils import (
    MAP_STYLE_TO_FUNC,
    transform_traj_backticks,
)

INSTANCE_ID = "some__repo.abcd1234.func_basic__deadbeef"

# SWE-agent records an assistant's decoded action alongside the tool call.
# In a query, prompts and observations can be plain strings.
QUERY_STEP = {
    "response": "Done.",
    "thought": "Done.",
    "action": "submit",
    "query": [
        {"role": "system", "content": "old system prompt"},
        {"role": "user", "content": "<pr_description>fix it</pr_description>"},
        {
            "role": "assistant",
            "content": "Let me look.",
            "thought": "Let me look.",
            "action": "ls",
            "tool_calls": [
                {"function": {"name": "bash", "arguments": '{"command": "ls"}'}}
            ],
        },
        {"role": "tool", "content": "OBSERVATION:\nfiles"},
    ],
}

QUERY_TRAJ = {
    "trajectory": [QUERY_STEP],
    "replay_config": json.dumps({"agent": {"model": {"name": "m"}}}),
}


def test_transform_traj_backticks_query_format():
    messages = transform_traj_backticks(QUERY_TRAJ)["messages"]
    assert messages[1] == QUERY_STEP["query"][1]
    assert messages[2]["content"] == "Let me look.\n\n```\nls\n```"
    assert messages[3] == {"role": "user", "content": "OBSERVATION:\nfiles"}


def test_transform_traj_backticks_legacy_format(logs_trajectories):
    """The < 1.1.0 `messages` format keeps using its own thought / action."""
    inst_id = "getmoto__moto.694ce1f4.pr_7331"
    traj = json.loads((logs_trajectories / inst_id / f"{inst_id}.traj").read_text())
    messages = transform_traj_backticks(traj)["messages"]
    assert messages[0]["role"] == "system"
    assistant = [m for m in messages if m["role"] == "assistant"]
    assert len(assistant) == 44
    # Actions come from the step's decoded `action`, not from the tool calls
    assert assistant[0]["content"].endswith(
        '\n\n```\nfind /testbed -type f -name "*.py" | grep -v "__pycache__" | sort\n```'
    )


@pytest.mark.parametrize("style", sorted(MAP_STYLE_TO_FUNC))
def test_collect_trajs_keeps_query_format_trajectories(tmp_path, style):
    """collect_trajs must not silently drop >= 1.1.0 trajectories."""
    traj_dir = tmp_path / "trajectories"
    eval_dir = tmp_path / "run_evaluation"
    (traj_dir / INSTANCE_ID).mkdir(parents=True)
    (eval_dir / INSTANCE_ID).mkdir(parents=True)
    (traj_dir / INSTANCE_ID / f"{INSTANCE_ID}.traj").write_text(json.dumps(QUERY_TRAJ))
    (traj_dir / INSTANCE_ID / f"{INSTANCE_ID}.patch").write_text("diff --git a/x b/x\n")
    (eval_dir / INSTANCE_ID / "report.json").write_text(json.dumps({"resolved": True}))

    out_dir = tmp_path / "out"
    out_dir.mkdir()
    collect_trajs(out_dir, traj_dir, eval_dir, style=style, workers=1)

    lines = (out_dir / f"{eval_dir.name}.{style}.jsonl").read_text().splitlines()
    assert len(lines) == 1
    record = json.loads(lines[0])
    assert record[KEY_INSTANCE_ID] == INSTANCE_ID
    assert record["resolved"] is True
    assert len(record["messages"]) == 4
