"""EngineManager: the one door to install, import, start and stop engines (Facade)."""

import re
import threading
import uuid
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path

from app.lab.engines.manager.domain import (
    API_STYLES,
    CatalogEntry,
    EngineSession,
    InferenceConfig,
    InstalledEngine,
    Provider,
)
from app.lab.engines.manager.errors import (
    EngineNotInCatalogError,
    EngineNotInstalledYetError,
    EngineStartError,
    InvalidLaunchTemplateError,
    InvalidLocalEngineError,
    ModelFileMissingError,
    ModelFormatUnsupportedError,
    ModelOutsideFolderError,
    SessionNotFoundError,
)
from app.lab.engines.manager.factory import ProviderFactory
from app.lab.engines.manager.host import Host
from app.lab.engines.manager.processes import (
    Process,
    free_port,
    launch,
    wait_healthy,
)
from app.lab.engines.manager.runtime import adapter_for, validate_template
from app.lab.engines.manager.store import list_installed

type Log = Callable[[str], None]
type ShouldStop = Callable[[], bool]
CONTAINER_PORT = 8080
CONTAINER_MODELS = "/models"
PRESETS: dict[str, tuple[str, ...]] = {
    "llama_cpp": (
        "--model",
        "{model_path}",
        "--port",
        "{port}",
        "-ngl",
        "{gpu_layers}",
        "-c",
        "{ctx_size}",
    ),  # fmt: skip
    "openai": (
        "--model",
        "{model_path}",
        "--port",
        "{port}",
        "--max-model-len",
        "{ctx_size}",
    ),  # fmt: skip
}


@dataclass
class _Live:
    session: EngineSession
    process: Process
    stop_argv: list[str] | None  # docker: the container outlives the CLI on Windows


def _no_log(line: str) -> None:
    return


def _never() -> bool:
    return False


class _BootLog:
    """Forwards the engine's output to the start job only until the engine is ready.

    After that the pump keeps draining the pipe (an unread pipe freezes the engine)
    but nothing more is written into a job that has already ended.
    """

    def __init__(self, log: Log) -> None:
        self._log = log
        self.open = True

    def __call__(self, line: str) -> None:
        if self.open:
            self._log(line)


def _format_of(path: Path) -> str:
    if path.is_dir():
        return "safetensors"  # a Hugging Face folder
    return path.suffix.lower().lstrip(".")


