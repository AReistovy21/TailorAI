"""Flask application factory."""

import os
import uuid
from dataclasses import dataclass

from flask import Flask
from werkzeug.middleware.proxy_fix import ProxyFix

from app.core import agy_cli, claude_cli
from app.core.ai_settings.cli_router import blueprint as cli_accounts_blueprint
from app.core.ai_settings.router import blueprint as ai_settings_blueprint
from app.core.auth.csrf import verify_csrf
from app.core.auth.oauth_providers import OAuthProvider, build_oauth_providers
from app.core.auth.router import blueprint as auth_blueprint
from app.core.cli_accounts import CliAccounts
from app.core.cors import register_cors
from app.core.crypto import TokenCipher
from app.core.errors import register_error_handlers
from app.core.jobs.router import blueprint as jobs_blueprint
from app.core.jobs.runner import JobRunner
from app.core.mail import Mailer, build_mailer
from app.core.sessions import RedisSessionStore, SessionStore
from app.core.settings import Settings
from app.db.core import build_core_sessionmaker
from app.drive.client import UrllibDriveHttp, build_drive_config
from app.drive.router import blueprint as drive_blueprint
from app.exams.router import blueprint as exams_blueprint
from app.files.router import blueprint as files_blueprint
from app.flashcards.router import blueprint as flashcards_blueprint
from app.gcal.client import build_calendar_config
from app.gcal.router import blueprint as calendar_blueprint
from app.graph.router import blueprint as graph_blueprint
from app.knowledge.store import BedrockKnowledgeStore
from app.notes.importer.ocr import build_ocr
from app.podcasts.router import blueprint as podcasts_blueprint
from app.podcasts.tts import PollyTts
from app.search.router import blueprint as search_blueprint
from app.stats.router import blueprint as stats_blueprint
from app.study.router import blueprint as study_blueprint
from app.tags.router import blueprint as tags_blueprint
from app.tutor.model import build_model
from app.tutor.router import blueprint as tutor_blueprint

# The one machine this server runs on; jobs of the notes hub always run here.
LOCAL_MACHINE_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")


@dataclass(frozen=True)
class _LocalTarget:
    id: uuid.UUID = LOCAL_MACHINE_ID


def _resolve_local(machine_id: uuid.UUID | None) -> _LocalTarget:
    return _LocalTarget()


KB_VARS = (
    "KB_ID",
    "KB_MD_SOURCE_ID",
    "KB_PDF_SOURCE_ID",
    "KB_DATA_BUCKET",
    "KB_REGION",
)


def build_knowledge_store() -> BedrockKnowledgeStore | None:
    """On only when all five KB_* variables are set."""
    env = [os.environ.get(k) for k in KB_VARS]
    if not all(env):
        return None
    kb, md, pdf, bucket, region = env
    return BedrockKnowledgeStore(kb, md, pdf, bucket, region)  # type: ignore[arg-type]


def create_app(
    settings: Settings | None = None,
    session_store: SessionStore | None = None,
    mailer: Mailer | None = None,
    oauth_providers: dict[str, OAuthProvider] | None = None,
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
    app.extensions["jobs_runner"] = JobRunner(app.extensions["core_sessionmaker"])
    app.extensions["lab_job_handlers"] = {}  # features register their job kinds here
    app.extensions["jobs_machine_resolver"] = _resolve_local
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
    app.extensions["credentials_cipher"] = (
        TokenCipher(settings.credentials_key) if settings.credentials_key else None
    )
    app.extensions["data_dir"] = settings.data_dir
    app.extensions["drive_config"] = build_drive_config(settings)
    app.extensions["calendar_config"] = build_calendar_config(settings)
    app.extensions["drive_http"] = UrllibDriveHttp()
    app.extensions["notes_ocr_factory"] = build_ocr
    app.config["MAX_CONTENT_LENGTH"] = 25 * 1024 * 1024
    app.extensions["tutor_model_factory"] = build_model
    app.extensions["podcast_tts"] = (
        PollyTts(os.environ["POLLY_REGION"]) if os.environ.get("POLLY_REGION") else None
    )
    app.extensions["knowledge_store"] = build_knowledge_store()
    if settings.cli_homes:
        app.extensions["cli_accounts"] = CliAccounts(settings.data_dir)
        # The per-user check (binary and login) is made by the ai_settings service.
        app.extensions["claude_code_available"] = lambda: True
    else:
        app.extensions["claude_code_available"] = (
            (lambda: claude_cli.is_available() or agy_cli.is_available())
            if settings.claude_code_enabled
            else lambda: False
        )
    register_error_handlers(app)
    register_cors(app, settings.allowed_origin)
    app.before_request(verify_csrf)
    app.register_blueprint(auth_blueprint)
    app.register_blueprint(jobs_blueprint)
    app.register_blueprint(ai_settings_blueprint)
    app.register_blueprint(cli_accounts_blueprint)
    app.register_blueprint(tutor_blueprint)
    app.register_blueprint(exams_blueprint)
    app.register_blueprint(flashcards_blueprint)
    app.register_blueprint(podcasts_blueprint)
    app.register_blueprint(files_blueprint)
    app.register_blueprint(drive_blueprint)
    app.register_blueprint(calendar_blueprint)
    app.register_blueprint(graph_blueprint)
    app.register_blueprint(search_blueprint)
    app.register_blueprint(study_blueprint)
    app.register_blueprint(stats_blueprint)
    app.register_blueprint(tags_blueprint)
    return app
