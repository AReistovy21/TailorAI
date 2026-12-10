"""The Bedrock Knowledge Base behind a small Protocol (credentials: instance role)."""

import asyncio
import json
import uuid
from collections.abc import Collection
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

MD, PDF = "md", "pdf"  # key prefix and data source of each kind
_EXT = {MD: ".md", PDF: ".pdf"}


@dataclass(frozen=True)
class Hit:
    file_id: str
    text: str
    score: float


class KnowledgeStore(Protocol):
    async def list_files(self, user_id: uuid.UUID, kind: str) -> dict[str, str]:
        """file id -> version of the user's objects of this kind."""
        ...

    async def put_text(
        self, user_id: uuid.UUID, file_id: str, text: str, version: str
    ) -> None: ...

    async def put_pdf(
        self, user_id: uuid.UUID, file_id: str, path: Path, version: str
    ) -> None: ...

    async def delete(self, user_id: uuid.UUID, file_id: str, kind: str) -> None: ...

    async def start_ingestion(self, kinds: Collection[str]) -> set[str]:
        """Start one job per kind; the kinds refused because one is running."""
        ...

    async def retrieve(
        self, user_id: uuid.UUID, query: str, limit: int
    ) -> list[Hit]: ...


def _key(user_id: uuid.UUID, file_id: str, kind: str) -> str:
    return f"{kind}/{user_id}/{file_id}{_EXT[kind]}"


class BedrockKnowledgeStore:
    """Blocking boto3 calls run in a thread; the clients can be injected for tests."""

    def __init__(
        self,
        kb_id: str,
        md_source_id: str,
        pdf_source_id: str,
        bucket: str,
        region: str | None = None,
        *,
        s3: Any = None,
        agent: Any = None,
        runtime: Any = None,
    ) -> None:
        self._kb = kb_id
        self._sources = {MD: md_source_id, PDF: pdf_source_id}
        self._bucket = bucket
        if s3 is None or agent is None or runtime is None:
            import boto3  # prod extra: only the server with Bedrock installs it

            s3 = s3 or boto3.client("s3", region_name=region)
            agent = agent or boto3.client("bedrock-agent", region_name=region)
            runtime = runtime or boto3.client(
                "bedrock-agent-runtime", region_name=region
            )
        self._s3, self._agent, self._runtime = s3, agent, runtime

    async def list_files(self, user_id: uuid.UUID, kind: str) -> dict[str, str]:
        return await asyncio.to_thread(self._list_files, user_id, kind)

    def _list_files(self, user_id: uuid.UUID, kind: str) -> dict[str, str]:
        # shortcut: one head_object per object to read its version; use an
        # inventory table if users get thousands of files.
        found: dict[str, str] = {}
        prefix = f"{kind}/{user_id}/"
        pages = self._s3.get_paginator("list_objects_v2").paginate(
            Bucket=self._bucket, Prefix=prefix
        )
        for page in pages:
            for obj in page.get("Contents", []):
                name = obj["Key"][len(prefix) :]
                if not name.endswith(_EXT[kind]):
                    continue
                head = self._s3.head_object(Bucket=self._bucket, Key=obj["Key"])
                found[name[: -len(_EXT[kind])]] = head.get("Metadata", {}).get("v", "")
        return found

    def _sidecar(self, user_id: uuid.UUID, file_id: str, key: str) -> None:
        meta = {"metadataAttributes": {"userId": str(user_id), "fileId": file_id}}
        self._s3.put_object(
            Bucket=self._bucket,
            Key=f"{key}.metadata.json",
            Body=json.dumps(meta).encode(),
            ContentType="application/json",
        )

    async def put_text(
        self, user_id: uuid.UUID, file_id: str, text: str, version: str
    ) -> None:
        def go() -> None:
            key = _key(user_id, file_id, MD)
            self._sidecar(user_id, file_id, key)
            self._s3.put_object(
                Bucket=self._bucket,
                Key=key,
                Body=text.encode(),
                ContentType="text/markdown",
                Metadata={"v": version},
            )

        await asyncio.to_thread(go)

    async def put_pdf(
        self, user_id: uuid.UUID, file_id: str, path: Path, version: str
    ) -> None:
        def go() -> None:
            key = _key(user_id, file_id, PDF)
            self._sidecar(user_id, file_id, key)
            self._s3.upload_file(  # streams from disk, multipart for big files
                Filename=str(path),
                Bucket=self._bucket,
                Key=key,
                ExtraArgs={
                    "Metadata": {"v": version},
                    "ContentType": "application/pdf",
                },
            )

        await asyncio.to_thread(go)

    async def delete(self, user_id: uuid.UUID, file_id: str, kind: str) -> None:
        key = _key(user_id, file_id, kind)
        objects = [{"Key": key}, {"Key": f"{key}.metadata.json"}]
        await asyncio.to_thread(
            self._s3.delete_objects, Bucket=self._bucket, Delete={"Objects": objects}
        )

    async def start_ingestion(self, kinds: Collection[str]) -> set[str]:
        def go() -> set[str]:
            busy: set[str] = set()
            for kind in kinds:
                try:
                    self._agent.start_ingestion_job(
                        knowledgeBaseId=self._kb, dataSourceId=self._sources[kind]
                    )
                except Exception as error:
                    code = getattr(error, "response", {}).get("Error", {}).get("Code")
                    if code != "ConflictException":
                        raise
                    busy.add(kind)
            return busy

        return await asyncio.to_thread(go)

    async def retrieve(self, user_id: uuid.UUID, query: str, limit: int) -> list[Hit]:
        reply = await asyncio.to_thread(
            self._runtime.retrieve,
            knowledgeBaseId=self._kb,
            retrievalQuery={"text": query},
            retrievalConfiguration={
                "vectorSearchConfiguration": {
                    "numberOfResults": limit,
                    # the isolation of users: never call retrieve without it
                    "filter": {"equals": {"key": "userId", "value": str(user_id)}},
                }
            },
        )
        hits = []
        for r in reply.get("retrievalResults", []):
            file_id = (r.get("metadata") or {}).get("fileId")
            if isinstance(file_id, str):
                hits.append(
                    Hit(file_id, r["content"]["text"], float(r.get("score", 0)))
                )
        return hits
