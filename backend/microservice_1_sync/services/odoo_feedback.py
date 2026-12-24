import hashlib
import hmac
import ipaddress
import json
import logging
import socket
import time
from urllib.parse import urlparse

import requests

from config.settings import Config

log = logging.getLogger("sync.feedback")

_api_key_errors_sent_at = {}
_circuit_breakers = {}


def is_safe_webhook_url(url):
    try:
        parsed = urlparse(url or "")
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            return False
        if Config.ALLOW_PRIVATE_WEBHOOKS:
            return True
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
        addresses = [info[4][0] for info in socket.getaddrinfo(parsed.hostname, port)]
    except (OSError, ValueError):
        return False
    return not any(_is_internal(address) for address in addresses)


def _is_internal(address):
    ip = ipaddress.ip_address(address.split("%")[0])
    return ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast


def _already_reported(webhook_url, error_message):
    if "API Key" not in (error_message or ""):
        return False
    now = time.monotonic()
    last = _api_key_errors_sent_at.get(webhook_url)
    if last is not None and now - last < Config.FEEDBACK_DEDUPE_SECONDS:
        return True
    _api_key_errors_sent_at[webhook_url] = now
    return False


def _circuit_is_open(webhook_url):
    _failures, open_until = _circuit_breakers.get(webhook_url, (0, 0.0))
    return time.monotonic() < open_until


def _record_success(webhook_url):
    _circuit_breakers.pop(webhook_url, None)


def _record_failure(webhook_url):
    failures = _circuit_breakers.get(webhook_url, (0, 0.0))[0] + 1
    open_until = 0.0
    if failures >= Config.WEBHOOK_BREAKER_THRESHOLD:
        open_until = time.monotonic() + Config.WEBHOOK_BREAKER_SECONDS
        log.warning("Odoo webhook failed %d times in a row: pausing feedback for %ss.",
                    failures, Config.WEBHOOK_BREAKER_SECONDS)
    _circuit_breakers[webhook_url] = (failures, open_until)


def _signed_headers(body, api_key):
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["X-RAG-Signature"] = hmac.new(api_key.encode("utf-8"), body, hashlib.sha256).hexdigest()
    return headers


def send_feedback_to_odoo(webhook_url, variant_id, error_message, api_key=None):
    if not webhook_url:
        return
    if _circuit_is_open(webhook_url):
        log.info("Feedback to Odoo skipped: webhook unreachable recently (circuit open).")
        return
    if _already_reported(webhook_url, error_message):
        log.info("Feedback to Odoo skipped (same API Key error already reported recently).")
        return
    if not is_safe_webhook_url(webhook_url):
        log.warning("Webhook URL rejected (unsafe): %s", webhook_url)
        return
    body = json.dumps({"variant_id": variant_id, "error": error_message}).encode("utf-8")
    try:
        response = requests.post(webhook_url, data=body, headers=_signed_headers(body, api_key),
                                 timeout=Config.WEBHOOK_TIMEOUT_SECONDS, allow_redirects=False)
        _record_success(webhook_url)
        log.info("Sent error feedback to Odoo. Status: %s", response.status_code)
    except Exception as error:  # pylint: disable=broad-except
        _record_failure(webhook_url)
        log.warning("Could not reach Odoo webhook: %s", error)
