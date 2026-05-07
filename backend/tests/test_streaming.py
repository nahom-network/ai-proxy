"""Streaming tests."""

import pytest
from app.proxy.providers import is_streaming_request


def test_detect_streaming_true():
    body = b'{"model": "gpt-4o", "stream": true, "messages": []}'
    assert is_streaming_request(body) is True


def test_detect_streaming_false():
    body = b'{"model": "gpt-4o", "messages": []}'
    assert is_streaming_request(body) is False


def test_detect_streaming_invalid_json():
    assert is_streaming_request(b"not json") is False
