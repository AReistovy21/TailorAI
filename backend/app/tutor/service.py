"""Chats and messages of one user; every function takes the owner id."""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any, Protocol

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth.models import User
from app.core.errors import ConflictError, NotFoundError, UnprocessableError
from app.core.jobs import service as jobs
from app.core.jobs.models import Job, JobStatus
from app.files import service as files
from app.files.models import FileEntry
from app.tutor.model import WEB_PROVIDERS
from app.tutor.models import TutorChat, TutorMessage
from app.tutor.schemas import ChatMode, QuestionAnswer

TITLE_CHARS = 60
RESEARCH_JOB = "tutor_research"
MAX_ATTACHED_FILES = 50
_SUBMIT_GRACE = timedelta(seconds=30)  # a queued job is not "active" until submitted
type NewMessage = tuple[str, str, dict[str, Any]]  # role, content, data


def check_mode(mode: ChatMode, provider: str) -> None:
    """Refuse a mode that cannot run: explain and research need web access."""
    if mode in ("explain", "research") and provider not in WEB_PROVIDERS:
        raise ConflictError(
            "web_not_available",
            "This mode needs a model with web access; choose another model",
        )


async def create_chat(
    session: AsyncSession, user_id: uuid.UUID, title: str = ""
) -> TutorChat:
    chat = TutorChat(user_id=user_id, title=title)
    session.add(chat)
    await session.commit()
    await session.refresh(chat)
    return chat


async def get_chat(
    session: AsyncSession, user_id: uuid.UUID, chat_id: uuid.UUID
) -> TutorChat:
    chat = await session.get(TutorChat, chat_id)
    if chat is None or chat.user_id != user_id:
        raise NotFoundError("chat_not_found", "Chat not found")
    return chat


