"""The build pipeline: extractor, auditor and merger, run as a job."""

import asyncio
import re
import uuid
from collections.abc import Awaitable, Callable
from pathlib import Path

from pydantic import BaseModel, Field, ValidationError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.claude_cli import ClaudeCliError
from app.core.jobs.runner import JobContext, JobFailure, JobHandler
from app.files.service import SourceText
from app.graph import service
from app.graph.service import ChainItem, Item
from app.tutor.model import ChatModel, TextDelta

PROMPTS = Path(__file__).parent / "prompts"
NOTE_CHARS = 20000
# shortcut: one merge call over at most this many propositions; a bigger graph
# needs candidate search (embeddings) before the call.
POOL_MAX = 300
JOB_KIND = "graph_build"


class RawProposition(BaseModel):
    ref: str = Field(min_length=1, max_length=40)
    text: str = Field(min_length=1, max_length=600)
    quote: str = Field(default="", max_length=600)


class RawChain(BaseModel):
    premises: list[str] = Field(min_length=1, max_length=5)
    conclusion: str
    justification: str = Field(default="", max_length=600)


class Extraction(BaseModel):
    propositions: list[RawProposition]
    chains: list[RawChain] = []


class Audit(BaseModel):
    rejected_propositions: list[str] = []
    rejected_chains: list[int] = []


class Link(BaseModel):
    a: str
    b: str
    why: str = Field(default="", max_length=600)


class Links(BaseModel):
    links: list[Link] = []


class Groups(BaseModel):
    groups: list[list[str]] = []


def system_prompt(stage: str) -> str:
    """The shared fragment (10) plus the one of the stage (20, 30 or 40)."""
    files = sorted(p for p in PROMPTS.glob("*.md") if p.name[:2] in ("10", stage))
    return "\n\n---\n\n".join(p.read_text(encoding="utf-8").strip() for p in files)


def _json_part(text: str) -> str:
    start, end = text.find("{"), text.rfind("}")
    return text[start : end + 1] if 0 <= start < end else text


async def ask_json[M: BaseModel](
    model: ChatModel, stage: str, user: str, schema: type[M]
) -> M:
    """One model call validated against `schema`; one retry, then the job fails."""
    system, prompt = system_prompt(stage), user
    for _ in range(2):
        text = ""
        async for piece in model.stream(
            system, [{"role": "user", "content": prompt}], []
        ):
            if isinstance(piece, TextDelta):
                text += piece.text
        try:
            return schema.model_validate_json(_json_part(text))
        except ValidationError as error:
            prompt = (
                f"{user}\n\nLa risposta precedente non era valida "
                f"({error.error_count()} errori). Rispondi solo con il JSON richiesto."
            )
    raise JobFailure(
        "graph_invalid_model_output", "The model did not return valid JSON"
    )


async def extract_note(
    model: ChatModel, note: SourceText
) -> tuple[list[Item], list[ChainItem]]:
    """Propositions and chains of one note, after the audit."""
    text = note.text[:NOTE_CHARS]
    body = f'<note id="{note.id}">\nTitolo: {note.title}\n\n{text}\n</note>'
    raw = await ask_json(model, "20", body, Extraction)
    props = {p.ref: p for p in raw.propositions}
    chains = [
        c
        for c in raw.chains
        if c.conclusion in props
        and c.conclusion not in c.premises
        and all(r in props for r in c.premises)
    ]
    if props:
        listing = "\n".join(
            f'{p.ref}: {p.text} (citazione: "{p.quote}")' for p in props.values()
        )
        listing += "\n" + "\n".join(
            f"catena {i}: {' + '.join(c.premises)} -> {c.conclusion}: {c.justification}"
            for i, c in enumerate(chains)
        )
        audit = await ask_json(
            model, "30", f"NOTA:\n{body}\n\nESTRATTO:\n{listing}", Audit
        )
        rejected = set(audit.rejected_propositions)
        chains = [
            c
            for i, c in enumerate(chains)
            if i not in audit.rejected_chains
            and rejected.isdisjoint([*c.premises, c.conclusion])
        ]
        props = {r: p for r, p in props.items() if r not in rejected}
    ids = {r: uuid.uuid4() for r in props}
    items = [Item(ids[r], p.text, {note.id: p.quote}) for r, p in props.items()]
    return items, [
        ChainItem(
            note.id,
            list(dict.fromkeys(ids[r] for r in c.premises)),
            ids[c.conclusion],
            c.justification,
        )
        for c in chains
    ]


