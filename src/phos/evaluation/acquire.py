"""Acquisition: record where bytes came from and prove you got the bytes you recorded.

AGC-002 Stage III. The mission requires "documented provenance, checksums, acquisition records and a
reproducible preprocessing pipeline" for every acquired dataset. This module is the first two, and
the policy that makes them reproducible.

The rule that shapes everything here
------------------------------------
**The bytes are never committed.** They are large, they may be licence-restricted, and a committed
payload is a payload nobody re-verifies. What is committed is an
:class:`AcquisitionRecord` -- the URL, the digest, the byte count, when it was fetched and by what
code -- and a reader re-fetches and compares. That is what makes an acquisition *checkable* rather
than merely *asserted*, and it is the same choice the data rule makes about every
payload in this repository.

Why the digest is over content and not over the file
----------------------------------------------------
Two people fetching one Zenodo record get different `.zip` files (timestamps, ordering). Two people
fetching the *same* file get the same bytes. So the record stores the SHA-256 of the bytes as
received, and an acquisition whose digest does not match is refused rather than repaired. A
re-fetch that produces a different digest is a finding -- the record's `url` may now serve something
else -- and the caller decides, which is why :func:`verify_acquisition` returns a verdict instead of
raising.

What this module does not do
----------------------------
It does not decide whether a corpus may be read. That is :mod:`phos.evaluation.registry` (the
ceiling) and the data rule (the tier). It also does not download anything on import,
and it holds no policy list of its own: a caller supplies the fetcher, so a test never touches the
network and a production fetch is visible in the caller.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import Final, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

__all__ = [
    "ACQUISITION_SCHEMA_VERSION",
    "AcquisitionRecord",
    "AcquisitionStore",
    "FetchOutcome",
    "Fetcher",
    "ProvenanceLedger",
    "Verification",
    "digest_file",
    "record_acquisition",
    "verify_acquisition",
]

#: Bumped when a field's meaning changes. A reader refuses a version it does not know.
ACQUISITION_SCHEMA_VERSION: Final = 1

#: A fetcher takes a URL and returns the bytes. The caller supplies it so tests stay offline and
#: every real fetch is visible where it happens.
Fetcher = Callable[[str], bytes]


class FetchOutcome(StrEnum):
    """What a verification attempt concluded.

    A verdict rather than an exception because the four answers need different responses: ``MATCH``
    proceeds, ``CHANGED`` is a finding about the host, ``ABSENT`` is a missing payload that may be
    re-acquired, and ``UNREACHABLE`` is a network problem that says nothing about the corpus.
    """

    MATCH = "match"
    """The bytes fetched now digest to what the record says. The payload is what was recorded."""

    CHANGED = "changed"
    """The bytes fetched now digest to something else. The host is serving different content, or
    the record was wrong. Neither is repaired here: this is a finding."""

    ABSENT = "absent"
    """The payload is not on disk and no fetcher was supplied, so nothing could be compared."""

    UNREACHABLE = "unreachable"
    """The fetch raised. Says nothing about whether the payload is correct."""


def digest_file(path: Path, *, chunk: int = 1 << 20) -> str:
    """Return the SHA-256 of a file's bytes, read in chunks.

    Chunked rather than whole-file because a corpus payload is routinely gigabytes and a digest
    must not be the reason a machine runs out of memory.

    Args:
        path: The file to digest.
        chunk: How many bytes to read per iteration. Defaults to 1 MiB.

    Returns:
        The lowercase hex digest.

    Raises:
        FileNotFoundError: When ``path`` does not exist. An absent payload is not a digest of
            nothing; it is a refusal.
    """
    if not path.is_file():
        raise FileNotFoundError(f"cannot digest {path}: it is not a file")
    hasher = hashlib.sha256()
    with path.open("rb") as handle:
        while block := handle.read(chunk):
            hasher.update(block)
    return hasher.hexdigest()


def _digest_bytes(payload: bytes) -> str:
    """Return the SHA-256 of ``payload``."""
    return hashlib.sha256(payload).hexdigest()


class AcquisitionRecord(BaseModel):
    """One payload: where it came from, what it digested to, and under what licence.

    Attributes:
        corpus: The registry name of the corpus this payload belongs to. Not enforced here,
            because a corpus may have several payloads and the registry is the authority on names.
        url: The exact URL fetched. Not the landing page: a landing page's content changes.
        sha256: The digest of the bytes as received.
        size_bytes: How many bytes, so a truncated fetch is detectable without a re-digest.
        fetched_at: When, in UTC.
        licence_id: The SPDX id recorded for this corpus when it was fetched.
        licence_surfaces: The independent surfaces the licence was read from, as URLs. At least
            one is required; two is the campaign's confirmation standard and the reason this field
            is a list rather than a string.
        programme: The programme that fetched it. Kept so a payload from another programme is not
            mistaken for this one's evidence.
        note: Anything a reader needs, such as which file inside an archive was used.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    corpus: str = Field(min_length=1)
    url: str = Field(min_length=1)
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    size_bytes: int = Field(ge=0)
    fetched_at: datetime
    licence_id: str = Field(min_length=1)
    licence_surfaces: tuple[str, ...] = Field(min_length=1)
    programme: str = "AGC-002"
    note: str = ""

    @model_validator(mode="after")
    def _check_time_is_aware(self) -> Self:
        """Refuse a naive timestamp.

        An acquisition time without a timezone cannot be ordered against another, and this
        repository has already recorded a real problem caused by exactly that ambiguity
        (the 17 November sweep, where the machine clock was UTC and
        the record had to say so).
        """
        if self.fetched_at.tzinfo is None:
            raise ValueError(
                f"{self.corpus}: fetched_at must carry a timezone; a naive timestamp cannot be "
                "ordered against another acquisition"
            )
        return self

    def same_payload(self, other: AcquisitionRecord) -> bool:
        """Return whether ``other`` records the same bytes from the same place."""
        return self.sha256 == other.sha256 and self.url == other.url


