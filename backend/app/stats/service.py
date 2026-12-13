"""Study statistics from the review log and the exams, and the advice on what to study.

No model call: the numbers and the ranking are deterministic and explainable.
"""

import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import ColumnElement, case, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute

from app.core.errors import ConflictError, NotFoundError
from app.exams import service as exams
from app.exams.models import Exam, ExamQuestion
from app.files import service as files
from app.files.models import FileEntry
from app.flashcards.models import Flashcard, FlashcardReview
from app.flashcards.service import BACK_CHARS, FRONT_CHARS
from app.stats.schemas import (
    AreaStat,
    DayCount,
    ExamPoint,
    FocusItem,
    HardCard,
    Overview,
    Reason,
    StudyStats,
    TopicStat,
)
from app.study.models import StudyArea, StudyEvent
from app.tags import service as tags

OTHER = "Altro"
NO_AREA = "Senza materia"
MATURE_DAYS = 21
LOW_DATA = 20
MAX_FOCUS = 5
MIN_PRIORITY = 25
WRONG_BELOW = 0.6


def shrunk(right: int, n: int) -> float:
    """Accuracy pulled towards 0.5 so a few answers do not look certain."""
    return (right + 5) / (n + 10)


@dataclass
class Counts:
    n: int = 0
    right: int = 0
    again: int = 0

    def add(self, other: "Counts") -> None:
        self.n += other.n
        self.right += other.right
        self.again += other.again


@dataclass
class Topic:
    cards: int = 0
    overdue: int = 0
    never: int = 0
    counts: Counts = field(default_factory=Counts)
    exam_scores: list[float] = field(default_factory=list)


def _exam_avg(topic: Topic) -> float | None:
    s = topic.exam_scores
    return sum(s) / len(s) if s else None


def _streak(days: dict[date, int], today: date) -> int:
    day = today if today in days else today - timedelta(days=1)
    streak = 0
    while day in days:
        streak += 1
        day -= timedelta(days=1)
    return streak


def _area_visible(
    user_id: uuid.UUID, column: InstrumentedAttribute[uuid.UUID | None]
) -> ColumnElement[bool]:
    """No area, or an area folder that is not hidden: hidden areas leave the stats."""
    return or_(
        column.is_(None),
        column.in_(select(FileEntry.id).where(files.visible_clause(user_id))),
    )


async def _review_counts(
    session: AsyncSession, user_id: uuid.UUID, area: uuid.UUID | None
) -> list[tuple[uuid.UUID | None, uuid.UUID | None, Counts]]:
    right = case((FlashcardReview.grade.in_(("good", "easy")), 1), else_=0)
    again = case((FlashcardReview.grade == "again", 1), else_=0)
    q = (
        select(
            FlashcardReview.card_id,
            FlashcardReview.area_folder_id,
            func.count(),
            func.sum(right),
            func.sum(again),
        )
        .where(
            FlashcardReview.user_id == user_id,
            _area_visible(user_id, FlashcardReview.area_folder_id),
        )
        .group_by(FlashcardReview.card_id, FlashcardReview.area_folder_id)
    )
    if area is not None:
        q = q.where(FlashcardReview.area_folder_id == area)
    rows = await session.execute(q)
    return [(c, a, Counts(n, int(r), int(g))) for c, a, n, r, g in rows]


async def _review_days(
    session: AsyncSession, user_id: uuid.UUID, area: uuid.UUID | None, today: date
) -> dict[date, int]:
    day = func.date(func.timezone("UTC", FlashcardReview.reviewed_at))
    q = (
        select(day, func.count())
        .where(
            FlashcardReview.user_id == user_id,
            _area_visible(user_id, FlashcardReview.area_folder_id),
            FlashcardReview.reviewed_at
            >= datetime.combine(today - timedelta(days=365), datetime.min.time(), UTC),
        )
        .group_by(day)
    )
    if area is not None:
        q = q.where(FlashcardReview.area_folder_id == area)
    return {d: n for d, n in await session.execute(q)}


