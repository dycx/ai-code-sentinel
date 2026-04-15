"""
GitHub App webhook handler and API integration.
"""

import hashlib
import hmac
import logging
from dataclasses import dataclass

import httpx

from sentinel.models import ReviewRequest, ChangedFile, ReviewResult

logger = logging.getLogger(__name__)


@dataclass
class GitHubConfig:
    app_id: str
    private_key: str
    webhook_secret: str
    api_base: str = "https://api.github.com"


class GitHubClient:
    """Handles GitHub App authentication and API calls."""

    def __init__(self, config: GitHubConfig):
        self.config = config
        self._installation_tokens: dict[int, tuple[str, float]] = {}

    def verify_webhook(self, payload: bytes, signature: str) -> bool:
        """Verify webhook signature."""
        expected = "sha256=" + hmac.new(
            self.config.webhook_secret.encode(),
            payload,
            hashlib.sha256,
        ).hexdigest()
        return hmac.compare_digest(expected, signature)

    async def get_installation_token(self, installation_id: int) -> str:
        """Get or refresh installation access token."""
        import jwt
        import time

        # Check cache
        if installation_id in self._installation_tokens:
            token, expires = self._installation_tokens[installation_id]
            if time.time() < expires - 60:
                return token

        # Generate JWT
        now = int(time.time())
        jwt_payload = {
            "iat": now - 60,
            "exp": now + 600,
            "iss": self.config.app_id,
        }
        token = jwt.encode(jwt_payload, self.config.private_key, algorithm="RS256")

        # Exchange for installation token
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{self.config.api_base}/app/installations/{installation_id}/access_tokens",
                headers={
                    "Authorization": f"Bearer {token}",
                    "Accept": "application/vnd.github.v3+json",
                },
            )
            data = resp.json()
            self._installation_tokens[installation_id] = (
                data["token"],
                now + 3600,
            )
            return data["token"]

    async def get_pr_files(
        self, token: str, repo: str, pr_number: int
    ) -> list[ChangedFile]:
        """Fetch changed files for a PR."""
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{self.config.api_base}/repos/{repo}/pulls/{pr_number}/files",
                headers={
                    "Authorization": f"Bearer {token}",
                    "Accept": "application/vnd.github.v3+json",
                },
            )
            return [
                ChangedFile(
                    filename=f["filename"],
                    status=f["status"],
                    patch=f.get("patch"),
                    additions=f.get("additions", 0),
                    deletions=f.get("deletions", 0),
                )
                for f in resp.json()
            ]

    async def post_review(
        self,
        token: str,
        repo: str,
        pr_number: int,
        result: ReviewResult,
    ):
        """Post review comment on a PR."""
        comment_body = result.to_github_comment()

        async with httpx.AsyncClient() as client:
            await client.post(
                f"{self.config.api_base}/repos/{repo}/issues/{pr_number}/comments",
                headers={
                    "Authorization": f"Bearer {token}",
                    "Accept": "application/vnd.github.v3+json",
                },
                json={"body": comment_body},
            )

            # Set review status based on recommendation
            event_map = {
                "APPROVE": "APPROVE",
                "COMMENT": "COMMENT",
                "REQUEST_CHANGES": "REQUEST_CHANGES",
            }
            if result.recommendation in event_map:
                await client.post(
                    f"{self.config.api_base}/repos/{repo}/pulls/{pr_number}/reviews",
                    headers={
                        "Authorization": f"Bearer {token}",
                        "Accept": "application/vnd.github.v3+json",
                    },
                    json={
                        "event": event_map[result.recommendation],
                        "body": comment_body,
                    },
                )
