class IntegrationError(Exception):
    """Base class. Carries a status and a list of human-readable reasons."""

    status = "failed"

    def __init__(self, message, details=None):
        super().__init__(message)
        self.message = message
        self.details = details or []


class InputValidationError(IntegrationError):
    status = "rejected_input"


class SourceError(IntegrationError):
    status = "source_failed"


class DestinationError(IntegrationError):
    status = "failed_retry_safe"


class RegistryError(IntegrationError):
    status = "registry_failed"


class ConfigError(IntegrationError):
    status = "config_error"


class LLMCallError(IntegrationError):
    status = "failed_retry_safe"


class LLMOutputError(IntegrationError):
    status = "rejected_llm"


class OutputValidationError(IntegrationError):
    status = "rejected_output"