def _overview(cards: list[Flashcard], days: dict[date, int], now: datetime) -> Overview:
    today = now.date()
    next7 = {today + timedelta(days=i): 0 for i in range(7)}
    for c in cards:
        due = max(c.due_at.astimezone(UTC).date(), today)  # overdue counts today
        if due in next7:
            next7[due] += 1
    return Overview(
        total_cards=len(cards),
        due_now=sum(c.due_at <= now for c in cards),
        due_next7=[DayCount(date=d, count=n) for d, n in next7.items()],
        reviews_last30=[
            DayCount(date=d, count=days.get(d, 0))
            for d in (today - timedelta(days=29 - i) for i in range(30))
        ],
        streak_days=_streak(days, today),
        new_cards=sum(c.reps == 0 for c in cards),
        learning=sum(c.reps > 0 and c.interval_days < MATURE_DAYS for c in cards),
        mature=sum(c.reps > 0 and c.interval_days >= MATURE_DAYS for c in cards),
    )


def _urgency(days: int | None) -> float:
    if days is None:
        return 0.2
    return 1.0 if days <= 7 else 0.6 if days <= 21 else 0.3


def _reasons(topic: Topic, accuracy: float, days: int | None) -> list[Reason]:
    out: list[Reason] = []
    if topic.counts.n and accuracy < 0.7:
        out.append(Reason(code="low_accuracy", value=round(accuracy * 100)))
    if topic.overdue:
        out.append(Reason(code="overdue", value=topic.overdue))
    avg = _exam_avg(topic)
    if avg is not None and avg < WRONG_BELOW:
        out.append(Reason(code="weak_exam", value=round(avg * 100)))
    if days is not None and days <= 21:
        out.append(Reason(code="exam_soon", value=days))
    if topic.never:
        out.append(Reason(code="never_reviewed", value=topic.never))
    return out


async def _not_topics(
    session: AsyncSession, user_id: uuid.UUID, area_ids: set[uuid.UUID | None]
) -> dict[uuid.UUID | None, set[str]]:
    """Folder names that are not topics: the area folder and the programme's folders."""
    areas = list(
        await session.scalars(
            select(StudyArea).where(
                StudyArea.user_id == user_id, StudyArea.folder_id.in_(area_ids - {None})
            )
        )
    )
    ids = {a.folder_id for a in areas} | {
        a.program_file_id for a in areas if a.program_file_id
    }
    paths = {
        i: p
        for i, p in await session.execute(
            select(FileEntry.id, FileEntry.rel_path).where(
                FileEntry.user_id == user_id, FileEntry.id.in_(ids)
            )
        )
    }
    out: dict[uuid.UUID | None, set[str]] = {}
    for a in areas:
        names = tags.folder_tags(f"{paths.get(a.folder_id, '')}/x")
        if a.program_file_id and a.program_file_id in paths:
            names |= tags.folder_tags(paths[a.program_file_id])
        out[a.folder_id] = names
    return out