def normalize(text: str) -> str:
    return re.sub(r"[\W_]+", " ", text.casefold()).strip()


def _absorb(target: Item, other: Item) -> None:
    for note_id, quote in other.sources.items():
        target.sources.setdefault(note_id, quote)


async def merge(
    model: ChatModel,
    existing: list[Item],
    new: list[Item],
    chains: list[ChainItem],
) -> tuple[list[Item], list[ChainItem]]:
    """Merge duplicates; returns the new nodes that stay and the remapped chains.

    Surviving old nodes in `existing` gain the sources of what merged into them.
    """
    remap: dict[uuid.UUID, uuid.UUID] = {}
    by_key = {normalize(i.text): i for i in reversed(existing)}
    kept: list[Item] = []
    for item in new:
        target = by_key.get(normalize(item.text))
        if target is None:
            by_key[normalize(item.text)] = item
            kept.append(item)
        else:
            _absorb(target, item)
            remap[item.id] = target.id
    pool = [*existing, *kept]
    if kept and len(pool) >= 2 and len(pool) <= POOL_MAX:
        names = {f"n{i}": item for i, item in enumerate(pool, 1)}
        listing = "\n".join(f"{n}: {i.text}" for n, i in names.items())
        groups = await ask_json(model, "40", listing, Groups)
        kept_ids = {i.id for i in kept}
        for group in groups.groups:
            members = list(dict.fromkeys(names[n].id for n in group if n in names))
            old = [m for m in members if m not in kept_ids]
            target_id = old[0] if old else members[0] if members else None
            if target_id is None:
                continue
            target = next(i for i in pool if i.id == target_id)
            for member in members:
                if member in kept_ids and member != target_id and member not in remap:
                    _absorb(target, next(i for i in kept if i.id == member))
                    remap[member] = target_id
        kept = [i for i in kept if i.id not in remap]
    return kept, _remap_chains(chains, remap)


async def link(
    model: ChatModel, existing: list[Item], kept: list[Item]
) -> list[ChainItem]:
    """One-premise chains between related propositions of different notes.

    Only pairs with a new proposition, so old links are not repeated.
    """
    pool = [*existing, *kept]
    if not kept or len(pool) < 2 or len(pool) > POOL_MAX:
        return []
    names = {f"n{i}": item for i, item in enumerate(pool, 1)}
    label = {
        n: i
        for i, n in enumerate(dict.fromkeys(s for it in pool for s in it.sources), 1)
    }
    listing = "\n".join(
        f"{n}: {i.text} (nota {', '.join(str(label[s]) for s in i.sources)})"
        for n, i in names.items()
    )
    found = await ask_json(model, "50", listing, Links)
    new_ids = {i.id for i in kept}
    out: list[ChainItem] = []
    seen: set[frozenset[uuid.UUID]] = set()
    for pair in found.links[:40]:
        a, b = names.get(pair.a), names.get(pair.b)
        if a is None or b is None or a.id == b.id or not (a.sources and b.sources):
            continue
        key = frozenset((a.id, b.id))
        if (
            key in seen
            or not ({a.id, b.id} & new_ids)
            or not set(a.sources).isdisjoint(b.sources)
        ):
            continue
        seen.add(key)
        owner = a if a.id in new_ids else b
        out.append(
            ChainItem(next(iter(owner.sources)), [a.id], b.id, f"Correlate: {pair.why}")
        )
    return out


