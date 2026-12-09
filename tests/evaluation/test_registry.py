"""The registry contract: a corpus can only support what its own facts allow.

The tests that matter here are the ceiling tests. Everything else is bookkeeping; the ceiling is
the mechanism that stops a fault corpus being quoted as a detection result, which is the mistake
this repository has already made and recorded (ADR 0040, ADR 0046, ADR 0056).
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest
from pydantic import ValidationError

from phos.evaluation.registry import (
    CLAIM_ORDER,
    ClaimCeiling,
    CorpusEntry,
    CorpusRegistry,
    IndustrialDomain,
    LabelKind,
    LicenceStatus,
    Provenance,
    SamplingRegime,
    SplitStatus,
    claim_ceiling,
    entries_from,
    load_registry,
    registry_digest,
    write_registry,
)


def _entry(**overrides: object) -> CorpusEntry:
    """Return a valid entry, with ``overrides`` applied.

    Defaults describe the strongest legal corpus, so a test for a weaker axis has to say which
    fact it is weakening rather than which facts it is strengthening.
    """
    base: dict[str, object] = {
        "name": "corpus-a",
        "title": "A corpus",
        "provenance": Provenance.AUTHENTIC,
        "labels": LabelKind.ATTACK_WINDOW,
        "split": SplitStatus.SEALED,
        "licence": LicenceStatus.CONFIRMED,
        "licence_id": "CC-BY-4.0",
        "domains": (IndustrialDomain.WATER,),
        "sampling": SamplingRegime.PER_SECOND,
        "source_note": "read from the deposit record and the license field",
    }
    base.update(overrides)
    return CorpusEntry.model_validate(base)


# ------------------------------------------------------------------------------------------------
# Ceiling derivation
# ------------------------------------------------------------------------------------------------


def test_a_refused_licence_makes_a_corpus_unusable_whatever_else_is_true() -> None:
    """A licence that forbids the use cannot be compensated for by excellent labels."""
    entry = _entry(
        licence=LicenceStatus.REFUSED,
        licence_id=None,
        labels=LabelKind.COMMAND_ACTION,
        provenance=Provenance.AUTHENTIC,
        split=SplitStatus.SEALED,
    )
    assert entry.ceiling() is ClaimCeiling.UNUSABLE


def test_a_tainted_split_makes_a_corpus_unusable() -> None:
    """A corpus whose held-back half was read is not unseen, whatever its labels say (ADR 0461)."""
    entry = _entry(split=SplitStatus.TAINTED, labels=LabelKind.COMMAND_ACTION)
    assert entry.ceiling() is ClaimCeiling.UNUSABLE


def test_no_labels_caps_a_corpus_at_an_instrument_check() -> None:
    """An unlabelled corpus cannot measure separation; it can only show an instrument moves."""
    entry = _entry(labels=LabelKind.NONE)
    assert entry.ceiling() is ClaimCeiling.INSTRUMENT_CHECK


def test_fault_labels_cap_a_corpus_at_fault_diagnosis() -> None:
    """3W's classes 1-9 are faults, so a detector scored on them measures fault detection.

    ADR 0056.
    """
    entry = _entry(labels=LabelKind.FAULT)
    assert entry.ceiling() is ClaimCeiling.FAULT_DIAGNOSIS
    assert not entry.may_support(ClaimCeiling.DETECTION_WINDOW)


def test_process_phase_labels_cap_a_corpus_below_a_detection_window() -> None:
    """Data4Cyber marks 1 Hz process phases; that is not an attack window (ADR 0046)."""
    entry = _entry(labels=LabelKind.PROCESS_PHASE)
    assert entry.ceiling() is ClaimCeiling.FAULT_DIAGNOSIS


def test_attack_tool_labels_cap_a_corpus_below_a_detection_window() -> None:
    """TU Wien's per-packet tool labels carry no application-layer content (ADR 0040)."""
    entry = _entry(labels=LabelKind.ATTACK_TOOL)
    assert entry.ceiling() is ClaimCeiling.BEHAVIOURAL_DIAGNOSIS


def test_an_authentic_attack_window_corpus_reaches_a_detection_window_claim() -> None:
    entry = _entry(labels=LabelKind.ATTACK_WINDOW, provenance=Provenance.AUTHENTIC)
    assert entry.ceiling() is ClaimCeiling.DETECTION_WINDOW


def test_a_synthetic_attack_window_corpus_cannot_reach_a_detection_window_claim() -> None:
    """A detection-window claim on our own generator is a claim about the generator (R4)."""
    entry = _entry(labels=LabelKind.ATTACK_WINDOW, provenance=Provenance.SYNTHETIC)
    assert entry.ceiling() is ClaimCeiling.BEHAVIOURAL_DIAGNOSIS


def test_command_action_labels_with_a_sealed_split_reach_attribution() -> None:
    """Attribution needs a sealed split, because it is the claim that fits labels most easily."""
    entry = _entry(labels=LabelKind.COMMAND_ACTION, split=SplitStatus.SEALED)
    assert entry.ceiling() is ClaimCeiling.ATTRIBUTION


