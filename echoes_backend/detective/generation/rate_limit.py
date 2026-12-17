"""Per-request rate-limit policy. Provider payloads never become diagnostics."""
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import math
import os
import re


def seconds(name, default, maximum):
    try:
        value = int(os.getenv(name, default))
    except ValueError:
        return default
    return value if 0 <= value <= maximum else default


def provider_error(exc):
    # LangChain wraps Google ClientError and keeps the HTTP error as its cause.
    for error in (exc, exc.__cause__):
        if error is None:
            continue
        response = getattr(error, "response", None)
        for status in (getattr(error, "status_code", None),
                       getattr(response, "status_code", None),
                       getattr(error, "code", None)):
            if isinstance(status, int) and 100 <= status <= 599:
                return error, status
    return exc, None


_COUNT = r"(?:[0-9]{1,3}(?:,[0-9]{3}){1,2}|[0-9]{1,9})"


def _token_count(value):
    if type(value) is int and 0 <= value <= 999_999_999:
        return value
    if isinstance(value, str) and re.fullmatch(_COUNT, value):
        return int(value.replace(",", ""))
    return None


def token_limit_details(error):
    """Extract only explicit 413 token metrics. Never return provider prose."""
    body = getattr(error, "body", None)
    body = body if isinstance(body, dict) else {}
    if isinstance(body.get("error"), dict):
        body = body["error"]
    message = body.get("message") or getattr(error, "message", None)
    if not message and error.args:
        message = error.args[0]
    if not isinstance(message, str) or len(message) > 4096:
        message = ""
    categories = {
        "TPM": r"\b(?:TPM|tokens per minute)\b",
        "TPD": r"\b(?:TPD|tokens per day)\b",
        "context_length": r"\b(?:maximum context length|context_length_exceeded)\b",
    }
    matches = [key for key, pattern in categories.items() if re.search(pattern, message, re.I)]
    category = matches[0] if len(matches) == 1 else None

    # Bare Limit/Requested may refer to bytes or request counts outside a token quota.
    token_quota = category in ("TPM", "TPD") and not re.search(
        r"\b(?:bytes|RPM|RPD|requests per)\b", message, re.I)

    def count(field, label, short_label):
        if field in body:
            return _token_count(body[field])
        if token_quota:
            label = rf"(?:{label}|{short_label})"
        pattern = rf"\b{label}\b[:= ]+({_COUNT})(?=$|\s|[,.;](?![0-9]))"
        values = re.findall(pattern, message, re.I)
        if not token_quota and not values:
            values += re.findall(rf"\b{short_label}\b[:= ]+({_COUNT})\s+tokens\b", message, re.I)
        return _token_count(values[0]) if len(values) == 1 else None

    return {
        "limit_category": category,
        "requested_tokens": count("requested_tokens", "requested tokens", "requested"),
        "token_limit": count("token_limit", "token limit", "limit"),
    }


def permanent_limit(error):
    # Inspect only locally. Groq also reports temporary limits with Used + Requested
    # above Limit, so compare the individual request alone.
    message = " ".join(str(part) for part in (
        error, getattr(error, "body", None), getattr(error, "details", None),
        getattr(error, "code", None),
    )).lower()
    if re.search(r"\b(tpd|rpd|daily|insufficient_quota|request_too_large)\b|"
                 r"per[ _-]?day|requests? (?:is )?too large|context_length_exceeded", message):
        return True
    limit = re.search(r"\blimit[: ]+([\d,]+)", message)
    requested = re.search(r"\brequested[: ]+([\d,]+)", message)
    if limit and requested:
        try:
            return int(requested[1].replace(",", "")) > int(limit[1].replace(",", ""))
        except ValueError:
            pass
    return False


def retry_delay(error):
    headers = getattr(getattr(error, "response", None), "headers", None) or {}
    value = next((str(v).strip() for k, v in headers.items()
                  if k.lower() == "retry-after"), "")
    if re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", value):
        return math.ceil(float(value)) if len(value) <= 20 else math.inf
    try:
        when = parsedate_to_datetime(value)
        if when.tzinfo is None:
            when = when.replace(tzinfo=timezone.utc)
        return max(0, math.ceil((when - datetime.now(timezone.utc)).total_seconds()))
    except (ValueError, TypeError, OverflowError):
        return 60