async def study_stats(
    session: AsyncSession, user_id: uuid.UUID, area_id: uuid.UUID | None
) -> StudyStats:
    if area_id is not None:
        area = await files.get_visible_entry(session, user_id, area_id)
        if area.kind != "folder":
            raise NotFoundError("file_not_found", "File or folder not found")
    now = datetime.now(UTC)
    today = now.date()

    card_q = select(Flashcard).where(
        Flashcard.user_id == user_id, _area_visible(user_id, Flashcard.area_folder_id)
    )
    exam_q = select(Exam).where(
        Exam.user_id == user_id,
        Exam.score.is_not(None),
        Exam.submitted_at.is_not(None),
        _area_visible(user_id, Exam.area_folder_id),
    )
    event_q = (
        select(StudyEvent.area_folder_id, func.min(StudyEvent.date))
        .where(
            StudyEvent.user_id == user_id,
            StudyEvent.date >= today,
            _area_visible(user_id, StudyEvent.area_folder_id),
        )
        .group_by(StudyEvent.area_folder_id)
    )
    if area_id is not None:
        card_q = card_q.where(Flashcard.area_folder_id == area_id)
        exam_q = exam_q.where(Exam.area_folder_id == area_id)
    cards = list(await session.scalars(card_q))
    exam_rows = list(await session.scalars(exam_q.order_by(Exam.submitted_at)))
    next_exam = {a: d for a, d in await session.execute(event_q)}
    by_card: dict[uuid.UUID, Counts] = {}
    by_area: dict[uuid.UUID | None, Counts] = defaultdict(Counts)
    for card_id, a, counts in await _review_counts(session, user_id, area_id):
        by_area[a].add(counts)
        if card_id is not None:
            by_card[card_id] = counts
    days = await _review_days(session, user_id, area_id, today)

    file_ids = {c.source_file_id for c in cards if c.source_file_id}
    exam_notes = {e.id: [uuid.UUID(n) for n in e.note_ids] for e in exam_rows}
    file_ids |= {n for ns in exam_notes.values() for n in ns}
    file_tags = await tags.tags_of_ids(session, user_id, file_ids)
    skip = await _not_topics(
        session,
        user_id,
        {c.area_folder_id for c in cards} | {e.area_folder_id for e in exam_rows},
    )

    topics: dict[uuid.UUID | None, dict[str, Topic]] = defaultdict(
        lambda: defaultdict(Topic)
    )
    area_cards: dict[uuid.UUID | None, list[Flashcard]] = defaultdict(list)
    for c in cards:
        area_cards[c.area_folder_id].append(c)
        counts = by_card.get(c.id, Counts())
        found = file_tags.get(c.source_file_id, []) if c.source_file_id else []
        for tag in [x for x in found if x not in skip.get(c.area_folder_id, ())] or [
            OTHER
        ]:
            t = topics[c.area_folder_id][tag]
            t.cards += 1
            t.overdue += c.reps > 0 and c.due_at <= now
            t.never += counts.n == 0
            t.counts.add(counts)
    area_exams: dict[uuid.UUID | None, list[Exam]] = defaultdict(list)
    for e in exam_rows:
        area_exams[e.area_folder_id].append(e)
        skipped = skip.get(e.area_folder_id, set())
        for tag in {
            t for n in exam_notes[e.id] for t in file_tags.get(n, [])
        } - skipped:
            topics[e.area_folder_id][tag].exam_scores.append(e.score or 0.0)

    area_ids = set(area_cards) | set(area_exams) | set(by_area)
    names = {
        i: n
        for i, n in await session.execute(
            select(FileEntry.id, FileEntry.name).where(
                FileEntry.user_id == user_id,
                FileEntry.id.in_(area_ids - {None}),
                files.visible_clause(user_id),
            )
        )
    }
    out: list[AreaStat] = []
    focus: list[FocusItem] = []
    for a in area_ids:
        name = names.get(a, NO_AREA) if a else NO_AREA
        counts = by_area[a]
        acards = area_cards.get(a, [])
        recent = area_exams.get(a, [])[-5:]
        parts = []
        if counts.n:
            parts.append(shrunk(counts.right, counts.n))
        if recent:
            last3 = recent[-3:]
            parts.append(sum(e.score or 0 for e in last3) / len(last3))
        nxt = next_exam.get(a) if a else None
        days_left = (nxt - today).days if nxt else None
        out.append(
            AreaStat(
                area_folder_id=a,
                name=name,
                cards=len(acards),
                reviews=counts.n,
                accuracy=shrunk(counts.right, counts.n),
                low_data=counts.n < LOW_DATA,
                new_cards=sum(c.reps == 0 for c in acards),
                learning=sum(
                    0 < c.reps and c.interval_days < MATURE_DAYS for c in acards
                ),
                mature=sum(
                    c.reps > 0 and c.interval_days >= MATURE_DAYS for c in acards
                ),
                exam_scores=[
                    ExamPoint(
                        exam_id=e.id,
                        date=(e.submitted_at or now).astimezone(UTC).date(),
                        score=e.score or 0.0,
                    )
                    for e in recent
                ],
                next_exam_date=nxt,
                readiness=round(100 * sum(parts) / len(parts)) if parts else None,
                topics=[
                    TopicStat(
                        tag=tag,
                        cards=t.cards,
                        reviews=t.counts.n,
                        accuracy=shrunk(t.counts.right, t.counts.n),
                        low_data=t.counts.n < LOW_DATA,
                        overdue=t.overdue,
                        exam_avg=_exam_avg(t),
                    )
                    for tag, t in topics.get(a, {}).items()
                ],
            )
        )
        for tag, t in topics.get(a, {}).items():
            acc = shrunk(t.counts.right, t.counts.n)
            avg = _exam_avg(t)
            priority = 100 * (
                0.45 * (1 - acc)
                + 0.20 * (t.overdue / t.cards if t.cards else 0)
                + 0.20 * (1 - (0.5 if avg is None else avg))
                + 0.15 * _urgency(days_left)
            )
            if priority < MIN_PRIORITY:
                continue
            focus.append(
                FocusItem(
                    area_folder_id=a,
                    area_name=name,
                    tag=tag,
                    priority=round(priority, 1),
                    confidence="low" if t.counts.n < LOW_DATA else "ok",
                    reasons=_reasons(t, acc, days_left),
                )
            )
    for s in out:
        s.topics.sort(key=lambda t: (t.accuracy, t.tag))
    out.sort(key=lambda s: (s.area_folder_id is None, s.name))
    focus.sort(key=lambda f: (-f.priority, f.area_name, f.tag))
    fronts = {c.id: c for c in cards}
    hard = sorted(
        ((c, i) for c, i in by_card.items() if i.again and c in fronts),
        key=lambda p: (-p[1].again, -p[1].n, fronts[p[0]].front),
    )[:10]
    return StudyStats(
        overview=_overview(cards, days, now),
        areas=out,
        hard_cards=[
            HardCard(
                id=cid,
                front=fronts[cid].front,
                area_folder_id=fronts[cid].area_folder_id,
                again_count=i.again,
                reviews=i.n,
            )
            for cid, i in hard
        ],
        focus=focus[:MAX_FOCUS],
    )


