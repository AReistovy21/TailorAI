"""Registry of quantizer plugins, keyed by method."""

from app.core.errors import NotFoundError
from app.lab.quantization.contract import PluginMetadata, QuantizerPlugin
from app.lab.recipes.schema import Recipe

_REQUIRED = ("metadata", "can_handle", "estimate", "execute", "verify")


class PluginRegistry:
    def __init__(self) -> None:
        self._plugins: dict[str, QuantizerPlugin] = {}

    def register(self, plugin: QuantizerPlugin) -> None:
        missing = [name for name in _REQUIRED if not hasattr(plugin, name)]
        if missing:
            raise TypeError(f"plugin is missing: {', '.join(missing)}")
        method = plugin.metadata.method
        if method in self._plugins:
            raise ValueError(f"plugin for {method} already registered")
        self._plugins[method] = plugin

    def for_recipe(self, recipe: Recipe) -> QuantizerPlugin:
        plugin = self._plugins.get(recipe.method)
        if plugin is None or not plugin.can_handle(recipe):
            raise NotFoundError(
                "quantizer_not_found",
                f"No plugin can run {recipe.method} {recipe.format}.",
            )
        return plugin

    def metadata(self) -> list[PluginMetadata]:
        return [self._plugins[m].metadata for m in sorted(self._plugins)]
