"""The shipped registry knows RunPod and Vast.ai, and Modal only when installed."""

from app.lab.machines.providers.builtin import build_registry


def test_build_registry_registers_runpod_and_vastai() -> None:
    ids = [p.metadata().id for p in build_registry().all()]

    assert "runpod" in ids
    assert "vastai" in ids
    assert set(ids) <= {"runpod", "vastai", "modal"}
