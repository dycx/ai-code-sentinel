"""
Data models for the review system.
"""

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class ChangedFile:
    filename: str
    status: str  # added, modified, removed
    patch: Optional[str] = None
    additions: int = 0
    deletions: int = 0


@dataclass
class ReviewRequest:
    pr_number: int
    pr_title: str
    pr_body: str
    repo_full_name: str
    head_sha: str
    base_sha: str
    changed_files: list[ChangedFile]
    author: str
    installation_id: int


@dataclass
class Finding:
    severity: str  # critical, high, medium, low
    category: str
    agent: str
    file: str
    description: str
    suggestion: str
    line: Optional[int] = None
    code_snippet: Optional[str] = None


@dataclass
class AgentResult:
    agent_name: str
    findings: list[Finding]
    tokens_used: int
    summary: str


@dataclass
class ReviewResult:
    pr_number: int
    repo: str
    findings: list[Finding]
    total_tokens: int
    severity_summary: dict
    recommendation: str  # APPROVE, COMMENT, REQUEST_CHANGES, BLOCK

    def to_github_comment(self) -> str:
        """Format results as a GitHub PR comment."""
        lines = [
            "## 🤖 AI Code Sentinel Review",
            "",
            f"**Recommendation:** `{self.recommendation}`",
            "",
            "### Summary",
            f"- 🔴 Critical: {self.severity_summary['critical']}",
            f"- 🟠 High: {self.severity_summary['high']}",
            f"- 🟡 Medium: {self.severity_summary['medium']}",
            f"- 🟢 Low: {self.severity_summary['low']}",
            "",
            f"*Tokens used: {self.total_tokens:,}*",
            "",
        ]

        if self.findings:
            lines.append("### Findings")
            lines.append("")
            for i, f in enumerate(self.findings, 1):
                icon = {"critical": "🔴", "high": "🟠", "medium": "🟡", "low": "🟢"}
                lines.append(
                    f"**{i}. {icon.get(f.severity, '⚪')} [{f.severity.upper()}]** "
                    f"`{f.category}` in `{f.file}`"
                )
                if f.line:
                    lines[-1] += f" (line {f.line})"
                lines.append("")
                lines.append(f"> {f.description}")
                lines.append("")
                if f.suggestion:
                    lines.append(f"**Suggestion:** {f.suggestion}")
                    lines.append("")
                if f.code_snippet:
                    lines.append(f"```")
                    lines.append(f.code_snippet)
                    lines.append(f"```")
                    lines.append("")
                lines.append("---")
                lines.append("")

        return "\n".join(lines)
