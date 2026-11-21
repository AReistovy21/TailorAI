"""Browse the Hub by model family."""

from app.core.errors import NotFoundError
from app.lab.catalog.domain import (
    CatalogModel,
    CatalogPage,
    ModelRequirements,
    WeightFile,
)
from app.lab.catalog.errors import (
    HubAccessDeniedError,
    HubUnavailableError,
)
from app.lab.catalog.families import FAMILIES
from app.lab.hf_connector.client import HubClient, HubSearchClient, JsonObject
from app.lab.hf_connector.errors import HubAccessError, HubError, ModelNotFoundError
from app.lab.hf_connector.service import (
    WEIGHT_EXTENSIONS,
    InvalidConfigError,
    license_of,
    read_model,
)

LICENSE_PREFIX = "license:"


def _to_model(family_id: str, hit: JsonObject) -> CatalogModel:
    tags = hit.get("tags")
    licenses = [
        t.removeprefix(LICENSE_PREFIX)
        for t in (tags if isinstance(tags, list) else [])
        if isinstance(t, str) and t.startswith(LICENSE_PREFIX)
    ]
    downloads, likes = hit.get("downloads"), hit.get("likes")
    modified = hit.get("lastModified")
    return CatalogModel(
        id=str(hit["id"]),
        family=family_id,
        downloads=downloads if isinstance(downloads, int) else 0,
        likes=likes if isinstance(likes, int) else 0,
        gated=hit.get("gated", False) is not False,
        license=licenses[0] if licenses else None,
        last_modified=modified if isinstance(modified, str) else None,
    )


def search_catalog(
    client: HubSearchClient,
    family_id: str,
    *,
    q: str | None,
    gated: bool | None,
    limit: int,
    offset: int,
) -> CatalogPage:
    family = FAMILIES[family_id]
    try:
        hits = client.search_models(
            pipeline_tag=family.pipeline_tag,
            tags=family.tags,
            search=q or None,
            limit=offset + limit,
        )
    except HubAccessError:
        raise HubAccessDeniedError() from None
    except HubError:
        raise HubUnavailableError() from None
    models = [_to_model(family_id, hit) for hit in hits if "id" in hit]
    if gated is not None:
        models = [m for m in models if m.gated is gated]
    # shortcut: the Hub list API has no total count, so total is a lower bound;
    # upgrade with cursor paging if the UI needs real pages.
    return CatalogPage(items=models[offset : offset + limit], total=len(models))


def read_requirements(client: HubClient, model_id: str) -> ModelRequirements:
    """Raises `InvalidConfigError` when config.json is missing or unusable and the
    repo has no GGUF file: a GGUF carries its own shape, so it stays downloadable
    with the fit marked unknown."""
    try:
        info = client.model_info(model_id)
        config = client.get_json_file(model_id, "config.json")
        model = read_model(client, model_id, info=info, config=config)
    except ModelNotFoundError:
        raise NotFoundError("model_not_found", "Model not found on the Hub") from None
    except HubAccessError:
        raise HubAccessDeniedError() from None
    except HubError:
        raise HubUnavailableError() from None
    except InvalidConfigError:
        files = _weight_files(info)
        if not any(f.format == "gguf" for f in files):
            raise
        return _unknown_fit(model_id, info, files)
    config = config or {}
    total = _positive(_dict(info.get("safetensors")).get("total"))
    experts = (
        _positive(config.get("num_local_experts"))
        or _positive(config.get("num_experts"))
        or _positive(config.get("n_routed_experts"))
    )
    per_token = _positive(config.get("num_experts_per_tok"))
    return ModelRequirements(
        model_id=model_id,
        num_hidden_layers=model.num_hidden_layers,
        num_key_value_heads=model.num_key_value_heads,
        head_dim=model.head_dim,
        max_position_embeddings=model.max_position_embeddings,
        gated=model.gated,
        license=model.license,
        weight_files=_weight_files(info),
        total_parameters=total,
        active_parameters=(
            total if experts is None else _active(config, total, experts, per_token)
        ),
        num_experts=experts,
        experts_per_token=per_token if experts is not None else None,
    )


def _unknown_fit(
    model_id: str, info: JsonObject, files: list[WeightFile]
) -> ModelRequirements:
    total = _positive(_dict(info.get("safetensors")).get("total"))
    return ModelRequirements(
        model_id=model_id,
        num_hidden_layers=None,
        num_key_value_heads=None,
        head_dim=None,
        max_position_embeddings=None,
        gated=info.get("gated") not in (False, None),
        license=license_of(info),
        weight_files=files,
        total_parameters=total,
        active_parameters=None,  # dense or MoE cannot be told without config.json
        num_experts=None,
        experts_per_token=None,
        fit_status="unknown",
    )


def _dict(value: object) -> JsonObject:
    return value if isinstance(value, dict) else {}


def _positive(value: object) -> int | None:
    if isinstance(value, int) and not isinstance(value, bool) and value > 0:
        return value
    return None


def _weight_files(info: JsonObject) -> list[WeightFile]:
    siblings = info.get("siblings")
    files: list[WeightFile] = []
    for sibling in siblings if isinstance(siblings, list) else []:
        name, size = _dict(sibling).get("rfilename"), _dict(sibling).get("size")
        ext = next((e for e in WEIGHT_EXTENSIONS if str(name).endswith(e)), None)
        if ext and isinstance(size, int) and not isinstance(size, bool):
            files.append(WeightFile(str(name), size, ext.removeprefix(".")))
    return files


def _active(
    config: JsonObject, total: int | None, experts: int, per_token: int | None
) -> int | None:
    """Parameters used per token, or None when the layout cannot be trusted."""
    step = config.get("decoder_sparse_step")
    if config.get("mlp_only_layers") or (step is not None and step != 1):
        return None
    hidden = _positive(config.get("hidden_size"))
    inter = _positive(config.get("moe_intermediate_size")) or _positive(
        config.get("intermediate_size")
    )
    layers = _positive(config.get("num_hidden_layers"))
    if total is None or hidden is None or inter is None or per_token is None:
        return None
    if layers is None:
        return None
    # shortcut: shared experts and dense first layers are not subtracted
    # separately; upgrade when a family needs it
    active = total - (experts - per_token) * layers * 3 * hidden * inter
    return active if active > 0 else None  # a config that contradicts the Hub total
