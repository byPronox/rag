import hashlib
import hmac
from unittest.mock import patch

import pytest
import requests

from config.settings import Config
from services.odoo_feedback import is_safe_webhook_url, send_feedback_to_odoo

URL = "https://odoo.test/api/rag/feedback"


@pytest.fixture
def dns():
    with patch("services.odoo_feedback.socket.getaddrinfo") as resolve:
        resolve.return_value = [(None, None, None, None, ("93.184.216.34", 443))]
        yield resolve


@pytest.fixture
def post(dns):
    with patch("services.odoo_feedback.requests.post") as mock_post:
        yield mock_post


@pytest.mark.parametrize("url", [None, "", "file:///etc/passwd", "https://", "http://[bad", "http://a.test:99999"])
def test_invalid_urls_are_rejected(url, dns):
    assert is_safe_webhook_url(url) is False


@pytest.mark.parametrize("ip", ["10.0.0.5", "127.0.0.1", "169.254.169.254", "fe80::1%eth0", "224.0.0.1", "::1"])
def test_internal_addresses_are_rejected(ip, dns):
    dns.return_value.append((None, None, None, None, (ip, 80)))
    assert is_safe_webhook_url("http://internal.test/webhook") is False


def test_unknown_host_is_rejected(dns):
    dns.side_effect = OSError("unknown host")
    assert is_safe_webhook_url(URL) is False


def test_public_address_is_accepted(dns):
    assert is_safe_webhook_url(URL) is True


def test_private_address_is_accepted_only_when_configured():
    with patch.object(Config, "ALLOW_PRIVATE_WEBHOOKS", True):
        assert is_safe_webhook_url("http://odoo:8069/api/rag/feedback") is True


def test_feedback_is_signed_and_does_not_follow_redirects(post):
    send_feedback_to_odoo(URL, 7, "failed", api_key="rag_abc")
    sent = post.call_args.kwargs
    assert sent["headers"]["X-RAG-Signature"] == hmac.new(b"rag_abc", sent["data"], hashlib.sha256).hexdigest()
    assert sent["allow_redirects"] is False


def test_feedback_without_api_key_is_not_signed(post):
    send_feedback_to_odoo(URL, 7, "failed")
    assert "X-RAG-Signature" not in post.call_args.kwargs["headers"]


@pytest.mark.parametrize("url", [None, "http://127.0.0.1/admin"])
def test_feedback_is_not_sent_without_a_safe_url(url, post, dns):
    dns.return_value = [(None, None, None, None, ("127.0.0.1", 80))]
    send_feedback_to_odoo(url, 1, "failed")
    post.assert_not_called()


def test_api_key_error_is_reported_once(post):
    for variant in range(5):
        send_feedback_to_odoo(URL, variant, "Invalid or missing API Key for action sync.")
    assert post.call_count == 1
    send_feedback_to_odoo(URL, 1, "another error")
    assert post.call_count == 2


def test_regression_odoo_down_does_not_slow_the_queue(post):
    post.side_effect = requests.exceptions.ConnectTimeout("down")
    with patch.object(Config, "WEBHOOK_BREAKER_THRESHOLD", 3):
        for variant in range(10):
            send_feedback_to_odoo(URL, variant, "failed")
    assert post.call_count == 3


def test_a_successful_call_resets_the_failures(post):
    with patch.object(Config, "WEBHOOK_BREAKER_THRESHOLD", 2):
        for effect in (requests.exceptions.Timeout("x"), None, requests.exceptions.Timeout("x"), None):
            post.side_effect = effect
            send_feedback_to_odoo(URL, 1, "failed")
    assert post.call_count == 4
