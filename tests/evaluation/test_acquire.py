"""Acquisition records must be checkable, not trusted.

The tests that matter: a re-fetch that returns different bytes must be reported as ``CHANGED`` and
never silently accepted, and a payload that is missing must not read as a match.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest
from pydantic import ValidationError

from phos.evaluation.acquire import (
    AcquisitionRecord,
    AcquisitionStore,
    FetchOutcome,
    ProvenanceLedger,
    digest_file,
    record_acquisition,
    verify_acquisition,
)

WHEN = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)


def _record(
    payload: bytes = b"payload", url: str = "https://example.org/a.zip"
) -> AcquisitionRecord:
    return record_acquisition(
        corpus="corpus-a",
        url=url,
        payload=payload,
        licence_id="CC-BY-4.0",
        licence_surfaces=("https://example.org/record", "https://example.org/paper"),
        fetched_at=WHEN,
    )


# ------------------------------------------------------------------------------------------------
# Digest
# ------------------------------------------------------------------------------------------------


def test_digest_file_matches_a_known_sha256(tmp_path: Path) -> None:
    path = tmp_path / "a.bin"
    path.write_bytes(b"abc")
    # The empty-string / "abc" digests are the standard FIPS 180-4 vectors, so a change to the
    # hashing here is caught by arithmetic rather than by a snapshot.
    assert digest_file(path) == ("ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")


def test_digest_file_reads_in_chunks_and_still_agrees(tmp_path: Path) -> None:
    path = tmp_path / "big.bin"
    path.write_bytes(b"x" * 5000)
    assert digest_file(path, chunk=7) == digest_file(path, chunk=1 << 20)


def test_digest_refuses_a_missing_file(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="not a file"):
        digest_file(tmp_path / "absent.bin")


# ------------------------------------------------------------------------------------------------
# Record validity
# ------------------------------------------------------------------------------------------------


def test_record_captures_size_and_digest() -> None:
    record = _record(b"12345")
    assert record.size_bytes == 5
    assert len(record.sha256) == 64


def test_a_naive_timestamp_is_refused() -> None:
    naive = datetime(2026, 12, 6, 12, 0)
    with pytest.raises(ValidationError, match="must carry a timezone"):
        record_acquisition(
            corpus="c",
            url="https://example.org/a",
            payload=b"x",
            licence_id="CC-BY-4.0",
            licence_surfaces=("https://example.org/r",),
            fetched_at=naive,
        )


def test_a_licence_with_no_surface_is_refused() -> None:
    with pytest.raises(ValidationError):
        record_acquisition(
            corpus="c",
            url="https://example.org/a",
            payload=b"x",
            licence_id="CC-BY-4.0",
            licence_surfaces=(),
        )


def test_a_malformed_digest_is_refused() -> None:
    with pytest.raises(ValidationError):
        AcquisitionRecord(
            corpus="c",
            url="https://example.org/a",
            sha256="not-a-digest",
            size_bytes=1,
            fetched_at=WHEN,
            licence_id="CC-BY-4.0",
            licence_surfaces=("https://example.org/r",),
        )


def test_same_payload_requires_both_url_and_digest_to_agree() -> None:
    first = _record(b"abc")
    same = _record(b"abc")
    different_bytes = _record(b"abd")
    different_url = _record(b"abc", url="https://example.org/b.zip")
    assert first.same_payload(same)
    assert not first.same_payload(different_bytes)
    assert not first.same_payload(different_url)


# ------------------------------------------------------------------------------------------------
# Ledger
# ------------------------------------------------------------------------------------------------


def test_a_missing_ledger_reads_as_empty(tmp_path: Path) -> None:
    store = AcquisitionStore(tmp_path / "ledger.json")
    assert store.load().records == ()


def test_append_persists_and_orders(tmp_path: Path) -> None:
    store = AcquisitionStore(tmp_path / "ledger.json")
    later = record_acquisition(
        corpus="b",
        url="https://example.org/b",
        payload=b"b",
        licence_id="CC-BY-4.0",
        licence_surfaces=("https://example.org/r",),
        fetched_at=datetime(2026, 12, 6, 13, 0, tzinfo=UTC),
    )
    earlier = record_acquisition(
        corpus="a",
        url="https://example.org/a",
        payload=b"a",
        licence_id="CC-BY-4.0",
        licence_surfaces=("https://example.org/r",),
        fetched_at=WHEN,
    )
    store.append(later)
    ledger = store.append(earlier)
    assert [record.corpus for record in ledger.records] == ["a", "b"]
    assert [record.corpus for record in store.load().records] == ["a", "b"]


def test_a_changed_host_is_kept_as_a_second_record_not_a_replacement(tmp_path: Path) -> None:
    """A re-fetch with different bytes is evidence about the host; deleting it destroys that."""
    store = AcquisitionStore(tmp_path / "ledger.json")
    first = _record(b"v1")
    store.append(first)
    second = record_acquisition(
        corpus="corpus-a",
        url=first.url,
        payload=b"v2",
        licence_id="CC-BY-4.0",
        licence_surfaces=("https://example.org/record",),
        fetched_at=datetime(2026, 12, 7, tzinfo=UTC),
    )
    ledger = store.append(second)
    assert len(ledger.for_corpus("corpus-a")) == 2
    assert ledger.latest("corpus-a").sha256 == second.sha256


def test_latest_raises_for_an_unacquired_corpus() -> None:
    ledger = ProvenanceLedger(records=())
    with pytest.raises(KeyError, match="no acquisition is recorded"):
        ledger.latest("never-fetched")


def test_ledger_refuses_out_of_order_records() -> None:
    later = _record(b"z", url="https://example.org/z")
    with pytest.raises(ValidationError, match="ordered by"):
        ProvenanceLedger(records=(later, _record(b"a", url="https://example.org/a")))


def test_store_digest_is_stable_and_content_sensitive(tmp_path: Path) -> None:
    store = AcquisitionStore(tmp_path / "ledger.json")
    assert store.digest() == store.digest()
    before = store.digest()
    store.append(_record())
    assert store.digest() != before


def test_store_refuses_a_future_schema_version(tmp_path: Path) -> None:
    path = tmp_path / "ledger.json"
    path.write_text('{"schema_version": 2, "programme": "X", "records": []}', encoding="utf-8")
    with pytest.raises(ValueError, match="knows only 1"):
        AcquisitionStore(path).load()


# ------------------------------------------------------------------------------------------------
# Verification
# ------------------------------------------------------------------------------------------------


def test_a_matching_local_file_verifies(tmp_path: Path) -> None:
    payload = b"the bytes"
    path = tmp_path / "a.bin"
    path.write_bytes(payload)
    verdict = verify_acquisition(_record(payload), path=path)
    assert verdict.outcome is FetchOutcome.MATCH
    assert verdict.ok


def test_an_edited_local_file_is_reported_as_changed(tmp_path: Path) -> None:
    path = tmp_path / "a.bin"
    path.write_bytes(b"tampered")
    verdict = verify_acquisition(_record(b"original"), path=path)
    assert verdict.outcome is FetchOutcome.CHANGED
    assert not verdict.ok
    assert "not what was recorded" in verdict.detail


def test_a_missing_local_file_is_absent_not_a_match(tmp_path: Path) -> None:
    """The failure this test exists for: an absent payload must never read as verified."""
    verdict = verify_acquisition(_record(), path=tmp_path / "gone.bin")
    assert verdict.outcome is FetchOutcome.ABSENT
    assert not verdict.ok


def test_no_path_and_no_fetcher_is_absent() -> None:
    verdict = verify_acquisition(_record())
    assert verdict.outcome is FetchOutcome.ABSENT
    assert "nothing could be compared" in verdict.detail


def test_a_fetcher_returning_the_recorded_bytes_verifies() -> None:
    record = _record(b"fresh")
    verdict = verify_acquisition(record, fetcher=lambda _url: b"fresh")
    assert verdict.outcome is FetchOutcome.MATCH


def test_a_fetcher_returning_different_bytes_is_changed() -> None:
    record = _record(b"fresh")
    verdict = verify_acquisition(record, fetcher=lambda _url: b"different")
    assert verdict.outcome is FetchOutcome.CHANGED
    assert "finding about the host" in verdict.detail


def test_a_failing_fetcher_is_unreachable_and_does_not_raise() -> None:
    def boom(_url: str) -> bytes:
        raise ConnectionError("no route")

    verdict = verify_acquisition(_record(), fetcher=boom)
    assert verdict.outcome is FetchOutcome.UNREACHABLE
    assert "ConnectionError" in verdict.detail


def test_a_local_path_wins_over_a_fetcher(tmp_path: Path) -> None:
    """Verification must not download a gigabyte to answer a question the disk answers."""
    calls: list[str] = []

    def counting_fetcher(url: str) -> bytes:
        calls.append(url)
        return b"payload"

    path = tmp_path / "a.bin"
    path.write_bytes(b"payload")
    verdict = verify_acquisition(_record(b"payload"), path=path, fetcher=counting_fetcher)
    assert verdict.outcome is FetchOutcome.MATCH
    assert calls == []
