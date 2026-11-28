"""P2.10b: engine-only check of runtime options (no GPU, a profile has no machine)."""

from app.lab.engines.capabilities import EngineCapabilities
from app.lab.recipes.runtime import RuntimeOptions, check_engine_options
from app.lab.recipes.validity import RecipeValidity

CAPS = EngineCapabilities(
    weight_formats=frozenset({"Q4_K_M"}),
    kv_cache_types=frozenset({"f16", "q8_0"}),
    min_gpu_arch={},
    max_token_probabilities=0,
    supports_tool_calls=False,
    cuda_graphs=True,
)
BARE = EngineCapabilities(
    weight_formats=frozenset({"Q4_K_M"}),
    kv_cache_types=frozenset(),
    min_gpu_arch={},
    max_token_probabilities=0,
    supports_tool_calls=False,
)


def test_check_engine_options_given_declared_options_is_valid() -> None:
    options = RuntimeOptions(kv_cache_type="q8_0", cuda_graphs=True)

    assert check_engine_options(options, CAPS) == RecipeValidity(True, ())


def test_check_engine_options_given_kv_type_the_engine_lacks_gives_a_reason() -> None:
    result = check_engine_options(RuntimeOptions(kv_cache_type="q4_0"), CAPS)

    assert not result.valid
    assert result.reasons == ("The engine does not support the q4_0 KV cache type.",)


def test_check_engine_options_given_undeclared_cuda_graphs_gives_a_reason() -> None:
    result = check_engine_options(RuntimeOptions(cuda_graphs=True), BARE)

    assert result.reasons == ("The engine does not support CUDA graphs.",)


def test_check_engine_options_given_two_problems_gives_two_reasons() -> None:
    options = RuntimeOptions(kv_cache_type="q4_0", cuda_graphs=True)

    assert len(check_engine_options(options, BARE).reasons) == 2