def _remap_chains(
    chains: list[ChainItem], remap: dict[uuid.UUID, uuid.UUID]
) -> list[ChainItem]:
    seen: set[tuple[frozenset[uuid.UUID], uuid.UUID]] = set()
    out: list[ChainItem] = []
    for c in chains:
        conclusion = remap.get(c.conclusion, c.conclusion)
        premises = list(dict.fromkeys(remap.get(p, p) for p in c.premises))
        key = (frozenset(premises), conclusion)
        if conclusion in premises or key in seen:
            continue
        seen.add(key)
        out.append(ChainItem(c.note_id, premises, conclusion, c.justification))
    return out


READ_PARALLEL = 4  # notes read at once: usually under the provider's rate limits


async def _read_notes(
    ctx: JobContext,
    model: ChatModel,
    notes: list[SourceText],
    parallel: int = READ_PARALLEL,
) -> list[tuple[list[Item], list[ChainItem]]] | None:
    """Extract every note, a few at a time, in order; None if the job was cancelled."""
    gate = asyncio.Semaphore(parallel)
    # ctx writes use their own event loop in a thread, and their log numbers are
    # not thread safe: one at a time.
    report = asyncio.Lock()
    finished = 0

    async def one(note: SourceText) -> tuple[list[Item], list[ChainItem]] | None:
        nonlocal finished
        async with gate:
            if await asyncio.to_thread(ctx.is_cancelled):
                return None
            note_items, note_chains = await extract_note(model, note)
        finished += 1
        async with report:
            await asyncio.to_thread(
                ctx.set_progress,
                80 * finished // len(notes),
                f"Reading {note.title[:80]}",
            )
            await asyncio.to_thread(
                ctx.log,
                f"{len(note_items)} propositions, {len(note_chains)} chains in a note",
            )
        return note_items, note_chains

    results = await asyncio.gather(*(one(n) for n in notes))
    done = [r for r in results if r is not None]
    return done if len(done) == len(notes) else None


def make_handler(
    sessions: async_sessionmaker[AsyncSession],
    model: ChatModel,
    user_id: uuid.UUID,
    data_dir: Path,
    note_ids: list[uuid.UUID] | None,
    parallel: int = READ_PARALLEL,
) -> JobHandler:
    """The job: it holds the model in memory only, never in the job row.

    `parallel` is 1 for a CLI provider: it runs one call at a time per account and
    a queued call gives up after a minute."""

    def run(ctx: JobContext) -> None:
        try:
            _run(ctx)
        except JobFailure:
            raise
        except Exception as error:
            # the runner hides the cause: log its type (and the CLI's safe message)
            safe = str(error) if isinstance(error, ClaudeCliError) else ""
            ctx.log(f"Failed: {type(error).__name__} {safe}".strip())
            raise

    def _run(ctx: JobContext) -> None:
        def db[T](work: Callable[[AsyncSession], Awaitable[T]]) -> T:
            return asyncio.run(_with_session(sessions, work))

        notes = db(lambda s: service.load_notes(s, user_id, data_dir, note_ids))
        ids = [n.id for n in notes]
        items: list[Item] = []
        chains: list[ChainItem] = []
        found = asyncio.run(_read_notes(ctx, model, notes, parallel))
        if found is None:
            return
        for note_items, note_chains in found:
            items += note_items
            chains += note_chains
        if ctx.is_cancelled():
            return
        ctx.set_progress(85, "Merging duplicates")
        existing = db(lambda s: service.load_pool(s, user_id, ids))
        kept, chains = asyncio.run(merge(model, existing, items, chains))
        chains += asyncio.run(link(model, existing, kept))
        db(lambda s: service.apply_graph(s, user_id, ids, [*existing, *kept], chains))
        ctx.log(f"Graph updated: {len(kept)} new propositions, {len(chains)} chains")

    return run


async def _with_session[T](
    sessions: async_sessionmaker[AsyncSession],
    work: Callable[[AsyncSession], Awaitable[T]],
) -> T:
    async with sessions() as session:
        return await work(session)
