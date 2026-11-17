"""Flask application factory."""

import asyncio

from flask import Flask
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.cors import register_cors
from app.core.errors import register_error_handlers
from app.core.sessions import RedisSessionStore, SessionStore
from app.core.settings import Settings
from app.db.suite import build_suite_sessionmaker
from app.fit.auth.csrf import verify_fit_csrf
from app.fit.auth.router import blueprint as fit_auth_blueprint
from app.fit.local_llm.client import LlamaCppClient
from app.fit.recommend.gpu_catalog import GpuCatalog
from app.lab.hardware.bandwidth import load_bandwidth_table
from app.lab.hardware.probe import SystemProbe
from app.lab.hardware.router import blueprint as lab_hardware_blueprint
from app.lab.hardware.store import ProfileStore
from app.suite.access.csrf import verify_csrf
from app.suite.access.router import blueprint as suite_access_blueprint
from app.suite.auth.router import blueprint as suite_auth_blueprint
from app.suite.jobs.router import blueprint as suite_jobs_blueprint
from app.suite.roles.router import blueprint as suite_roles_blueprint
from app.suite.roles.service import seed_system_roles
from app.suite.users.cli import create_admin_command
from app.suite.users.router import blueprint as suite_users_blueprint


def create_app(
    settings: Settings | None = None, session_store: SessionStore | None = None
) -> Flask:
    """Build the TailorAI Flask application and seed the Suite system roles."""
    settings = settings or Settings.from_env()
    app = Flask(__name__)
    sessionmaker = build_suite_sessionmaker(settings.suite_database_url)
    app.extensions["suite_sessionmaker"] = sessionmaker
    app.extensions["suite_session_store"] = session_store or RedisSessionStore.from_url(
        settings.redis_url
    )
    # Validated here so a malformed catalog stops the app at startup.
    app.extensions["fit_gpu_catalog"] = GpuCatalog.load(settings.fit_gpu_catalog_path)
    app.extensions["lab_hardware_probe"] = SystemProbe()
    app.extensions["lab_profile_store"] = ProfileStore(settings.lab_data_dir)
    app.extensions["lab_gpu_bandwidth"] = load_bandwidth_table()
    # Loads the GGUF model lazily, on the first inference call.
    app.extensions["fit_local_llm"] = LlamaCppClient(settings.fit_local_model_path)
    register_error_handlers(app)
    register_cors(app, settings.allowed_origin)
    app.before_request(verify_csrf)
    app.before_request(verify_fit_csrf)
    app.register_blueprint(suite_access_blueprint)
    app.register_blueprint(suite_roles_blueprint)
    app.register_blueprint(suite_jobs_blueprint)
    app.register_blueprint(suite_auth_blueprint)
    app.register_blueprint(suite_users_blueprint)
    app.register_blueprint(fit_auth_blueprint)
    app.register_blueprint(lab_hardware_blueprint)
    app.cli.add_command(create_admin_command)
    asyncio.run(_seed(sessionmaker))
    return app


async def _seed(sessionmaker: async_sessionmaker[AsyncSession]) -> None:
    async with sessionmaker() as session:
        await seed_system_roles(session)
