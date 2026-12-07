"""Flask application factory."""

import asyncio
import logging
import os

from flask import Flask
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from werkzeug.middleware.proxy_fix import ProxyFix

from app.core.auth.csrf import verify_csrf
from app.core.auth.oauth_providers import OAuthProvider, build_oauth_providers
from app.core.auth.router import blueprint as auth_blueprint
from app.core.cors import register_cors
from app.core.errors import ServiceUnavailableError, register_error_handlers
from app.core.hf_token.crypto import TokenCipher
from app.core.hf_token.router import blueprint as hf_token_blueprint
from app.core.hf_token.service import TokenValidator
from app.core.jobs.router import blueprint as jobs_blueprint
from app.core.jobs.runner import JobRunner
from app.core.mail import Mailer, build_mailer
from app.core.sessions import RedisSessionStore, SessionStore
from app.core.settings import Settings
from app.db.core import build_core_sessionmaker
from app.db.lab import build_lab_sessionmaker
from app.lab.artifacts.router import blueprint as lab_artifacts_blueprint
from app.lab.catalog.router import blueprint as lab_catalog_blueprint
from app.lab.compatibility.router import blueprint as lab_compatibility_blueprint
from app.lab.downloads.router import blueprint as lab_downloads_blueprint
from app.lab.downloads.service import ActiveDownloads
from app.lab.engines.builtin import build_registry
from app.lab.engines.custom.router import blueprint as lab_custom_engines_blueprint
from app.lab.engines.custom.service import load_custom_engines
from app.lab.engines.custom.store import CustomEngineStore
from app.lab.engines.manager.router import blueprint as lab_engine_manager_blueprint
from app.lab.engines.manager.wiring import build_manager, register_managed_engine
from app.lab.engines.router import blueprint as lab_engines_blueprint
from app.lab.evaluation.api.router import blueprint as lab_evaluation_blueprint
from app.lab.evaluation.api.service import BenchmarkRunner, LmEvalRunner
from app.lab.first_start.router import blueprint as lab_first_start_blueprint
from app.lab.fit.router import blueprint as lab_fit_blueprint
from app.lab.generation.router import blueprint as lab_generation_blueprint
from app.lab.gpu_catalog.catalog import GpuCatalog
from app.lab.hardware.lookup import load_bandwidth_table
from app.lab.hardware.probe import SystemProbe
from app.lab.hardware.router import blueprint as lab_hardware_blueprint
from app.lab.hardware.store import ProfileStore
from app.lab.harness.pi import PiRunner, remove_leftover_agent_dirs
from app.lab.harness.router import blueprint as lab_harness_blueprint
from app.lab.harness_plugins.router import blueprint as lab_harness_plugins_blueprint
from app.lab.harness_projects.router import (
    blueprint as lab_harness_projects_blueprint,
)
from app.lab.harness_remote_engine.client import list_models
from app.lab.harness_remote_engine.router import (
    blueprint as lab_harness_remote_engine_blueprint,
)
from app.lab.harness_workflows.agent_runner import (
    HarnessSettings,
    NoSandboxCommandRunner,
)
from app.lab.harness_workflows.plugin_access import (
    NativeLauncher,
    SandboxMcpLauncher,
)
from app.lab.harness_workflows.router import (
    blueprint as lab_harness_workflows_blueprint,
)
from app.lab.harness_workflows.runners import RunnerDeps
from app.lab.harness_workflows.runs import RunRegistry, recover_interrupted
from app.lab.hf_connector.client import UrllibHubClient
from app.lab.hf_connector.errors import HubError
from app.lab.inference_profiles.router import (
    blueprint as lab_inference_profiles_blueprint,
)
from app.lab.local_llm.client import LlamaCppClient
from app.lab.machines.agent_api.router import blueprint as agent_blueprint
from app.lab.machines.colab.oauth.router import register_colab_oauth
from app.lab.machines.colab.specs_router import register_colab_specs
from app.lab.machines.providers.builtin import build_registry as build_provider_registry
from app.lab.machines.providers.router import blueprint as lab_providers_blueprint
from app.lab.machines.router import blueprint as lab_machines_blueprint
from app.lab.machines.target import resolve_machine_target
from app.lab.model_providers.probe import HttpProbe
from app.lab.model_providers.router import blueprint as lab_model_providers_blueprint
from app.lab.plugins.registry import PluginRegistry as HarnessPluginRegistry
from app.lab.plugins.remote_mcp import RemoteMcpConnector
from app.lab.qualification.router import blueprint as lab_qualification_blueprint
from app.lab.quantization.calibration.router import (
    blueprint as lab_calibration_blueprint,
)
from app.lab.quantization.layers.router import (
    blueprint as lab_layer_analyses_blueprint,
)
from app.lab.quantization.layers.source import (
    HiddenStateSource,
    TransformersHiddenStateSource,
)
from app.lab.quantization.mixed.router import (
    blueprint as lab_mixed_plans_blueprint,
)
from app.lab.quantization.registry import PluginRegistry
from app.lab.quantization.router import blueprint as lab_quantization_blueprint
from app.lab.quantization.wiring import build_quantizers
from app.lab.sandbox.router import blueprint as lab_sandbox_blueprint
from app.lab.sandbox.service import ContainerSandbox
from app.lab.training.router import blueprint as lab_training_blueprint
from app.lab.training.trainer import PeftTrainer, Trainer
from app.lab.verification.router import blueprint as lab_verification_blueprint


