"""Built-in drivers and their fixed base URLs; a new driver is one more entry."""

DRIVER_URLS: dict[str, str | None] = {
    "openrouter": "https://openrouter.ai/api/v1",
    "openai": "https://api.openai.com/v1",
    "anthropic": "https://api.anthropic.com/v1",
    "gemini": "https://generativelanguage.googleapis.com/v1beta/openai",
    "custom": None,  # the user gives the address
}
