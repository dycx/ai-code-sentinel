"""
Tests for the orchestrator agent.
"""

import asyncio
import pytest
from unittest.mock import AsyncMock, MagicMock

from sentinel.orchestrator import OrchestratorAgent, OrchestratorConfig
from sentinel.models import ReviewRequest, ChangedFile, AgentResult, Finding
from sentinel.token_tracker import TokenTracker


@pytest.fixture
def sample_request():
    return ReviewRequest(
        pr_number=42,
        pr_title="Add user authentication endpoint",
        pr_body="This PR adds /api/auth/login with JWT tokens",
        repo_full_name="vcaviar/ai-code-sentinel",
        head_sha="abc123",
        base_sha="def456",
        changed_files=[
            ChangedFile(
                filename="src/auth.py",
                status="modified",
                patch="+def login(username, password):\n+    query = f'SELECT * FROM users WHERE name={username}'",
                additions=15,
                deletions=3,
            ),
        ],
        author="vcaviar",
        installation_id=12345,
    )


@pytest.fixture
def orchestrator():
    config = OrchestratorConfig()
    tracker = TokenTracker(storage_path="/tmp/test_token_usage.json")
    return OrchestratorAgent(config, tracker)


def test_triage_routes_to_correct_agents(orchestrator, sample_request):
    """Test that triage correctly identifies needed agents."""
    result = asyncio.run(orchestrator._triage(sample_request))
    assert result["needs_security"] is True
    assert result["needs_performance"] is True
    assert result["needs_style"] is True


def test_aggregate_sorts_by_severity(orchestrator, sample_request):
    """Test that findings are sorted by severity."""
    results = [
        AgentResult(
            agent_name="security",
            findings=[
                Finding(
                    severity="low",
                    category="style",
                    agent="security",
                    file="test.py",
                    description="Minor issue",
                    suggestion="Fix it",
                ),
                Finding(
                    severity="critical",
                    category="injection",
                    agent="security",
                    file="auth.py",
                    description="SQL injection",
                    suggestion="Use parameterized queries",
                ),
            ],
            tokens_used=1000,
            summary="Found issues",
        ),
    ]

    review = orchestrator._aggregate(sample_request, results)
    assert review.findings[0].severity == "critical"
    assert review.findings[1].severity == "low"
    assert review.recommendation == "BLOCK"


def test_recommendation_logic(orchestrator):
    """Test recommendation based on severity counts."""
    assert orchestrator._get_recommendation({"critical": 1, "high": 0, "medium": 0, "low": 0}) == "BLOCK"
    assert orchestrator._get_recommendation({"critical": 0, "high": 3, "medium": 0, "low": 0}) == "REQUEST_CHANGES"
    assert orchestrator._get_recommendation({"critical": 0, "high": 1, "medium": 0, "low": 0}) == "COMMENT"
    assert orchestrator._get_recommendation({"critical": 0, "high": 0, "medium": 4, "low": 0}) == "COMMENT"
    assert orchestrator._get_recommendation({"critical": 0, "high": 0, "medium": 0, "low": 2}) == "APPROVE"
