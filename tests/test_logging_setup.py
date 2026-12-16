import logging

from src.logging_setup import setup_logging


def test_secrets_are_masked_in_the_log_file(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-secret")
    logger = logging.getLogger("intake")
    logger.handlers.clear()
    log_file = tmp_path / "run.txt"
    setup_logging(log_file)
    logger.info("the key is sk-test-secret")
    for handler in logger.handlers:
        handler.flush()
    text = log_file.read_text(encoding="utf-8")
    assert "sk-test-secret" not in text
    assert "[redacted]" in text
    for handler in list(logger.handlers):
        handler.close()
    logger.handlers.clear()
