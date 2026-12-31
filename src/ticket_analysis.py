"""Bounded retry for chatbot and admin ticket analysis, without bypassing RAG validation."""
import logging
from time import sleep

import httpx

logger = logging.getLogger(__name__)

# Exact messages emitted by the existing LLM / RAG validation.
_VALIDATION_ERRORS = frozenset({
    "Gemini tidak mengembalikan teks.",
    "Format jawaban Gemini tidak valid.",
    "Format jawaban Gemini harus berupa objek.",
    "Kategori dari Gemini tidak valid.",
    "Intent dari Gemini tidak valid.",
    "Sumber jawaban tidak dapat diverifikasi dari retrieval.",
    "Penjelasan kosong atau tidak valid.",
    "Informasi awal tidak valid.",
    "Format first response tidak valid.",
    "Format rekomendasi status tidak valid.",
    "Draf first response tidak memiliki rujukan template yang valid.",
    "Jawaban menyebut referensi resmi. Buat ulang tanpa klaim tersebut.",
})


def failure_code(exc):
    """Return a safe diagnostic code and whether one retry is appropriate."""
    code = getattr(exc, "code", None)
    if isinstance(exc, httpx.HTTPStatusError):
        code = exc.response.status_code
    if code in (401, 403, 404):
        return "RAG_CONFIG", False
    if code == 429:
        return "RAG_LIMIT", False
    if code in (408, 500, 502, 503, 504) or isinstance(
        exc, (TimeoutError, ConnectionError, httpx.TransportError)
    ):
        return "RAG_TEMPORARY", True
    if isinstance(exc, RuntimeError) and str(exc) in _VALIDATION_ERRORS:
        return "RAG_VALIDATION", True
    return "RAG_UNKNOWN", False


class TicketAnalysisError(RuntimeError):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def analyze_ticket(call_backend, context, on_retry=None):
    """At most two attempts total. Never retry authentication or quota failures."""
    for attempt in (1, 2):
        try:
            return call_backend(context), attempt
        except Exception as exc:
            code, retryable = failure_code(exc)
            # Never log ticket contents, credentials, or raw exception messages.
            logger.warning("RAG failed: code=%s attempt=%d", code, attempt)
            if not retryable or attempt == 2:
                raise TicketAnalysisError(code) from None
            if on_retry:
                on_retry()
            sleep(0.8)