async def list_chats(
    session: AsyncSession, user_id: uuid.UUID, limit: int, offset: int
) -> tuple[list[TutorChat], int]:
    where = TutorChat.user_id == user_id
    total = await session.scalar(
        select(func.count()).select_from(TutorChat).where(where)
    )
    rows = await session.scalars(
        select(TutorChat)
        .where(where)
        .order_by(TutorChat.updated_at.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(rows), total or 0


async def delete_chat(
    session: AsyncSession, user_id: uuid.UUID, chat_id: uuid.UUID
) -> None:
    await session.delete(await get_chat(session, user_id, chat_id))
    await session.commit()


async def list_messages(
    session: AsyncSession, chat_id: uuid.UUID
) -> list[TutorMessage]:
    rows = await session.scalars(
        select(TutorMessage)
        .where(TutorMessage.chat_id == chat_id)
        .order_by(TutorMessage.seq)
    )
    return list(rows)


async def add_messages(
    session: AsyncSession,
    user_id: uuid.UUID,
    chat_id: uuid.UUID,
    items: list[NewMessage],
) -> list[TutorMessage]:
    """Append messages in order; the first user text titles an untitled chat."""
    chat = await get_chat(session, user_id, chat_id)
    last = await session.scalar(
        select(func.max(TutorMessage.seq)).where(TutorMessage.chat_id == chat_id)
    )
    saved = [
        TutorMessage(
            chat_id=chat_id,
            seq=(last if last is not None else -1) + i + 1,
            role=role,
            content=content,
            data=data,
        )
        for i, (role, content, data) in enumerate(items)
    ]
    session.add_all(saved)
    if not chat.title and items and items[0][0] == "user":
        chat.title = items[0][1][:TITLE_CHARS]
    chat.updated_at = datetime.now(UTC)
    await session.commit()
    return saved


def _open_question(rows: list[TutorMessage]) -> TutorMessage | None:
    """The last answer of the tutor, if it asked a question nobody answered."""
    last = next((r for r in reversed(visible(rows)) if r.role == "assistant"), None)
    question = last.data.get("question") if last else None
    return last if question and question["answer"] is None else None


def _answer_text(question: dict[str, Any], answer: QuestionAnswer) -> str:
    said = (
        "Non lo so."
        if answer.choice is None
        else f"Risposta: {question['options'][answer.choice]}."
    )
    text = f"{said} Sicurezza: {answer.confidence}%."
    return f"{text} Ragionamento: {answer.thinking}" if answer.thinking else text


async def answer_question(
    session: AsyncSession,
    user_id: uuid.UUID,
    chat_id: uuid.UUID,
    answer: QuestionAnswer,
) -> None:
    """Save the student's reply as a user message and close the open question."""
    await get_chat(session, user_id, chat_id)
    row = _open_question(await list_messages(session, chat_id))
    if row is None or row.data["question"]["id"] != str(answer.question_id):
        raise ConflictError("question_not_open", "There is no open question to answer")
    question = row.data["question"]
    if answer.choice is not None and answer.choice >= len(question["options"]):
        raise UnprocessableError(
            "invalid_choice", "The choice is not one of the options"
        )
    stored = answer.model_dump(mode="json", by_alias=True)
    row.data = {**row.data, "question": {**question, "answer": stored}}
    await add_messages(
        session,
        user_id,
        chat_id,
        [("user", _answer_text(question, answer), {"answer": stored})],
    )


async def _find_plan(
    session: AsyncSession, user_id: uuid.UUID, chat_id: uuid.UUID, plan_id: uuid.UUID
) -> TutorMessage:
    await get_chat(session, user_id, chat_id)
    for row in await list_messages(session, chat_id):
        if row.data.get("plan", {}).get("planId") == str(plan_id):
            return row
    raise NotFoundError("plan_not_found", "Plan not found")


async def update_plan(
    session: AsyncSession,
    user_id: uuid.UUID,
    chat_id: uuid.UUID,
    plan_id: uuid.UUID,
    title: str,
    goal: str,
    questions: list[str],
) -> dict[str, Any]:
    """Replace the content of a draft plan; step ids restart from the order."""
    row = await _find_plan(session, user_id, chat_id, plan_id)
    if row.data["plan"]["status"] != "draft":
        raise ConflictError("plan_not_editable", "An approved plan cannot be edited")
    plan = {
        **row.data["plan"],
        "title": title,
        "goal": goal,
        "steps": [{"id": str(i), "question": q} for i, q in enumerate(questions)],
    }
    row.data = {**row.data, "plan": plan}  # reassign: JSONB is not change-tracked
    await session.commit()
    return plan


async def _expand(
    session: AsyncSession, user_id: uuid.UUID, entry: FileEntry
) -> list[FileEntry]:
    """The visible md and pdf files an attached entry stands for."""
    return await files._files_under(session, user_id, entry)  # noqa: SLF001


async def set_attachments(
    session: AsyncSession,
    user_id: uuid.UUID,
    chat_id: uuid.UUID,
    plan_id: uuid.UUID,
    entry_ids: list[uuid.UUID],
) -> dict[str, Any]:
    """Replace the files and folders attached to a plan (stored as id and kind only)."""
    row = await _find_plan(session, user_id, chat_id, plan_id)
    if row.data["plan"]["status"] in ("running", "done"):
        raise ConflictError("plan_not_editable", "The research already started")
    stored: list[dict[str, str]] = []
    expanded: set[uuid.UUID] = set()
    for entry_id in dict.fromkeys(entry_ids):
        entry = await files.get_visible_entry(session, user_id, entry_id)
        if entry.kind not in ("md", "pdf", "folder"):
            raise UnprocessableError(
                "unsupported_attachment_kind", "Only md and pdf files and folders"
            )
        expanded.update(e.id for e in await _expand(session, user_id, entry))
        if len(expanded) > MAX_ATTACHED_FILES:
            raise ConflictError(
                "attachments_too_large",
                f"At most {MAX_ATTACHED_FILES} files can be attached",
            )
        kind = "folder" if entry.kind == "folder" else "file"
        stored.append({"entryId": str(entry.id), "kind": kind})
    plan = {**row.data["plan"], "attachments": stored}
    row.data = {**row.data, "plan": plan}
    await session.commit()
    return plan


async def with_attachments(
    session: AsyncSession, user_id: uuid.UUID, plan: dict[str, Any]
) -> dict[str, Any]:
    """The plan with names, paths and the file count of its attachments resolved."""
    stored: list[dict[str, str]] = plan.get("attachments") or []
    if not stored:
        return plan
    resolved: list[dict[str, Any]] = []
    expanded: set[uuid.UUID] = set()
    for item in stored:
        base = {"entryId": item["entryId"], "kind": item["kind"]}
        try:
            entry = await files.get_visible_entry(
                session, user_id, uuid.UUID(item["entryId"])
            )
            expanded.update(e.id for e in await _expand(session, user_id, entry))
        except NotFoundError:
            resolved.append({**base, "name": "", "path": "", "missing": True})
            continue
        resolved.append(
            {**base, "name": entry.name, "path": entry.rel_path, "missing": False}
        )
    return {**plan, "attachments": resolved, "attachmentCount": len(expanded)}


async def approve_plan(
    session: AsyncSession, user_id: uuid.UUID, chat_id: uuid.UUID, plan_id: uuid.UUID
) -> dict[str, Any]:
    """Mark a draft plan approved (idempotent: any later state is returned as is)."""
    row = await _find_plan(session, user_id, chat_id, plan_id)
    plan: dict[str, Any] = row.data["plan"]
    if plan["status"] == "draft":
        plan = {**plan, "status": "approved"}
        row.data = {**row.data, "plan": plan}
        await session.commit()
    return plan


class JobRunnerPort(Protocol):
    def is_active(self, job_id: uuid.UUID) -> bool: ...


async def heal_plans(
    session: AsyncSession,
    user_id: uuid.UUID,
    runner: JobRunnerPort,
    rows: list[TutorMessage],
) -> None:
    """A running plan whose job has no live handler (server restart) becomes failed."""
    for row in rows:
        plan = row.data.get("plan")
        if not plan or plan["status"] != "running":
            continue
        job_id = uuid.UUID(plan["jobId"]) if plan.get("jobId") else None
        job = await jobs.get_job(session, user_id, job_id) if job_id else None
        fresh = (
            job is not None
            and job.status == JobStatus.QUEUED
            and job.created_at > datetime.now(UTC) - _SUBMIT_GRACE
        )
        if job_id and (runner.is_active(job_id) or fresh):
            continue
        row.data = {
            **row.data,
            "plan": {**plan, "status": "failed", "errorCode": "research_interrupted"},
        }
        if job is not None and job.status in (JobStatus.QUEUED, JobStatus.RUNNING):
            job.status, job.error_code = JobStatus.FAILED, "research_interrupted"
    await session.commit()


async def _healed_plan(
    session: AsyncSession,
    user_id: uuid.UUID,
    chat_id: uuid.UUID,
    plan_id: uuid.UUID,
    runner: JobRunnerPort,
) -> TutorMessage:
    row = await _find_plan(session, user_id, chat_id, plan_id)
    await heal_plans(session, user_id, runner, [row])
    return row


async def get_plan(
    session: AsyncSession,
    user_id: uuid.UUID,
    chat_id: uuid.UUID,
    plan_id: uuid.UUID,
    runner: JobRunnerPort,
) -> dict[str, Any]:
    plan: dict[str, Any] = (
        await _healed_plan(session, user_id, chat_id, plan_id, runner)
    ).data["plan"]
    return plan


async def start_research(
    session: AsyncSession,
    user_id: uuid.UUID,
    chat_id: uuid.UUID,
    plan_id: uuid.UUID,
    runner: JobRunnerPort,
) -> tuple[Job, dict[str, Any]]:
    """Store the research job and mark the plan running; the caller submits the job."""
    # The lock makes two starts of one user take turns: the second sees the first.
    await session.scalar(select(User.id).where(User.id == user_id).with_for_update())
    row = await _healed_plan(session, user_id, chat_id, plan_id, runner)
    # A failed or cancelled plan was approved before: "Riprova" may start it again.
    if row.data["plan"]["status"] not in ("approved", "failed", "cancelled"):
        raise ConflictError("plan_not_approved", "The plan must be approved first")
    live = await session.execute(
        select(Job.id, Job.status, Job.created_at).where(
            Job.owner_id == user_id,
            Job.kind == RESEARCH_JOB,
            Job.status.in_((JobStatus.QUEUED, JobStatus.RUNNING)),
        )
    )
    fresh = datetime.now(UTC) - _SUBMIT_GRACE
    if any(
        runner.is_active(job_id) or (status == JobStatus.QUEUED and created > fresh)
        for job_id, status, created in live
    ):
        raise ConflictError("research_running", "A research is already running")
    job = Job(owner_id=user_id, kind=RESEARCH_JOB)
    session.add(job)
    await session.flush()
    plan = {**row.data["plan"], "status": "running", "jobId": str(job.id)}
    plan.update(reportFileId=None, errorCode=None)
    row.data = {**row.data, "plan": plan}
    await session.commit()
    return job, plan


async def cancel_research(
    session: AsyncSession,
    user_id: uuid.UUID,
    chat_id: uuid.UUID,
    plan_id: uuid.UUID,
    runner: JobRunnerPort,
) -> dict[str, Any]:
    row = await _healed_plan(session, user_id, chat_id, plan_id, runner)
    plan: dict[str, Any] = row.data["plan"]
    if plan["status"] != "running":
        raise ConflictError("plan_not_running", "No research is running for this plan")
    try:
        await jobs.cancel_job(session, user_id, uuid.UUID(plan["jobId"]))
    except ConflictError:  # it finished a moment ago: the handler has the last word
        await session.refresh(row)
        return dict(row.data["plan"])
    plan = {**plan, "status": "cancelled"}
    row.data = {**row.data, "plan": plan}
    await session.commit()
    return plan


async def finish_plan(
    session: AsyncSession,
    user_id: uuid.UUID,
    chat_id: uuid.UUID,
    plan_id: uuid.UUID,
    **fields: Any,
) -> bool:
    """Update a plan that is still running (a cancel wins); False if it is not."""
    row = await _find_plan(session, user_id, chat_id, plan_id)
    if row.data["plan"]["status"] != "running":
        return False
    row.data = {**row.data, "plan": {**row.data["plan"], **fields}}
    await session.commit()
    return True


def history(rows: list[TutorMessage]) -> list[dict[str, Any]]:
    """The saved messages as the model's internal message dicts."""
    out: list[dict[str, Any]] = []
    for row in rows:
        if row.role == "tool":
            out.append(
                {
                    "role": "tool",
                    "toolCallId": row.data["toolCallId"],
                    "content": row.content,
                }
            )
        elif row.role == "assistant":
            asked = row.data.get("question")
            content = row.content
            if asked:  # the model must remember what it asked
                options = "; ".join(f"{i}) {o}" for i, o in enumerate(asked["options"]))
                content += f"\n\n[Domanda: {asked['prompt']} Opzioni: {options}]"
            plan = row.data.get("plan")
            if plan:  # the model must remember the plan, as the user edited it
                steps = "; ".join(
                    f"{i + 1}) {s['question']}" for i, s in enumerate(plan["steps"])
                )
                content += (
                    f"\n\n[Piano ({plan['status']}): {plan['title']}. "
                    f"Obiettivo: {plan['goal']} Passi: {steps}]"
                )
            out.append(
                {
                    "role": "assistant",
                    "content": content,
                    "toolCalls": row.data.get("toolCalls", []),
                }
            )
        else:
            out.append({"role": "user", "content": row.content})
    return out


def visible(rows: list[TutorMessage]) -> list[TutorMessage]:
    """What the student sees: his messages and the final answers, not tool traffic."""
    return [
        r
        for r in rows
        if r.role == "user" or (r.role == "assistant" and not r.data.get("toolCalls"))
    ]
