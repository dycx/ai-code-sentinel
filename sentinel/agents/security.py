"""
Security Analysis Agent - Detects vulnerabilities in code changes.
"""

import json
import logging
from dataclasses import dataclass

from sentinel.models import ReviewRequest, AgentResult, Finding
from sentinel.llm_client import LLMClient

logger = logging.getLogger(__name__)

SECURITY_PROMPT = """You are a senior security engineer reviewing code changes.
Analyze the following diff for security vulnerabilities.

Focus on:
1. OWASP Top 10 (injection, broken auth, XSS, etc.)
2. Hardcoded secrets, API keys, tokens
3. SQL injection / NoSQL injection patterns
4. Path traversal vulnerabilities
5. Insecure deserialization
6. Missing input validation
7. Improper error handling that leaks sensitive info
8. Insecure cryptography usage

For each finding, provide:
- severity: critical | high | medium | low
- category: one of the OWASP categories
- file: the affected file
- line: approximate line number
- description: what the vulnerability is
- suggestion: how to fix it
- code_snippet: the problematic code

Respond in JSON format:
{
  "findings": [
    {
      "severity": "...",
      "category": "...",
      "file": "...",
      "line": N,
      "description": "...",
      "suggestion": "...",
      "code_snippet": "..."
    }
  ],
  "summary": "..."
}"""


@dataclass
class SecurityConfig:
    model: str = "mimo-v2.5-pro"
    temperature: float = 0.1
    max_tokens: int = 4096


class SecurityAgent:
    """Specialized agent for security vulnerability detection."""

    def __init__(self, config: SecurityConfig = None):
        self.config = config or SecurityConfig()
        self.llm = LLMClient(model=self.config.model)

    async def analyze(self, request: ReviewRequest) -> AgentResult:
        """Analyze code changes for security issues."""
        diff_text = self._prepare_diff(request.changed_files)

        response = await self.llm.chat(
            system=SECURITY_PROMPT,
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
                agent="security",
                file=f["file"],
                line=f.get("line"),
                description=f["description"],
                suggestion=f["suggestion"],
                code_snippet=f.get("code_snippet"),
            )
            for f in parsed.get("findings", [])
        ]

        return AgentResult(
            agent_name="security",
            findings=findings,
            tokens_used=response.usage.total_tokens,
            summary=parsed.get("summary", ""),
        )

    def _prepare_diff(self, files) -> str:
        """Format changed files into a reviewable diff."""
        parts = []
        for f in files:
            if f.patch:
                parts.append(f"--- {f.filename} ---\n{f.patch}")
        return "\n\n".join(parts)

    def _parse_response(self, content: str) -> dict:
        """Parse LLM response as JSON, with fallback."""
        try:
            return json.loads(content)
        except json.JSONDecodeError:
            # Try to extract JSON from markdown code block
            import re
            match = re.search(r"```(?:json)?\s*(.*?)```", content, re.DOTALL)
            if match:
                try:
                    return json.loads(match.group(1))
                except json.JSONDecodeError:
                    pass
            return {"findings": [], "summary": "Failed to parse response"}
