"""
Tests for the GitHub client.
"""

import pytest
from unittest.mock import AsyncMock, patch

from sentinel.github import GitHubClient, GitHubConfig


@pytest.fixture
def client():
    config = GitHubConfig(
        app_id="test_app_id",
        private_key="test_key",
        webhook_secret="test_secret",
    )
    return GitHubClient(config)


def test_verify_webhook_valid(client):
    """Test webhook signature verification with valid signature."""
    import hmac
    import hashlib

    payload = b'{"action": "opened"}'
    signature = "sha256=" + hmac.new(
        b"test_secret",
        payload,
        hashlib.sha256,
    ).hexdigest()

    assert client.verify_webhook(payload, signature) is True


def test_verify_webhook_invalid(client):
    """Test webhook signature verification with invalid signature."""
    payload = b'{"action": "opened"}'
    assert client.verify_webhook(payload, "sha256=invalid") is False
