"""Exams of one user: generate from md and pdf files, store, grade."""

import uuid
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

from pydantic import BaseModel, ValidationError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import (
    ConflictError,
    DomainError,
    NotFoundError,
    UnprocessableError,
)
from app.exams.models import Exam, ExamQuestion
from app.exams.schemas import ExamCreate, ExamSubmit, GeneratedExam, GeneratedGrade
from app.files import service as files
from app.files.service import SourceText
from app.tutor.model import ChatModel, TextDelta
from app.tutor.tools import wrap_note

PROMPTS = Path(__file__).parent / "prompts"
NOTE_CHARS = 20000  # per file; longer texts are cut so the prompt stays bounded
STYLE_FILE_CHARS = 6000  # per past-exam file
STYLE_CHARS = 12000  # all past exams together
STYLE_HEADING = "Prove d'esame di riferimento (solo stile e formato)"


class ModelFailedError(DomainError):
    status = 502


def _prompt(*names: str) -> str:
    return "\n\n---\n\n".join(
        (PROMPTS / n).read_text(encoding="utf-8").strip() for n in names
    )


def _notes_text(notes: Sequence[SourceText]) -> str:
    return "\n\n".join(
        f'<note id="{n.id}">\n# {n.title}\n{n.text}\n</note>' for n in notes
    )


async def _style_text(
    session: AsyncSession,
    user_id: uuid.UUID,
    data_dir: Path,
    style_ids: list[uuid.UUID],
    material: Sequence[SourceText],
) -> str:
    """Past exams as a mould: capped, without the files that are also material."""
    if not style_ids:
        return ""
    taken = {n.id for n in material}
    left = STYLE_CHARS
    parts: list[str] = []
    for s in await files.load_sources(
        session, user_id, data_dir, style_ids, max_chars=STYLE_FILE_CHARS
    ):
        if s.id in taken or left <= 0 or not s.text.strip():
            continue
        parts.append(wrap_note(s.id, s.title, s.text[:left], s.path))
        left -= len(s.text)
    return f"\n\n{STYLE_HEADING}:\n\n" + "\n\n".join(parts) if parts else ""


async def _ask[M: BaseModel](
    model: ChatModel, system: str, content: str, schema: type[M], code: str
) -> M:
    """One JSON answer of the model; a second try if it is not valid."""
    for _ in range(2):
        text = ""
        async for piece in model.stream(
            system, [{"role": "user", "content": content}], []
        ):
            if isinstance(piece, TextDelta):
                text += piece.text
        try:
            return schema.model_validate_json(_strip_fence(text))
        except ValidationError:
            continue
    raise ModelFailedError(code, "The model did not return a valid answer")


