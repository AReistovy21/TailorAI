"""Keeps the catalog models this machine can run."""

from collections.abc import Mapping
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from typing import Protocol
from uuid import UUID

from app.core.errors import DomainError
from app.lab.catalog.domain import CatalogModel, ModelRequirements
from app.lab.catalog.service import read_requirements, search_catalog
from app.lab.first_start.weights import choose_weights
from app.lab.fit.estimate import FitEstimate, FitOptions, Verdict
from app.lab.fit.service import estimate_requirements, machine_shape
from app.lab.hardware.probe import HardwareProbe
from app.lab.hardware.service import get_hardware
from app.lab.hardware.store import ProfileStore
from app.lab.hf_connector.client import HubClient, HubSearchClient
from app.lab.hf_connector.service import InvalidConfigError
from app.lab.machines.target import resolve_machine_target


class HubSearchAndInfo(HubClient, HubSearchClient, Protocol):
    """The search and the per-model reads this service needs."""


MAX_WORKERS = 8
RUNNABLE = (Verdict.ALL_GPU, Verdict.HYBRID)


@dataclass(frozen=True)
class RunnableModel:
    model: CatalogModel
    weight_file: str | None
    fit: FitEstimate


@dataclass(frozen=True)
class FirstStartPage:
    items: list[RunnableModel]
    scanned: int
    skipped: int


def list_runnable(
    client: HubSearchAndInfo,
    probe: HardwareProbe,
    store: ProfileStore,
    table: Mapping[str, float],
    family_id: str,
    *,
    machine_id: UUID | None,
    options: FitOptions,
    limit: int,
    offset: int,
) -> FirstStartPage:
    resolve_machine_target(machine_id)
    machine = machine_shape(get_hardware(probe, store, table))
    # shortcut: the Hub list API has no count, so paging works on the examined
    # page; upgrade with cursor paging.
    page = search_catalog(
        client, family_id, q=None, gated=None, limit=limit, offset=offset
    )

    def read(model: CatalogModel) -> ModelRequirements | None:
        try:
            requirements = read_requirements(client, model.id)
        except (DomainError, InvalidConfigError):
            return None
        # a model whose fit cannot be estimated cannot be called runnable
        return requirements if requirements.fit_status == "available" else None

    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        # map keeps the Hub order whatever the thread order.
        read_all = list(pool.map(read, page.items))
    items: list[RunnableModel] = []
    skipped = 0
    for model, requirements in zip(page.items, read_all, strict=True):
        if requirements is None:
            skipped += 1
            continue
        if model.license is None:  # search hits often lack the license tag
            model = replace(model, license=requirements.license)
        weights, weight_file = choose_weights(requirements)
        fit = estimate_requirements(requirements, machine, weights, options)
        if fit.verdict is Verdict.UNKNOWN:
            skipped += 1
        elif fit.verdict in RUNNABLE:
            items.append(RunnableModel(model, weight_file, fit))
    return FirstStartPage(items, scanned=len(page.items), skipped=skipped)
