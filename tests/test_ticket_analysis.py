"""Retry policy tests without contacting Gemini."""
from unittest.mock import Mock
import pytest
from src import ticket_analysis as ta


def test_invalid_source_is_retried_once(monkeypatch):
    monkeypatch.setattr(ta, "sleep", lambda _: None)
    valid = {"category": "C01", "source_ids": ["RESP-001"]}
    backend = Mock(side_effect=[RuntimeError("Sumber jawaban tidak dapat diverifikasi dari retrieval."), valid])
    retry = Mock()
    assert ta.analyze_ticket(backend, "synthetic case", retry) == (valid, 2)
    assert backend.call_count == 2
    retry.assert_called_once()


def test_temporary_failure_is_bounded(monkeypatch):
    monkeypatch.setattr(ta, "sleep", lambda _: None)
    backend = Mock(side_effect=TimeoutError("private text"))
    with pytest.raises(ta.TicketAnalysisError, match="RAG_TEMPORARY"):
        ta.analyze_ticket(backend, "synthetic case")
    assert backend.call_count == 2


@pytest.mark.parametrize("code,expected", [(403, "RAG_CONFIG"), (429, "RAG_LIMIT")])
def test_configuration_and_quota_not_retried(code, expected):
    class ServiceError(Exception):
        pass
    error = ServiceError("private text")
    error.code = code
    backend = Mock(side_effect=error)
    with pytest.raises(ta.TicketAnalysisError, match=expected):
        ta.analyze_ticket(backend, "synthetic case")
    assert backend.call_count == 1
