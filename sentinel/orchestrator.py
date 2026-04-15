"""
Orchestrator Agent - Routes code review tasks to specialized sub-agents.
Manages the multi-agent pipeline and aggregates results.
"""

import asyncio
import logging
from dataclasses import dataclass, field
from typing import Optional

from sentinel.agents.security import SecurityAgent
from sentinel.agents.performance import PerformanceAgent
from sentinel.agents.style import StyleAgent
from sentinel.models import ReviewRequest, ReviewResult, AgentResult
from sentinel.token_tracker import TokenTracker

logger = logging.getLogger(__name__)


@dataclass
class OrchestratorConfig:
    model: str = "mimo-v2.5-pro"
    max_tokens: int = 4096
    temperature: float = 0.2
    max_concurrent_agents: int = 3
    timeout_seconds: int = 120


class OrchestratorAgent:
    """
    Main orchestrator that:
    1. Receives PR webhook payload
    2. Parses changed files
    3. Dispatches to specialized agents in parallel
    4. Aggregates results into a unified report
    """

    def __init__(self, config: OrchestratorConfig, token_tracker: TokenTracker):
        self.config = config
        self.token_tracker = token_tracker
        self.security_agent = SecurityAgent()
        self.performance_agent = PerformanceAgent()
        self.style_agent = StyleAgent()

    async def review(self, request: ReviewRequest) -> ReviewResult:
        """Execute the full multi-agent review pipeline."""
        logger.info(
            f"Starting review for PR #{request.pr_number} "
            f"in {request.repo_full_name}"
        )

        # Phase 1: Triage - determine which agents to activate
        triage_result = await self._triage(request)

        # Phase 2: Parallel agent execution
        tasks = []
        if triage_result["needs_security"]:
            tasks.append(
                self._run_agent(
                    self.security_agent, request, "security"
                )
            )
        if triage_result["needs_performance"]:
            tasks.append(
                self._run_agent(
                    self.performance_agent, request, "performance"
                )
            )
        if triage_result["needs_style"]:
            tasks.append(
                self._run_agent(
                    self.style_agent, request, "style"
                )
            )

        agent_results = await asyncio.gather(*tasks, return_exceptions=True)

        # Phase 3: Aggregate results
        valid_results = [
            r for r in agent_results if isinstance(r, AgentResult)
        ]
        errors = [
            r for r in agent_results if isinstance(r, Exception)
        ]

        if errors:
            logger.warning(f"Agent errors: {errors}")

        return self._aggregate(request, valid_results)

    async def _triage(self, request: ReviewRequest) -> dict:
        """
        Quick triage to determine which review agents are needed.
        Uses a lightweight model call to classify the PR.
        """
        file_extensions = {
            f.filename.split(".")[-1] for f in request.changed_files
        }

        # Language-specific agent routing
        security_langs = {"py", "js", "ts", "java", "go", "rs", "rb", "php"}
        perf_langs = {"py", "js", "ts", "java", "go", "rs", "cpp", "c"}
        style_langs = {"py", "js", "ts", "java", "go", "rs", "rb", "cpp"}

        return {
            "needs_security": bool(file_extensions & security_langs),
            "needs_performance": bool(file_extensions & perf_langs),
            "needs_style": bool(file_extensions & style_langs),
        }

    async def _run_agent(
        self, agent, request: ReviewRequest, agent_name: str
    ) -> AgentResult:
        """Run a single agent with token tracking."""
        tracker = self.token_tracker.start_tracking(agent_name)
        try:
            result = await agent.analyze(request)
            tracker.record_usage(result.tokens_used)
            return result
        except Exception as e:
            logger.error(f"Agent {agent_name} failed: {e}")
            raise

    def _aggregate(
        self, request: ReviewRequest, results: list[AgentResult]
    ) -> ReviewResult:
        """Merge all agent results into a single review report."""
        all_findings = []
        total_tokens = 0
        severity_counts = {"critical": 0, "high": 0, "medium": 0, "low": 0}

        for result in results:
            all_findings.extend(result.findings)
            total_tokens += result.tokens_used
            for finding in result.findings:
                severity_counts[finding.severity] += 1

        # Sort by severity
        severity_order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
        all_findings.sort(
            key=lambda f: severity_order.get(f.severity, 4)
        )

        return ReviewResult(
            pr_number=request.pr_number,
            repo=request.repo_full_name,
            findings=all_findings,
            total_tokens=total_tokens,
            severity_summary=severity_counts,
            recommendation=self._get_recommendation(severity_counts),
        )

    def _get_recommendation(self, counts: dict) -> str:
        if counts["critical"] > 0:
            return "BLOCK"
        if counts["high"] > 2:
            return "REQUEST_CHANGES"
        if counts["high"] > 0 or counts["medium"] > 3:
            return "COMMENT"
        return "APPROVE"
