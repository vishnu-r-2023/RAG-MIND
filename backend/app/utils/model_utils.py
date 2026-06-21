from __future__ import annotations

def is_cloud_model(model_name: str) -> bool:
    """
    Returns True if the model is an Ollama Cloud model.
    Cloud models are identified by the ':cloud' suffix and are
    routed to a remote endpoint by the Ollama application.
    They are never listed by `ollama list`.
    """
    if not model_name:
        return False
    return model_name.strip().lower().endswith(":cloud")


def model_mode(model_name: str) -> str:
    """Returns 'cloud' or 'local' for logging and routing."""
    return "cloud" if is_cloud_model(model_name) else "local"
