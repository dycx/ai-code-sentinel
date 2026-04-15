"""
Style & Convention Agent - Enforces coding standards beyond linters.
"""

import json
from dataclasses import dataclass

from sentinel.models import ReviewRequest, AgentResult, Finding
from sentinel.llm_client import LLMClient


STYLE_PROMPT = """You are a senior developer reviewing code style and conventions.
Analyze the diff for:

1. Naming inconsistencies (variables, functions, classes)
2. Missing or incorrect type hints / annotations
3. Docstring quality and completeness
4. Error handling patterns
5. Code duplication that should be extracted
6. Dead code or unused imports
7. Magic numbers that should be constants
8. Inconsistent return types
9. Missing edge case handling
10. API design issues (REST conventions, etc.)

Respond in JSON format with "findings" array and "summary" string."""


@dataclass
class StyleConfig:
    model: str = "mimo-v2.5-lite"
    temperature: float = 0.3
    max_tokens: int = 4096


class StyleAgent:
    def __init__(self, config: StyleConfig = None):
        self.config = config or StyleConfig()
        self.llm = LLMClient(model=self.config.model)

    async def analyze(self, request: ReviewRequest) -> AgentResult:
        diff_text = self._prepare_diff(request.changed_files)

        response = await self.llm.chat(
            system=STYLE_PROMPT,
            user=f"Repository: {request.repo_full_name}\n"
                 f"PR #{request.pr_number}: {request.pr_title}\n\n"
                 f"Changed files:\n{diff_text}",
            temperature=self.config.temperature,
            max_tokens=self.config.max_tokens,
        )

        parsed = self._parse_response(response.content)
        findings = [
            Finding(
                severity=f.get("severity", "low"),
                category=f.get("category", "style"),
                agent="style",
                file=f["file"],
                line=f.get("line"),
                description=f["description"],
                suggestion=f["suggestion"],
                code_snippet=f.get("code_snippet"),
            )
            for f in parsed.get("findings", [])
        ]

        return AgentResult(
            agent_name="style",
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