class EngineManager:
    def __init__(
        self,
        engines_dir: Path,
        models_dir: Path,
        catalog: Mapping[str, CatalogEntry],
        factory: ProviderFactory,
        host: Host,
        *,
        launch_fn: Callable[[Sequence[str], Log], Process] = launch,
        health_fn: Callable[[str, Process, float, ShouldStop], None] = wait_healthy,
        port_fn: Callable[[], int] = free_port,
        health_timeout: float = 300.0,
    ) -> None:
        self._engines_dir = engines_dir
        self._models_dir = models_dir
        self._catalog = catalog
        self._factory = factory
        self._host = host
        self._launch = launch_fn
        self._health = health_fn
        self._port = port_fn
        self._health_timeout = health_timeout
        self._live: dict[uuid.UUID, _Live] = {}
        self._lock = threading.Lock()
        self._start_lock = threading.Lock()  # one start at a time
        self._starting: _Live | None = None  # launched, not healthy yet

    # --- install and import -------------------------------------------------

    @property
    def catalog(self) -> Mapping[str, CatalogEntry]:
        return self._catalog

    def install_remote_engine(
        self,
        engine_id: str,
        log: Log = _no_log,
        should_stop: ShouldStop = _never,
    ) -> InstalledEngine:
        entry = self._catalog.get(engine_id)
        if entry is None:
            raise EngineNotInCatalogError
        return self._factory.for_provider(entry.provider).install(
            entry, log, should_stop
        )

    def import_local_engine(
        self,
        binary_path: str,
        name: str,
        supported_formats: Sequence[str],
        preset_type: str,
        custom_args: Sequence[str] | None = None,
    ) -> InstalledEngine:
        slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:56]
        formats = tuple(f.strip().lower() for f in supported_formats if f.strip())
        if not slug or not formats or preset_type not in API_STYLES:
            raise InvalidLocalEngineError("Name, formats and preset are required.")
        template = custom_args if preset_type == "custom" else PRESETS[preset_type]
        if not template:
            raise InvalidLocalEngineError("The custom preset needs its arguments.")
        try:
            validate_template(template)
        except InvalidLaunchTemplateError:
            raise InvalidLocalEngineError(
                "The arguments use an unknown placeholder or a non-loopback host."
            ) from None
        entry = CatalogEntry(
            id=f"local-{slug}",
            name=name.strip(),
            provider=Provider.LOCAL,
            version="local",
            supported_formats=formats,
            launch_args_template=tuple(template),
            health_endpoint="/health",
            api_style=preset_type,
            executable=binary_path,
        )
        return self._factory.for_provider(Provider.LOCAL).install(entry, _no_log)

    def list_installed(self) -> list[InstalledEngine]:
        return list_installed(self._engines_dir)

    def list_compatible_engines(self, model_format: str) -> list[InstalledEngine]:
        wanted = model_format.lower()
        return [
            e
            for e in self.list_installed()
            if wanted in (f.lower() for f in e.supported_formats)
        ]

    # --- run ----------------------------------------------------------------

    def _resolve_model(self, model_path: str) -> Path:
        resolved = Path(model_path).resolve()
        if not resolved.is_relative_to(self._models_dir.resolve()):
            raise ModelOutsideFolderError
        if not resolved.exists():
            raise ModelFileMissingError
        return resolved

    def start_engine(
        self,
        engine_id: str,
        model_path: str,
        runtime_config: InferenceConfig,
        log: Log = _no_log,
        should_stop: ShouldStop = _never,
    ) -> EngineSession:
        engine = next((e for e in self.list_installed() if e.id == engine_id), None)
        if engine is None:
            raise EngineNotInstalledYetError
        model = self._resolve_model(model_path)
        if _format_of(model) not in (f.lower() for f in engine.supported_formats):
            raise ModelFormatUnsupportedError
        with self._start_lock:  # two starts would leave two models in VRAM
            if should_stop():  # cancelled while queued: do not kill the running engine
                raise EngineStartError("The start was cancelled.")
            self.stop_engine()  # one engine at a time: frees the VRAM
            return self._launch_and_register(
                engine, model, runtime_config, _BootLog(log), should_stop
            )

    def _launch_and_register(
        self,
        engine: InstalledEngine,
        model: Path,
        config: InferenceConfig,
        boot_log: _BootLog,
        should_stop: ShouldStop,
    ) -> EngineSession:
        port = self._port()
        session_id = uuid.uuid4()
        argv, stop_argv = self._command(engine, model, config, port, session_id)
        process = self._launch(argv, boot_log)
        pending = _Live(
            EngineSession(
                session_id,
                engine.id,
                "",
                port,
                "",
                api_style=engine.api_style,
            ),
            process,
            stop_argv,
        )
        self._starting = pending  # so stop_engine() can end an engine still booting
        try:
            self._health(
                f"http://127.0.0.1:{port}{engine.health_endpoint}",
                process,
                self._health_timeout,
                should_stop,
            )
            if should_stop():
                raise EngineStartError("The start was cancelled.")
        except BaseException:
            self._stop_live(pending)
            raise
        finally:
            self._starting = None
            boot_log.open = False
        session = EngineSession(
            session_id,
            engine.id,
            f"http://127.0.0.1:{port}/v1",
            port,
            str(model),
            api_style=engine.api_style,
        )
        with self._lock:
            self._live[session_id] = _Live(session, process, stop_argv)
        return session

    def _command(
        self,
        engine: InstalledEngine,
        model: Path,
        config: InferenceConfig,
        port: int,
        session_id: uuid.UUID,
    ) -> tuple[list[str], list[str] | None]:
        adapter = adapter_for(engine.api_style)
        if engine.provider is not Provider.DOCKER:
            args = adapter.build_args(
                engine, replace(config, model_path=str(model), port=port)
            )
            return [engine.executable_path, *args], None
        models = self._models_dir.resolve()
        inside = f"{CONTAINER_MODELS}/{model.relative_to(models).as_posix()}"
        # Inside the container the server must listen on every interface; the port
        # mapping keeps it reachable from this machine only.
        args = adapter.build_args(
            engine,
            replace(config, model_path=inside, port=CONTAINER_PORT),
            host="0.0.0.0",  # noqa: S104
        )
        name = f"tailor-engine-{session_id.hex[:12]}"
        argv = [
            "docker", "run", "--rm", "--name", name,
            "-p", f"127.0.0.1:{port}:{CONTAINER_PORT}",
            "-v", f"{models}:{CONTAINER_MODELS}:ro",
            engine.executable_path, *args,
        ]  # fmt: skip
        return argv, ["docker", "stop", name]

    def list_sessions(self) -> list[EngineSession]:
        with self._lock:
            return [live.session for live in self._live.values()]

    def stop_engine(self, session_id: uuid.UUID | None = None) -> None:
        with self._lock:
            if session_id is None:
                lives = list(self._live.values())
                if self._starting is not None:
                    lives.append(self._starting)
                self._live.clear()
            elif session_id in self._live:
                lives = [self._live.pop(session_id)]
            else:
                raise SessionNotFoundError
        for live in lives:
            self._stop_live(live)

    def _stop_live(self, live: _Live) -> None:
        live.process.stop()
        if live.stop_argv:
            self._host.run(live.stop_argv)
