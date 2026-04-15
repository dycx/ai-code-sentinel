"""
Performance Analysis Agent - Identifies performance bottlenecks.
"""

import json
import logging
from dataclasses import dataclass

from sentinel.models import ReviewRequest, AgentResult, Finding
from sentinel.llm_client import LLMClient

logger = logging.getLogger(__name__)

PERFORMANCE_PROMPT = """You are a performance engineering specialist reviewing code changes.
Analyze the following diff for performance issues.

Focus on:
1. N+1 query patterns (database ORM misuse)
2. Unbounded memory allocations
3. Missing pagination / streaming for large datasets
4. Inefficient algorithms (O(n²) when O(n) is possible)
5. Missing caching opportunities
6. Blocking I/O in async contexts
7. Excessive logging in hot paths
8. Large payload serialization without streaming
9. Missing database indexes for new queries
10. Connection pool exhaustion risks

For each finding, provide:
- severity: critical | high | medium | low
- category: one of the performance categories above
- file, line, description, suggestion, code_snippet

Respond in JSON format with a "findings" array and "summary" string."""


@dataclass
class PerformanceConfig:
    model: str = "mimo-v2.5-pro"
    temperature: float = 0.2
    max_tokens: int = 4096


class PerformanceAgent:
    """Specialized agent for performance analysis."""

    def __init__(self, config: PerformanceConfig = None):
        self.config = config or PerformanceConfig()
        self.llm = LLMClient(model=self.config.model)

    async def analyze(self, request: ReviewRequest) -> AgentResult:
        diff_text = self._prepare_diff(request.changed_files)

        response = await self.llm.chat(
            system=PERFORMANCE_PROMPT,
            user=f"Repository: {request.repo_full_name}\n"
                 f"PR #{request.pr_number}: {request.pr_title}\n\n"
                 f"Changed files:\n{diff_text}",
            temperature=self.config.temperature,
            max_tokens=self.config.max_tokens,
        )

        parsed = self._parse_response(response.content)
        findings = [
            Finding(
                severity=f["severity"],
                category=f["category"],
                agent="performance",
                file=f["file"],
                line=f.get("line"),
                description=f["description"],
                suggestion=f["suggestion"],
                code_snippet=f.get("code_snippet"),
            )
            for f in parsed.get("findings", [])
        ]

        return AgentResult(
            agent_name="performance",
            findings=findings,
            tokens_used=response.usage.total_tokens,
            summary=parsed.get("summary", ""),
        )

    def _prepare_diff(self, files) -> str:
        parts = []
        for f in files:
            if f.patch:
                parts.append(f"--- {f.filename} ---\n{f.patch}")
        return "\n\n".join(parts)

    def _parse_response(self, content: str) -> dict:
        try:
            return json.loads(content)
        except json.JSONDecodeError:
            import re
            match = re.search(r"```(?:json)?\s*(.*?)```", content, re.DOTALL)
            if match:
                try:
                    return json.loads(match.group(1))
                except json.JSONDecodeError:
                    pass
            return {"findings": [], "summary": "Failed to parse response"}
