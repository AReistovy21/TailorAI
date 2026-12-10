"""HTTP routes of the per-user CLI logins (N34)."""

from flask import Blueprint, Response, current_app, request

from app.core.auth.guard import current_user, require_login
from app.core.cli_accounts import CLI_PROVIDERS, CliAccounts
from app.core.errors import ConflictError, NotFoundError
from app.core.schemas import ApiModel, parse

blueprint = Blueprint("cli_accounts", __name__, url_prefix="/api/lab/ai/cli-accounts")


class CliAccountRead(ApiModel):
    provider: str
    installed: bool
    connected: bool


class CliAccountList(ApiModel):
    items: list[CliAccountRead]


class CliLoginStarted(ApiModel):
    login_id: str
    url: str


class CliLoginCode(ApiModel):
    login_id: str
    code: str


class CliLoginResult(ApiModel):
    connected: bool


def _json(model: ApiModel) -> Response:
    response = Response(
        model.model_dump_json(by_alias=True), mimetype="application/json"
    )
    response.headers["Cache-Control"] = "no-store"
    return response


def _accounts() -> CliAccounts:
    accounts: CliAccounts | None = current_app.extensions.get("cli_accounts")
    if accounts is None:
        raise ConflictError("cli_homes_off", "Per-user CLI logins are not enabled")
    return accounts


def _provider(name: str) -> str:
    if name not in CLI_PROVIDERS:
        raise NotFoundError("cli_provider_not_found", "Unknown provider")
    return name


@blueprint.get("")
@require_login
async def list_accounts() -> Response:
    rows = await _accounts().list_accounts(current_user().user_id)
    return _json(
        CliAccountList(
            items=[
                CliAccountRead(provider=p, installed=i, connected=c) for p, i, c in rows
            ]
        )
    )


@blueprint.post("/<provider>/login")
@require_login
async def start_login(provider: str) -> Response:
    login_id, url = await _accounts().start_login(
        current_user().user_id, _provider(provider)
    )
    return _json(CliLoginStarted(login_id=login_id, url=url))


@blueprint.post("/<provider>/login/code")
@require_login
async def finish_login(provider: str) -> Response:
    name = _provider(provider)
    data = parse(CliLoginCode, request.get_json(silent=True), "body")
    connected = await _accounts().finish_login(
        current_user().user_id, name, data.login_id, data.code
    )
    return _json(CliLoginResult(connected=connected))


@blueprint.delete("/<provider>")
@require_login
async def disconnect(provider: str) -> Response:
    await _accounts().disconnect(current_user().user_id, _provider(provider))
    return Response(status=204)