class ProvenanceLedger(BaseModel):
    """Every acquisition the programme has made, in a stable order.

    A ledger rather than a per-corpus field because a corpus is routinely one archive containing
    several files, and because two acquisitions of one corpus (a re-fetch after a host change) are
    both worth keeping: the second is evidence about the first.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: int = Field(default=ACQUISITION_SCHEMA_VERSION, ge=1)
    programme: str = "AGC-002"
    records: tuple[AcquisitionRecord, ...]

    @model_validator(mode="after")
    def _check_ordered(self) -> Self:
        """Refuse an unordered ledger, so its digest does not depend on insertion order."""
        keys = [(record.corpus, record.url, record.fetched_at) for record in self.records]
        if keys != sorted(keys):
            raise ValueError("ledger records must be ordered by (corpus, url, fetched_at)")
        return self

    def for_corpus(self, corpus: str) -> tuple[AcquisitionRecord, ...]:
        """Return every acquisition of ``corpus``, oldest first."""
        return tuple(
            sorted(
                (record for record in self.records if record.corpus == corpus),
                key=lambda record: record.fetched_at,
            )
        )

    def latest(self, corpus: str) -> AcquisitionRecord:
        """Return the most recent acquisition of ``corpus``.

        Raises:
            KeyError: When the corpus has never been acquired. An absent record is not an empty
                one: a caller asking "what did we fetch" must be told there is nothing rather than
                given a default.
        """
        records = self.for_corpus(corpus)
        if not records:
            raise KeyError(f"no acquisition is recorded for `{corpus}`")
        return records[-1]


class AcquisitionStore:
    """Reads and writes a :class:`ProvenanceLedger` at one path.

    Deliberately a class rather than free functions, because the path is a dependency and
    `CLAUDE.md` forbids global mutable state. Two stores on two paths
    cannot interfere.
    """

    def __init__(self, path: Path) -> None:
        """Bind the store to a ledger file.

        Args:
            path: Where the ledger is, or will be. Parent directories are created on write.
        """
        self._path = path

    @property
    def path(self) -> Path:
        """The ledger file this store reads and writes."""
        return self._path

    def load(self) -> ProvenanceLedger:
        """Return the ledger, or an empty one when the file does not exist yet.

        An absent ledger is a legitimate first state. A ledger that exists and will not parse is
        not, and is raised.
        """
        if not self._path.is_file():
            return ProvenanceLedger(records=())
        raw = json.loads(self._path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            raise ValueError(f"{self._path} does not contain a JSON object")
        version = raw.get("schema_version")
        if version != ACQUISITION_SCHEMA_VERSION:
            raise ValueError(
                f"{self._path} declares schema_version {version!r}; this reader knows only "
                f"{ACQUISITION_SCHEMA_VERSION}"
            )
        return ProvenanceLedger.model_validate(raw)

    def append(self, record: AcquisitionRecord) -> ProvenanceLedger:
        """Add ``record`` and rewrite the ledger in canonical order.

        Appending rather than replacing is the point: a second acquisition of the same URL with a
        different digest is a finding about the host, and deleting the first would destroy the
        evidence that anything changed.

        Args:
            record: The acquisition to add.

        Returns:
            The ledger as written, so a caller can report the new state without re-reading.
        """
        existing = self.load()
        merged = (*existing.records, record)
        ordered = tuple(sorted(merged, key=lambda item: (item.corpus, item.url, item.fetched_at)))
        ledger = ProvenanceLedger(records=ordered)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_text(
            json.dumps(ledger.model_dump(mode="json"), sort_keys=True, indent=2) + "\n",
            encoding="utf-8",
        )
        return ledger

    def digest(self) -> str:
        """Return the SHA-256 of the ledger's canonical content.

        A protocol can name this to freeze "exactly these acquisitions" without freezing the file's
        formatting.
        """
        payload = self.load().model_dump(mode="json")
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Verification:
    """The answer to "are the bytes on disk still the bytes we recorded".

    Attributes:
        outcome: Which of the four answers.
        record: The acquisition being checked.
        observed_sha256: What was found, when something was.
        detail: One line a report can print.
    """

    outcome: FetchOutcome
    record: AcquisitionRecord
    observed_sha256: str | None
    detail: str

    @property
    def ok(self) -> bool:
        """Return whether the payload verified."""
        return self.outcome is FetchOutcome.MATCH


def record_acquisition(
    *,
    corpus: str,
    url: str,
    payload: bytes,
    licence_id: str,
    licence_surfaces: tuple[str, ...],
    fetched_at: datetime | None = None,
    note: str = "",
) -> AcquisitionRecord:
    """Build an acquisition record for bytes already in hand.

    The caller fetched the bytes, so the caller can say where from and under what. This function
    only refuses the two things that make a record unfalsifiable: a licence with no surface and a
    timestamp with no timezone.

    Args:
        corpus: Registry name of the corpus.
        url: The exact URL the bytes came from.
        payload: The bytes as received.
        licence_id: SPDX id recorded for the corpus at fetch time.
        licence_surfaces: URLs the licence was read from. At least one, and the campaign's
            confirmation standard is two independent ones.
        fetched_at: When the fetch happened. Defaults to now in UTC.
        note: Free text for a reader.

    Returns:
        The record.
    """
    return AcquisitionRecord(
        corpus=corpus,
        url=url,
        sha256=_digest_bytes(payload),
        size_bytes=len(payload),
        fetched_at=fetched_at or datetime.now(UTC),
        licence_id=licence_id,
        licence_surfaces=licence_surfaces,
        note=note,
    )


def verify_acquisition(
    record: AcquisitionRecord,
    *,
    path: Path | None = None,
    fetcher: Fetcher | None = None,
) -> Verification:
    """Check recorded bytes against a local file or a fresh fetch.

    Local file first: it is free and it catches an edited payload. The fetcher is only consulted
    when no path is given, so a verification run does not re-download a multi-gigabyte archive to
    answer a question the disk already answers.

    Args:
        record: The acquisition to verify.
        path: A local file holding the bytes, if one exists.
        fetcher: A callable that returns the bytes at ``record.url``.

    Returns:
        The verdict. Never raises for a mismatch, a missing payload or a network fault: those are
        answers, and a caller that wants an exception can raise on the verdict.
    """
    if path is not None:
        if not path.is_file():
            return Verification(
                outcome=FetchOutcome.ABSENT,
                record=record,
                observed_sha256=None,
                detail=f"{path} is not present; nothing was compared",
            )
        observed = digest_file(path)
        if observed == record.sha256:
            return Verification(
                outcome=FetchOutcome.MATCH,
                record=record,
                observed_sha256=observed,
                detail=f"{path.name} digests to the recorded sha256",
            )
        return Verification(
            outcome=FetchOutcome.CHANGED,
            record=record,
            observed_sha256=observed,
            detail=(
                f"{path.name} digests to {observed[:12]}..., the record says "
                f"{record.sha256[:12]}... The payload is not what was recorded and is not "
                "repaired here."
            ),
        )

    if fetcher is None:
        return Verification(
            outcome=FetchOutcome.ABSENT,
            record=record,
            observed_sha256=None,
            detail="no local path and no fetcher supplied, so nothing could be compared",
        )

    try:
        payload = fetcher(record.url)
    except Exception as error:
        return Verification(
            outcome=FetchOutcome.UNREACHABLE,
            record=record,
            observed_sha256=None,
            detail=f"fetching {record.url} raised {type(error).__name__}: {error}",
        )

    observed = _digest_bytes(payload)
    if observed == record.sha256:
        return Verification(
            outcome=FetchOutcome.MATCH,
            record=record,
            observed_sha256=observed,
            detail=f"{record.url} still serves the recorded bytes",
        )
    return Verification(
        outcome=FetchOutcome.CHANGED,
        record=record,
        observed_sha256=observed,
        detail=(
            f"{record.url} now digests to {observed[:12]}..., the record says "
            f"{record.sha256[:12]}... A host that changes content under a stable URL is a finding "
            "about the host."
        ),
    )