async def cards_from_exam(
    session: AsyncSession, user_id: uuid.UUID, exam_id: uuid.UUID
) -> list[Flashcard]:
    """A card for every wrong question (score < 0.6) of a submitted exam."""
    exam = await exams.get_exam(session, user_id, exam_id)
    if exam.submitted_at is None:
        raise ConflictError("exam_not_submitted", "The exam is not submitted yet")
    seen = set(
        await session.scalars(
            select(func.lower(Flashcard.front)).where(
                Flashcard.user_id == user_id,
                Flashcard.area_folder_id == exam.area_folder_id
                if exam.area_folder_id
                else Flashcard.area_folder_id.is_(None),
            )
        )
    )
    created: list[Flashcard] = []
    questions = await session.scalars(
        select(ExamQuestion)
        .where(ExamQuestion.exam_id == exam.id)
        .order_by(ExamQuestion.seq)
    )
    for q in questions:
        if q.score is None or q.score >= WRONG_BELOW:
            continue
        back = q.reference_answer or ""
        if q.options is not None and q.correct_index is not None:
            back = q.options[q.correct_index]
        front, back = q.prompt.strip()[:FRONT_CHARS], back.strip()[:BACK_CHARS]
        if not front or not back or front.lower() in seen:
            continue
        seen.add(front.lower())
        created.append(
            Flashcard(
                user_id=user_id,
                front=front,
                back=back,
                area_folder_id=exam.area_folder_id,
            )
        )
    session.add_all(created)
    await session.commit()
    for c in created:
        await session.refresh(c)
    return created
