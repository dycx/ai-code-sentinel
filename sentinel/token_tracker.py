"""
Token usage tracking for cost monitoring.
"""

import time
import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


@dataclass
class UsageRecord:
    agent_name: str
    tokens: int
    timestamp: float
    model: str
    cost_estimate: float


class TokenTracker:
    """Tracks token usage across all agents for cost monitoring."""

    # Pricing per 1M tokens (input/output combined estimate)
    MODEL_PRICING = {
        "mimo-v2.5-pro": 0.50,
        "mimo-v2.5-lite": 0.15,
        "claude-sonnet-4": 3.00,
        "gpt-4o": 5.00,
    }

    def __init__(self, storage_path: str = "~/.sentinel/token_usage.json"):
        self.storage_path = Path(storage_path).expanduser()
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        self._records: list[UsageRecord] = []
        self._load()

    def start_tracking(self, agent_name: str) -> "AgentTracker":
        return AgentTracker(self, agent_name)

    def record(
        self,
        agent_name: str,
        tokens: int,
        model: str = "mimo-v2.5-pro",
    ):
        cost = (tokens / 1_000_000) * self.MODEL_PRICING.get(model, 1.0)
        record = UsageRecord(
            agent_name=agent_name,
            tokens=tokens,
            timestamp=time.time(),
            model=model,
            cost_estimate=cost,
        )
        self._records.append(record)
        self._save()

        logger.info(
            f"[TokenTracker] {agent_name}: {tokens:,} tokens "
            f"(${cost:.4f}) | Model: {model}"
        )

    def get_daily_usage(self) -> dict:
        today_start = time.time() - (time.time() % 86400)
        today_records = [
            r for r in self._records if r.timestamp >= today_start
        ]
        return {
            "total_tokens": sum(r.tokens for r in today_records),
            "total_cost": sum(r.cost_estimate for r in today_records),
            "reviews_count": len(today_records),
            "by_agent": self._group_by_agent(today_records),
        }

    def get_monthly_usage(self) -> dict:
        month_start = time.time() - (30 * 86400)
        month_records = [
            r for r in self._records if r.timestamp >= month_start
        ]
        return {
            "total_tokens": sum(r.tokens for r in month_records),
            "total_cost": sum(r.cost_estimate for r in month_records),
            "reviews_count": len(month_records),
            "by_agent": self._group_by_agent(month_records),
        }

    def _group_by_agent(self, records: list[UsageRecord]) -> dict:
        groups = {}
        for r in records:
            if r.agent_name not in groups:
                groups[r.agent_name] = {"tokens": 0, "cost": 0, "count": 0}
            groups[r.agent_name]["tokens"] += r.tokens
            groups[r.agent_name]["cost"] += r.cost_estimate
            groups[r.agent_name]["count"] += 1
        return groups

    def _load(self):
        if self.storage_path.exists():
            try:
                data = json.loads(self.storage_path.read_text())
                self._records = [UsageRecord(**r) for r in data]
            except (json.JSONDecodeError, TypeError):
                self._records = []

    def _save(self):
        data = [
            {
                "agent_name": r.agent_name,
                "tokens": r.tokens,
                "timestamp": r.timestamp,
                "model": r.model,
                "cost_estimate": r.cost_estimate,
            }
            for r in self._records[-10000:]  # Keep last 10k records
        ]
        self.storage_path.write_text(json.dumps(data, indent=2))


@dataclass
class AgentTracker:
    tracker: TokenTracker
    agent_name: str
    start_time: float = field(default_factory=time.time)

    def record_usage(self, tokens: int, model: str = "mimo-v2.5-pro"):
        self.tracker.record(self.agent_name, tokens, model)