def test_command_action_labels_with_a_declared_but_unsealed_split_stop_at_a_window() -> None:
    entry = _entry(labels=LabelKind.COMMAND_ACTION, split=SplitStatus.DECLARED)
    assert entry.ceiling() is ClaimCeiling.DETECTION_WINDOW


def test_mechanical_property_labels_give_a_behavioural_claim_on_generated_data() -> None:
    """A guaranteed mathematical property is the strongest truth, and exists only synthetic."""
    entry = _entry(labels=LabelKind.MECHANICAL_PROPERTY, provenance=Provenance.SYNTHETIC)
    assert entry.ceiling() is ClaimCeiling.BEHAVIOURAL_DIAGNOSIS


@pytest.mark.parametrize(
    ("provenance", "labels", "split", "licence", "expected"),
    [
        # Every combination of the four gates is a minimum, so no axis borrows strength.
        (
            Provenance.AUTHENTIC,
            LabelKind.COMMAND_ACTION,
            SplitStatus.SEALED,
            LicenceStatus.CONFIRMED,
            ClaimCeiling.ATTRIBUTION,
        ),
        (
            Provenance.SIMULATED,
            LabelKind.COMMAND_ACTION,
            SplitStatus.SEALED,
            LicenceStatus.CONFIRMED,
            ClaimCeiling.ATTRIBUTION,
        ),
        (
            Provenance.HARDWARE_IN_THE_LOOP,
            LabelKind.ATTACK_WINDOW,
            SplitStatus.SEALED,
            LicenceStatus.CONFIRMED,
            ClaimCeiling.DETECTION_WINDOW,
        ),
        (
            Provenance.SIMULATED,
            LabelKind.ATTACK_WINDOW,
            SplitStatus.SEALED,
            LicenceStatus.CONFIRMED,
            ClaimCeiling.DETECTION_WINDOW,
        ),
        (
            Provenance.AUTHENTIC,
            LabelKind.ATTACK_WINDOW,
            SplitStatus.SEALED,
            LicenceStatus.READ_ONCE,
            ClaimCeiling.DETECTION_WINDOW,
        ),
        (
            Provenance.AUTHENTIC,
            LabelKind.ATTACK_WINDOW,
            SplitStatus.UNSPLIT,
            LicenceStatus.CONFIRMED,
            ClaimCeiling.DETECTION_WINDOW,
        ),
    ],
)
def test_the_ceiling_is_the_minimum_over_every_gate(
    provenance: Provenance,
    labels: LabelKind,
    split: SplitStatus,
    licence: LicenceStatus,
    expected: ClaimCeiling,
) -> None:
    produced = claim_ceiling(provenance=provenance, labels=labels, split=split, licence=licence)
    assert produced is expected


def test_no_combination_produces_the_field_ceiling() -> None:
    """``FIELD`` is deliberately unreachable today.

    A field claim would need authentic provenance, a sealed split, a confirmed licence and at
    least attack-window labels. No corpus in the repository has all four at once, and the moment
    one does it should be a deliberate change to this function with a record, not an entry that
    quietly qualified.
    """
    reachable = {
        claim_ceiling(provenance=provenance, labels=labels, split=split, licence=licence)
        for provenance in Provenance
        for labels in LabelKind
        for split in SplitStatus
        for licence in LicenceStatus
    }
    assert ClaimCeiling.FIELD not in reachable


# ------------------------------------------------------------------------------------------------
# Entry validation
# ------------------------------------------------------------------------------------------------


def test_a_confirmed_licence_without_an_spdx_id_is_refused() -> None:
    with pytest.raises(ValidationError, match="licence is CONFIRMED but no licence_id"):
        _entry(licence_id=None)


def test_a_corpus_marked_as_scored_must_name_the_record() -> None:
    with pytest.raises(ValidationError, match="names no record"):
        _entry(read_by_this_repository=True, previous_use=())


def test_a_corpus_naming_previous_use_must_be_marked_as_scored() -> None:
    with pytest.raises(ValidationError, match="is not marked as scored"):
        _entry(read_by_this_repository=False, previous_use=("ADR-0046",))


def test_a_refused_licence_may_not_carry_an_spdx_id() -> None:
    with pytest.raises(ValidationError, match="refused licence has no SPDX id"):
        _entry(licence=LicenceStatus.REFUSED, licence_id="CC-BY-4.0")


def test_an_entry_refuses_unknown_fields() -> None:
    """A typo'd field must fail rather than be silently dropped from the record."""
    with pytest.raises(ValidationError):
        _entry(provenence=Provenance.AUTHENTIC)


def test_a_refusal_reason_names_the_limiting_axis_and_the_lift() -> None:
    entry = _entry(labels=LabelKind.FAULT)
    reason = entry.refusal_reason(ClaimCeiling.DETECTION_WINDOW)
    assert "fault-diagnosis" in reason
    assert "attack labels" in reason
    assert "labels are fault" in reason


def test_a_sufficient_corpus_has_no_refusal_reason() -> None:
    entry = _entry(labels=LabelKind.ATTACK_WINDOW)
    assert entry.refusal_reason(ClaimCeiling.DETECTION_WINDOW) == ""


