"""Config-selected adapters; adding an adapter does not change task execution."""
from importlib import import_module
from .config import ProviderConfig
from .types import ProviderError


def create_adapter(config: ProviderConfig, provider: str, transport):
    spec = config.providers[provider]
    if not spec.enabled:
        raise ProviderError("provider_disabled")
    module, name = spec.adapter.rsplit(".", 1)
    # YAML is trusted local executable configuration; never accept paths from source data.
    try:
        adapter = getattr(import_module(module), name)(transport, spec.options)
    except Exception:
        raise ProviderError("adapter_configuration_error") from None
    if not callable(getattr(adapter, "search", None)):
        raise ProviderError("adapter_interface_error")
    return adapter
