"""
FastAPI server for the webhook handler.
"""

import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse

from sentinel.orchestrator import OrchestratorAgent, OrchestratorConfig
from sentinel.github import GitHubClient, GitHubConfig
from sentinel.token_tracker import TokenTracker
from sentinel.models import ReviewRequest

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Global instances
token_tracker = TokenTracker()
github_config = GitHubConfig(
    app_id=os.environ.get("GITHUB_APP_ID", ""),
    private_key=os.environ.get("GITHUB_PRIVATE_KEY", ""),
    webhook_secret=os.environ.get("GITHUB_WEBHOOK_SECRET", ""),
)
github_client = GitHubClient(github_config)
orchestrator = OrchestratorAgent(OrchestratorConfig(), token_tracker)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("AI Code Sentinel starting up...")
    yield
    logger.info("AI Code Sentinel shutting down...")


app = FastAPI(
    title="AI Code Sentinel",
    description="Multi-agent code review system",
    version="0.3.2",
    lifespan=lifespan,
)


@app.post("/webhook")
async def handle_webhook(request: Request):
    """Handle GitHub webhook events."""
    # Verify signature
    signature = request.headers.get("X-Hub-Signature-256", "")
    body = await request.body()

    if not github_client.verify_webhook(body, signature):
        raise HTTPException(status_code=401, detail="Invalid signature")

    payload = await request.json()
    event = request.headers.get("X-GitHub-Event", "")

    if event == "pull_request":
        action = payload.get("action")
        if action in ("opened", "synchronize"):
            await _handle_pr_event(payload)
            return {"status": "review_queued"}

    return {"status": "ignored"}


async def _handle_pr_event(payload: dict):
    """Process a pull request event."""
    pr = payload["pull_request"]
    repo = payload["repository"]["full_name"]
    installation_id = payload["installation"]["id"]

    # Get installation token
    token = await github_client.get_installation_token(installation_id)

    # Fetch changed files
    changed_files = await github_client.get_pr_files(
        token, repo, pr["number"]
    )

    # Build review request
    request = ReviewRequest(
        pr_number=pr["number"],
        pr_title=pr["title"],
        pr_body=pr.get("body", ""),
        repo_full_name=repo,
        head_sha=pr["head"]["sha"],
        base_sha=pr["base"]["sha"],
        changed_files=changed_files,
        author=pr["user"]["login"],
        installation_id=installation_id,
    )

    # Run multi-agent review
    result = await orchestrator.review(request)

    # Post results back to GitHub
    await github_client.post_review(token, repo, pr["number"], result)

    logger.info(
        f"Review complete for {repo}#{pr['number']}: "
        f"{result.recommendation} ({result.total_tokens:,} tokens)"
    )


@app.get("/health")
async def health():
    return {"status": "ok", "version": "0.3.2"}


@app.get("/usage")
async def get_usage():
    """Get token usage statistics."""
    return {
        "daily": token_tracker.get_daily_usage(),
        "monthly": token_tracker.get_monthly_usage(),
    }
