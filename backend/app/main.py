"""Flask application factory."""

import asyncio

from flask import Flask
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.bloom import EmailBloomFilter
from app.core.cors import register_cors
from app.core.errors import register_error_handlers
from app.core.sessions import RedisSessionStore, SessionStore
from app.core.settings import Settings
from app.db.suite import build_suite_sessionmaker
from app.fit.auth.csrf import verify_fit_csrf
from app.fit.auth.router import blueprint as fit_auth_blueprint
from app.fit.models import FitUser
from app.suite.access.csrf import verify_csrf
from app.suite.access.router import blueprint as suite_access_blueprint
from app.suite.api_keys.router import blueprint as suite_api_keys_blueprint
from app.suite.auth.router import blueprint as suite_auth_blueprint
from app.suite.groups.router import blueprint as suite_groups_blueprint
from app.suite.groups.service import seed_system_groups
from app.suite.invitations.cli import invite_admin_command
from app.suite.invitations.router import blueprint as suite_invitations_blueprint
from app.suite.jobs.router import blueprint as suite_jobs_blueprint
from app.suite.privacy.cli import purge_auth_logs_command
from app.suite.privacy.router import blueprint as suite_privacy_blueprint
from app.suite.roles.router import blueprint as suite_roles_blueprint
from app.suite.roles.service import seed_system_roles
from app.suite.security.router import blueprint as suite_security_blueprint
from app.suite.users.cli import create_admin_command
from app.suite.users.models import User
from app.suite.users.router import blueprint as suite_users_blueprint


def create_app(
    settings: Settings | None = None, session_store: SessionStore | None = None
) -> Flask:
    """Build the TailorAI Flask application and seed the Suite system roles."""
    settings = settings or Settings.from_env()
    app = Flask(__name__)
    sessionmaker = build_suite_sessionmaker(settings.suite_database_url)
    app.extensions["suite_settings"] = settings
    app.extensions["suite_sessionmaker"] = sessionmaker
    app.extensions["suite_session_store"] = session_store or RedisSessionStore.from_url(
        settings.redis_url
    )
    suite_bloom = EmailBloomFilter()
    fit_bloom = EmailBloomFilter()
    app.extensions["suite_email_bloom"] = suite_bloom
    app.extensions["fit_email_bloom"] = fit_bloom
    register_error_handlers(app)
    register_cors(app, settings.allowed_origin)
    app.before_request(verify_csrf)
    app.before_request(verify_fit_csrf)
    app.register_blueprint(suite_access_blueprint)
    app.register_blueprint(suite_roles_blueprint)
    app.register_blueprint(suite_jobs_blueprint)
    app.register_blueprint(suite_auth_blueprint)
    app.register_blueprint(suite_security_blueprint)
    app.register_blueprint(suite_api_keys_blueprint)
    app.register_blueprint(suite_groups_blueprint)
    app.register_blueprint(suite_users_blueprint)
    app.register_blueprint(suite_invitations_blueprint)
    app.register_blueprint(suite_privacy_blueprint)
    app.register_blueprint(fit_auth_blueprint)
    app.cli.add_command(create_admin_command)
    app.cli.add_command(invite_admin_command)
    app.cli.add_command(purge_auth_logs_command)
    asyncio.run(_seed(sessionmaker, suite_bloom, fit_bloom))
    return app


async def _seed(
    sessionmaker: async_sessionmaker[AsyncSession],
    suite_bloom: EmailBloomFilter,
    fit_bloom: EmailBloomFilter,
) -> None:
    async with sessionmaker() as session:
        await seed_system_roles(session)
        await seed_system_groups(session)
        for email in await session.scalars(select(User.email)):
            suite_bloom.add(email)
        for email in await session.scalars(select(FitUser.email)):
            fit_bloom.add(email)