def _strip_fence(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[-1].removesuffix("```")
    return text.strip()


async def create_exam(
    session: AsyncSession,
    user_id: uuid.UUID,
    data: ExamCreate,
    model: ChatModel,
    data_dir: Path,
) -> Exam:
    """`data.note_ids` are file ids; a folder id stands for the files under it."""
    area = (
        await files.get_visible_entry(session, user_id, data.area_folder_id)
        if data.area_folder_id
        else None
    )
    if area is not None and area.kind != "folder":
        raise NotFoundError("file_not_found", "File or folder not found")
    notes = await files.load_sources(
        session, user_id, data_dir, data.note_ids, max_chars=NOTE_CHARS
    )
    style = await _style_text(session, user_id, data_dir, data.style_ids, notes)
    if not notes:
        raise UnprocessableError("no_sources", "There are no md or pdf files to read")
    request = (
        f"Scrivi {data.question_count} domande dei tipi: {', '.join(data.kinds)}.\n\n"
        f"Appunti:\n\n{_notes_text(notes)}{style}"
    )
    generated = await _ask(
        model,
        _prompt("10-generate.md", "20-format.md"),
        request,
        GeneratedExam,
        "exam_generation_failed",
    )
    questions = [q for q in generated.questions if q.kind in data.kinds][
        : data.question_count
    ]
    if not questions:
        raise ModelFailedError(
            "exam_generation_failed", "The model did not return a valid answer"
        )
    exam = Exam(
        user_id=user_id,
        title=f"{area.name} {datetime.now(UTC):%d/%m}"
        if area
        else notes[0].title + (f" (+{len(notes) - 1})" if len(notes) > 1 else ""),
        note_ids=[str(n.id) for n in notes],
        area_folder_id=area.id if area else None,
    )
    session.add(exam)
    await session.flush()
    session.add_all(
        ExamQuestion(
            exam_id=exam.id,
            seq=i,
            kind=q.kind,
            prompt=q.prompt,
            options=q.options,
            correct_index=q.correctIndex,
            reference_answer=q.referenceAnswer,
        )
        for i, q in enumerate(questions)
    )
    await session.commit()
    await session.refresh(exam)
    return exam


async def get_exam(
    session: AsyncSession, user_id: uuid.UUID, exam_id: uuid.UUID
) -> Exam:
    exam = await session.get(Exam, exam_id)
    if exam is None or exam.user_id != user_id:
        raise NotFoundError("exam_not_found", "Exam not found")
    return exam


async def list_questions(
    session: AsyncSession, exam_id: uuid.UUID
) -> list[ExamQuestion]:
    rows = await session.scalars(
        select(ExamQuestion)
        .where(ExamQuestion.exam_id == exam_id)
        .order_by(ExamQuestion.seq)
    )
    return list(rows)


async def list_exams(
    session: AsyncSession,
    user_id: uuid.UUID,
    limit: int,
    offset: int,
    area_folder_id: uuid.UUID | None = None,
) -> tuple[list[Exam], int]:
    where = Exam.user_id == user_id
    if area_folder_id is not None:
        where = where & (Exam.area_folder_id == area_folder_id)
    total = await session.scalar(select(func.count()).select_from(Exam).where(where))
    rows = await session.scalars(
        select(Exam)
        .where(where)
        .order_by(Exam.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(rows), total or 0


async def delete_exam(
    session: AsyncSession, user_id: uuid.UUID, exam_id: uuid.UUID
) -> None:
    await session.delete(await get_exam(session, user_id, exam_id))
    await session.commit()


async def submit_exam(
    session: AsyncSession,
    user_id: uuid.UUID,
    exam_id: uuid.UUID,
    data: ExamSubmit,
    model: ChatModel,
    data_dir: Path,
) -> Exam:
    """Grade every question; nothing is saved if the model fails on an open one."""
    exam = await get_exam(session, user_id, exam_id)
    if exam.submitted_at is not None:
        raise ConflictError("exam_already_submitted", "Exam already submitted")
    questions = await list_questions(session, exam.id)
    given = {a.question_id: a.answer for a in data.answers}
    notes = await files.load_sources(
        session,
        user_id,
        data_dir,
        [uuid.UUID(i) for i in exam.note_ids],
        max_chars=NOTE_CHARS,
        strict=False,
    )
    context = _notes_text(notes)
    for q in questions:
        q.answer = given.get(q.id)
        if q.kind == "multiple_choice":
            q.score = 1.0 if q.answer == str(q.correct_index) else 0.0
        elif not (q.answer or "").strip():
            q.score, q.feedback = 0.0, "Nessuna risposta."
        else:
            grade = await _ask(
                model,
                _prompt("30-grade.md"),
                f"Appunti:\n\n{context}\n\nDomanda: {q.prompt}\n"
                f"Risposta attesa: {q.reference_answer}\n"
                f"Risposta dello studente: {q.answer}",
                GeneratedGrade,
                "exam_grading_failed",
            )
            q.score, q.feedback = grade.score, grade.feedback
    exam.score = sum(q.score or 0 for q in questions) / len(questions)
    exam.submitted_at = datetime.now(UTC)
    await session.commit()
    await session.refresh(exam)
    return exam