# ------------------------------------------------------------------------------------------------
# Registry invariants
# ------------------------------------------------------------------------------------------------


def _registry(*entries: CorpusEntry) -> CorpusRegistry:
    return CorpusRegistry(created=date(2026, 12, 6), entries=tuple(entries))


def test_registry_refuses_duplicate_names() -> None:
    with pytest.raises(ValidationError, match="duplicate corpus name"):
        _registry(_entry(name="same"), _entry(name="same"))


def test_registry_refuses_an_unordered_entry_list() -> None:
    with pytest.raises(ValidationError, match="name order"):
        _registry(_entry(name="b"), _entry(name="a"))


def test_registry_lookup_by_name_and_soft_get() -> None:
    registry = _registry(_entry(name="a"), _entry(name="b"))
    assert registry.by_name("b").name == "b"
    assert registry.get("zzz") is None
    with pytest.raises(KeyError, match="not in the AGC-002 registry"):
        registry.by_name("zzz")


def test_capable_of_returns_only_corpora_at_or_above_the_ceiling() -> None:
    strong = _entry(name="a-strong", labels=LabelKind.ATTACK_WINDOW)
    weak = _entry(name="b-weak", labels=LabelKind.FAULT)
    registry = _registry(strong, weak)
    capable = registry.capable_of(ClaimCeiling.DETECTION_WINDOW)
    assert [entry.name for entry in capable] == ["a-strong"]


def test_ceiling_counts_add_up_to_the_entry_count() -> None:
    registry = _registry(
        _entry(name="a", labels=LabelKind.NONE),
        _entry(name="b", labels=LabelKind.FAULT),
        _entry(name="c", labels=LabelKind.ATTACK_WINDOW),
    )
    counts = registry.ceiling_counts()
    assert sum(counts.values()) == 3
    assert counts[ClaimCeiling.INSTRUMENT_CHECK] == 1
    assert counts[ClaimCeiling.FAULT_DIAGNOSIS] == 1
    assert counts[ClaimCeiling.DETECTION_WINDOW] == 1


def test_claim_order_is_a_total_order_over_every_member() -> None:
    assert set(CLAIM_ORDER) == set(ClaimCeiling)
    assert len(CLAIM_ORDER) == len(set(CLAIM_ORDER))


def test_entries_from_sorts_by_name() -> None:
    built = entries_from(
        [
            {
                "name": "z",
                "title": "Z",
                "provenance": "authentic",
                "labels": "attack-window",
                "split": "sealed",
                "licence": "confirmed",
                "licence_id": "CC-BY-4.0",
                "domains": ["water"],
                "sampling": "per-second",
                "source_note": "n",
            },
            {
                "name": "a",
                "title": "A",
                "provenance": "synthetic",
                "labels": "mechanical-property",
                "split": "declared",
                "licence": "confirmed",
                "licence_id": "CC-BY-4.0",
                "domains": ["water"],
                "sampling": "per-second",
                "source_note": "n",
            },
        ]
    )
    assert [entry.name for entry in built] == ["a", "z"]


# ------------------------------------------------------------------------------------------------
# Digest: the immutable manifest
# ------------------------------------------------------------------------------------------------


def test_digest_is_stable_across_a_write_and_read_round_trip(tmp_path: Path) -> None:
    registry = _registry(_entry(name="a"), _entry(name="b"))
    path = tmp_path / "registry.json"
    written = write_registry(registry, path)
    assert load_registry(path).model_dump() == registry.model_dump()
    assert registry_digest(load_registry(path)) == written


def test_digest_changes_when_any_fact_changes(tmp_path: Path) -> None:
    first = _registry(_entry(name="a", labels=LabelKind.FAULT))
    second = _registry(_entry(name="a", labels=LabelKind.ATTACK_WINDOW))
    path = tmp_path / "r.json"
    first_digest = write_registry(first, path)
    second_digest = write_registry(second, path)
    assert first_digest != second_digest


def test_digest_is_not_the_digest_of_the_formatted_file(tmp_path: Path) -> None:
    """Reformatting the file must not change the digest; changing a fact must."""
    registry = _registry(_entry(name="a"))
    path = tmp_path / "r.json"
    digest = write_registry(registry, path)
    reformatted = json.dumps(json.loads(path.read_text(encoding="utf-8")), indent=4)
    path.write_text(reformatted + "\n", encoding="utf-8")
    assert registry_digest(load_registry(path)) == digest


def test_reader_refuses_an_unknown_schema_version(tmp_path: Path) -> None:
    path = tmp_path / "r.json"
    payload = {"schema_version": 99, "created": "2026-12-06", "entries": []}
    path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ValueError, match="knows only 1"):
        load_registry(path)


def test_reader_refuses_a_non_object_file(tmp_path: Path) -> None:
    path = tmp_path / "r.json"
    path.write_text("[]", encoding="utf-8")
    with pytest.raises(ValueError, match="does not contain a JSON object"):
        load_registry(path)


def test_reader_raises_for_a_missing_file(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        load_registry(tmp_path / "absent.json")