def create_app(
    settings: Settings | None = None,
    session_store: SessionStore | None = None,
    mailer: Mailer | None = None,
    oauth_providers: dict[str, OAuthProvider] | None = None,
    hf_token_validator: TokenValidator | None = None,
    quantizers: PluginRegistry | None = None,
    layer_source: HiddenStateSource | None = None,
    evaluation_runner: BenchmarkRunner | None = None,
    trainer: Trainer | None = None,
) -> Flask:
    """Build the TailorAI Flask application."""
    settings = settings or Settings.from_env()
    app = Flask(__name__)
    if settings.trusted_proxy_hops:
        hops = settings.trusted_proxy_hops
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=hops, x_proto=hops, x_host=hops)  # type: ignore[method-assign]  # documented werkzeug pattern
    app.extensions["signup_allowed_emails"] = settings.signup_allowed_emails
    app.extensions["signup_requires_approval"] = settings.signup_requires_approval
    app.extensions["admin_emails"] = settings.admin_emails
    app.extensions["core_sessionmaker"] = build_core_sessionmaker(
        settings.core_database_url
    )
    if settings.lab_database_url:
        app.extensions["lab_sessionmaker"] = build_lab_sessionmaker(
            settings.lab_database_url
        )
    app.extensions["lab_workflow_runs"] = RunRegistry()
    app.extensions["jobs_runner"] = JobRunner(app.extensions["core_sessionmaker"])
    if settings.lab_database_url:
        _fail_interrupted_runs(app.extensions["lab_sessionmaker"])
    app.extensions["lab_job_handlers"] = {}  # downloads build their handler per request
    app.extensions["jobs_machine_resolver"] = resolve_machine_target
    app.extensions["session_store"] = session_store or RedisSessionStore.from_url(
        settings.redis_url
    )
    app.extensions["mailer"] = mailer or build_mailer(settings)
    app.extensions["oauth_providers"] = (
        oauth_providers
        if oauth_providers is not None
        else build_oauth_providers(settings)
    )
    app.extensions["frontend_origin"] = settings.allowed_origin
    # Validated here so a malformed catalog stops the app at startup.
    app.extensions["lab_gpu_catalog"] = GpuCatalog.load(settings.gpu_catalog_path)
    app.extensions["lab_hardware_probe"] = SystemProbe()
    app.extensions["lab_profile_store"] = ProfileStore(settings.lab_data_dir)
    app.extensions["lab_gpu_bandwidth"] = load_bandwidth_table()
    # Loads the GGUF model lazily, on the first inference call.
    app.extensions["lab_local_llm"] = LlamaCppClient(settings.local_model_path)
    app.extensions["lab_engines"] = build_registry()
    load_custom_engines(
        app.extensions["lab_engines"], CustomEngineStore(settings.lab_data_dir)
    )
    app.extensions["lab_engine_manager"] = build_manager(settings.lab_data_dir)
    register_managed_engine(
        app.extensions["lab_engines"], app.extensions["lab_engine_manager"]
    )
    app.extensions["lab_hub_client"] = UrllibHubClient(settings.hf_token)
    app.extensions["hf_token_cipher"] = (
        TokenCipher(settings.hf_token_key) if settings.hf_token_key else None
    )
    app.extensions["hf_token_validator"] = hf_token_validator or _hub_accepts
    app.extensions["lab_providers"] = build_provider_registry()
    app.extensions["model_provider_probe"] = HttpProbe()
    app.extensions["lab_remote_engine_models"] = list_models
    app.extensions["lab_data_dir"] = settings.lab_data_dir
    remove_leftover_agent_dirs(settings.lab_data_dir)
    app.extensions["lab_active_downloads"] = ActiveDownloads(
        app.extensions["jobs_runner"].is_active
    )
    app.extensions["lab_quantizers"] = (
        quantizers if quantizers is not None else build_quantizers(settings)
    )
    app.extensions["lab_sandbox"] = ContainerSandbox(
        data_dir=settings.lab_data_dir, image=settings.sandbox_image
    )
    if settings.sandbox_cleanup_on_start:
        app.extensions["lab_sandbox"].remove_all()
    # Pinned pi launcher (P8.7); its bash commands run in the sandbox image.
    app.extensions["lab_harness"] = PiRunner(settings.pi_command)
    app.extensions["lab_harness_image"] = settings.sandbox_image
    # Remote MCP servers (P12.12): one connector for the API and the runs.
    app.extensions["lab_remote_mcp"] = RemoteMcpConnector()
    app.extensions["lab_workflow_runner_deps"] = RunnerDeps(
        harness=HarnessSettings(
            harness=app.extensions["lab_harness"],
            sandbox=app.extensions["lab_sandbox"],
            engines=app.extensions["lab_engine_manager"],
            image=settings.sandbox_image,
            host_env=os.environ,
            hook_runner=NoSandboxCommandRunner(),
        ),
        registry=HarnessPluginRegistry(),
        launcher=NativeLauncher(
            SandboxMcpLauncher(app.extensions["lab_sandbox"]),
            remote=app.extensions["lab_remote_mcp"],
        ),
        cipher=app.extensions["hf_token_cipher"],
    )
    app.extensions["lab_layer_source"] = (
        layer_source if layer_source is not None else TransformersHiddenStateSource()
    )
    app.extensions["lab_evaluation_runner"] = evaluation_runner or LmEvalRunner()
    app.extensions["lab_trainer"] = trainer if trainer is not None else PeftTrainer()
    register_error_handlers(app)
    register_cors(app, settings.allowed_origin)
    app.before_request(verify_csrf)
    app.register_blueprint(auth_blueprint)
    app.register_blueprint(hf_token_blueprint)
    app.register_blueprint(jobs_blueprint)
    app.register_blueprint(lab_hardware_blueprint)
    app.register_blueprint(lab_machines_blueprint)
    app.register_blueprint(agent_blueprint)
    app.register_blueprint(lab_providers_blueprint)
    register_colab_oauth(app, settings)
    register_colab_specs(app)
    app.register_blueprint(lab_catalog_blueprint)
    app.register_blueprint(lab_downloads_blueprint)
    app.register_blueprint(lab_engines_blueprint)
    app.register_blueprint(lab_engine_manager_blueprint)
    app.register_blueprint(lab_compatibility_blueprint)
    app.register_blueprint(lab_custom_engines_blueprint)
    app.register_blueprint(lab_fit_blueprint)
    app.register_blueprint(lab_generation_blueprint)
    app.register_blueprint(lab_first_start_blueprint)
    app.register_blueprint(lab_quantization_blueprint)
    app.register_blueprint(lab_evaluation_blueprint)
    app.register_blueprint(lab_calibration_blueprint)
    app.register_blueprint(lab_layer_analyses_blueprint)
    app.register_blueprint(lab_mixed_plans_blueprint)
    app.register_blueprint(lab_training_blueprint)
    app.register_blueprint(lab_artifacts_blueprint)
    app.register_blueprint(lab_inference_profiles_blueprint)
    app.register_blueprint(lab_model_providers_blueprint)
    app.register_blueprint(lab_sandbox_blueprint)
    app.register_blueprint(lab_verification_blueprint)
    app.register_blueprint(lab_harness_blueprint)
    app.register_blueprint(lab_harness_remote_engine_blueprint)
    app.register_blueprint(lab_harness_projects_blueprint)
    app.register_blueprint(lab_harness_plugins_blueprint)
    app.register_blueprint(lab_harness_workflows_blueprint)
    app.register_blueprint(lab_qualification_blueprint)
    return app


def _fail_interrupted_runs(maker: async_sessionmaker[AsyncSession]) -> None:
    """Workflow runs that were live when the last process stopped can never finish."""
    try:
        # shortcut: one backend process only, a second would fail the first's runs
        asyncio.run(recover_interrupted(maker))
    except (SQLAlchemyError, OSError):  # Lab database not migrated or unreachable
        logging.getLogger(__name__).warning("workflow runs not checked at start")


def _hub_accepts(token: str) -> bool:
    try:
        return UrllibHubClient(token).token_is_valid()
    except HubError:
        raise ServiceUnavailableError(
            "hub_unavailable", "Hugging Face cannot be reached right now"
        ) from None
