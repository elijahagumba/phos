"""The independent evaluation registry: corpora, their provenance, and what each can support.

AGC-002 Stage III. This package is **outside the detection core** and imports no core package, so
a detector's result can never depend on a registry entry (the boundary ADR 0475 draws for
the research corpus, applied here for the same reason).

What this module is for
-----------------------
The repository already has ``data/registry.json``, which is the *operational* record of corpora
PHOS has or has declined. That file answers "what may we read". This package answers a different
question, which no existing file answers:

    what can each corpus *support a claim about*, and what evidence licenses that claim?

That distinction is the whole point of an independent evaluation programme. A corpus can be
perfectly legal to read and still be unable to support a detection claim, because its labels are
faults, or its sampling is downsampled, or its split is unsealed. The existing manifests record
that per corpus in prose. This package makes it a typed object a harness can refuse on.

The three axes, kept apart
--------------------------
Every corpus is scored on three independent axes, and **no axis can substitute for another**:

* :class:`Provenance` — where the bytes came from. ``AUTHENTIC`` means an operator or a
  peer-reviewed deposition, ``SIMULATED`` means a computer generated it, ``SYNTHETIC`` means this
  repository generated it. A simulated corpus cannot become authentic by being large.
* :class:`LabelKind` — what the labels actually mark. The repository's hardest-won lesson is that
  a published dataset's labels are frequently not what its paper calls them: 3W classes 1-9 are
  faults, Data4Cyber marks 1 Hz process phases, TU Wien has no attacker command action at all
  (ADR 0040). The kinds here are ordered by what they can support, weakest first.
* :class:`ClaimCeiling` — the strongest claim a corpus may appear in. This is **derived** from the
  first two axes by :func:`claim_ceiling`, not typed in, so a corpus cannot be promoted by editing
  one field.

Why the ceiling is derived rather than declared
-----------------------------------------------
A registry where each entry states its own ceiling is a registry where a wrong entry is a
single-field mistake nobody notices. Deriving it means the *rule* is one function, the entries
carry only facts, and a test can assert that no entry claims more than its facts allow.

What this module deliberately does not do
-----------------------------------------
It does not acquire, parse, download or validate a payload. Acquisition is
:mod:`phos.evaluation.acquire`, which records checksums and never commits bytes. This module is
the *contract*: what a corpus is, what it can support, and what would refuse it.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable, Mapping, Sequence
from datetime import date, datetime
from enum import StrEnum
from pathlib import Path
from typing import Final, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

__all__ = [
    "CLAIM_ORDER",
    "ClaimCeiling",
    "CorpusEntry",
    "CorpusRegistry",
    "IndustrialDomain",
    "LabelKind",
    "LicenceStatus",
    "Provenance",
    "SamplingRegime",
    "SplitStatus",
    "claim_ceiling",
    "load_registry",
    "registry_digest",
    "write_registry",
]


class Provenance(StrEnum):
    """Where a corpus's bytes originated.

    Ordered from most to least evidential value. ``AUTHENTIC`` is the only value that can support
    a claim about a real plant.
    """

    AUTHENTIC = "authentic"
    """An operator's own capture, or a peer-reviewed deposition of one. The bytes came from a
    plant that existed. This does **not** imply labels: an authentic unlabelled corpus is still
    authentic, and still cannot support a detection claim."""

    HARDWARE_IN_THE_LOOP = "hardware-in-the-loop"
    """Real controllers, real instruments, simulated process. The wire and the PLC are real;
    the tank is not. Better than pure simulation for command evidence, worse than a plant for
    physics."""

    SIMULATED = "simulated"
    """A third party's physics simulator. Independent of this repository, which is what makes it
    usable as an evaluation corpus rather than a fixture."""

    SYNTHETIC = "synthetic"
    """This repository generated it. Usable for controlled challenges with exact ground truth and
    for falsifying an instrument. **Never** evidence about a real plant (refusal register R4)."""


class LabelKind(StrEnum):
    """What a corpus's labels actually mark, as read from the files rather than from the paper.

    Ordered weakest to strongest. The middle values exist because the repository has repeatedly
    found datasets whose labels are real but are not attacks (ADR 0040, ADR 0046, ADR 0056).
    """

    NONE = "none"
    """No labels at all. Usable for unsupervised study and for a false-positive ruler only."""

    MECHANICAL_PROPERTY = "mechanical-property"
    """Ground truth is a mathematical or physical property the generator *guarantees*, such as
    "the marginal of every signal is unchanged and the copula is not". This is the strongest
    ground truth that exists, and it is only available on generated data: a real plant cannot
    tell you its own copula changed at 14:03."""

    FAULT = "fault"
    """Equipment or process faults. A detector scored here measures fault detection, which is a
    real and useful capability and is **not** intrusion detection (ADR 0056)."""

    PROCESS_PHASE = "process-phase"
    """Labels mark an operating phase or an attack's process-side effect, not the attacker's
    action. Data4Cyber's 1 Hz `attack_active` column is this kind (ADR 0046)."""

    ATTACK_TOOL = "attack-tool"
    """Labels carry the name of the tool that produced the traffic, with no application-layer
    command content. TU Wien's per-packet labels are this kind (ADR 0040)."""

    ATTACK_WINDOW = "attack-window"
    """The label says an attack was in progress during a window, on a real or realistically
    simulated system. This supports detection-window claims and **not** attribution claims,
    because a window does not say what the attacker did."""

    COMMAND_ACTION = "command-action"
    """The label identifies the control action the attacker issued, with an issuer. This is the
    only kind that can support a command-attribution claim, and no public corpus in this
    repository is confirmed to carry it (refusal R6)."""


class SplitStatus(StrEnum):
    """Whether the corpus has a frozen development/evaluation separation the programme trusts."""

    UNSPLIT = "unsplit"
    DECLARED = "declared"
    """A split is written down and committed before any evaluation number exists."""
    SEALED = "sealed"
    """The evaluation half is held by a party that did not build the detector, so leakage is
    structurally impossible rather than merely forbidden."""
    TAINTED = "tainted"
    """Files were read after the split was declared and before the evaluation ran. The repository
    has one of these on the record (ADR 0461) and does not pretend otherwise."""


class LicenceStatus(StrEnum):
    """The data campaign's licence ladder (``docs/data-campaign/README.md``)."""

    UNVERIFIED = "unverified"
    """Known only from a secondary source. Cannot be acquired."""

    READ_ONCE = "read-once"
    """Read from one surface. Enough to keep evaluating, not enough to acquire."""

    CONFIRMED = "confirmed"
    """Read from two independent surfaces that agree. The acquisition gate."""

    REFUSED = "refused"
    """The licence forbids the use PHOS needs, or no licence text exists."""


class IndustrialDomain(StrEnum):
    """Which industrial environment a corpus comes from.

    Kept as an enum rather than free text so a cross-domain generalisation claim can be *counted*:
    a claim supported by two water corpora is not supported across domains, and the type says so.
    """

    WATER = "water"
    WASTEWATER = "wastewater"
    POWER_GENERATION = "power-generation"
    POWER_DISTRIBUTION = "power-distribution"
    OIL_GAS = "oil-gas"
    CHEMICAL = "chemical"
    PHARMACEUTICAL = "pharmaceutical"
    METALS = "metals"
    CEMENT = "cement"
    PULP_PAPER = "pulp-paper"
    MANUFACTURING = "manufacturing"
    BUILDING_HVAC = "building-hvac"
    REFRIGERATION = "refrigeration"
    TRANSPORT = "transport"
    DISTRICT_HEATING = "district-heating"
    NUCLEAR = "nuclear"
    MINING = "mining"
    SEMICONDUCTOR = "semiconductor"
    WIND = "wind"
    GRID_PV = "grid-pv"


class SamplingRegime(StrEnum):
    """How the readings are spaced, which bounds what temporal claims are available."""

    IRREGULAR = "irregular"
    """Event-driven or historian-native. The only regime in which jitter and dropout are
    observable at all (refusal R11)."""

    SUB_SECOND = "sub-second"
    PER_SECOND = "per-second"
    PER_MINUTE = "per-minute"
    HOURLY = "hourly"
    COARSER = "coarser"
    UNKNOWN = "unknown"


class ClaimCeiling(StrEnum):
    """The strongest claim a corpus may appear in.

    Ordered weakest to strongest; :func:`claim_ceiling` produces these and nothing else sets them.
    """

    UNUSABLE = "unusable"
    """Fails a hard gate: licence refused, split tainted, or a structural defect that makes its
    numbers meaningless. Kept in the registry so it is not silently re-proposed."""

    INSTRUMENT_CHECK = "instrument-check"
    """Can show that an instrument moves and that a pipeline runs. No detection claim at all."""

    FAULT_DIAGNOSIS = "fault-diagnosis"
    """Can support a claim about fault detection, stated as fault detection."""

    BEHAVIOURAL_DIAGNOSIS = "behavioural-diagnosis"
    """Can support a claim that a detector separates a labelled behavioural departure from normal
    operation, with the label kind named beside it."""

    DETECTION_WINDOW = "detection-window"
    """Can support a claim about detecting an attack inside its window at a declared budget."""

    ATTRIBUTION = "attribution"
    """Can support a claim about *which* explanation the evidence favours, with an issuer."""

    FIELD = "field"
    """Can support a claim about a real plant's operation. Requires authentic provenance, a
    sealed split, a licence that permits it, and labels of at least ``ATTACK_WINDOW`` kind."""


#: The ceiling lattice, weakest first. Comparisons use this order and never enum member order.
CLAIM_ORDER: Final[tuple[ClaimCeiling, ...]] = (
    ClaimCeiling.UNUSABLE,
    ClaimCeiling.INSTRUMENT_CHECK,
    ClaimCeiling.FAULT_DIAGNOSIS,
    ClaimCeiling.BEHAVIOURAL_DIAGNOSIS,
    ClaimCeiling.DETECTION_WINDOW,
    ClaimCeiling.ATTRIBUTION,
    ClaimCeiling.FIELD,
)

_LABEL_RANK: Final[Mapping[LabelKind, int]] = {
    LabelKind.NONE: 0,
    LabelKind.MECHANICAL_PROPERTY: 1,
    LabelKind.FAULT: 2,
    LabelKind.PROCESS_PHASE: 2,
    LabelKind.ATTACK_TOOL: 3,
    LabelKind.ATTACK_WINDOW: 4,
    LabelKind.COMMAND_ACTION: 5,
}


def _weakest(*ceilings: ClaimCeiling) -> ClaimCeiling:
    """Return the weakest of ``ceilings`` under :data:`CLAIM_ORDER`.

    The ceiling of a corpus is the minimum over every constraint, because a corpus is only as
    strong as its weakest axis. This is the one function that decides a ceiling, so a corpus
    cannot be promoted by editing any single field.
    """
    return min(ceilings, key=CLAIM_ORDER.index)


def claim_ceiling(
    *,
    provenance: Provenance,
    labels: LabelKind,
    split: SplitStatus,
    licence: LicenceStatus,
    domain: IndustrialDomain | None = None,
) -> ClaimCeiling:
    """Return the strongest claim a corpus with these facts may appear in.

    Every gate is a minimum, so a corpus is limited by whichever axis is weakest. The rules are
    stated here rather than in prose so a test can enumerate them, and so a registry entry that
    looks strong on one axis cannot borrow strength from it.

    Args:
        provenance: Where the bytes came from.
        labels: What the labels actually mark.
        split: Whether development and evaluation data are separated.
        licence: Where the corpus sits on the campaign's licence ladder.
        domain: Unused by the current rules, and accepted so that a future rule which *is*
            domain-sensitive can be added without changing every call site. Named rather than
            anonymous for that reason.

    Returns:
        The ceiling. A refused licence or a tainted split is ``UNUSABLE`` regardless of anything
        else, because a result computed on it cannot be published.
    """
    del domain  # No current rule depends on domain; see the docstring.

    if licence is LicenceStatus.REFUSED or split is SplitStatus.TAINTED:
        return ClaimCeiling.UNUSABLE

    rank = _LABEL_RANK[labels]

    # No labels means no separation to measure. It can still exercise an instrument.
    if rank == 0:
        return ClaimCeiling.INSTRUMENT_CHECK

    # A guaranteed mathematical property supports a behavioural claim on generated data, and only
    # that: it says nothing about a plant. Provenance caps it below a detection-window claim.
    if labels is LabelKind.MECHANICAL_PROPERTY:
        if provenance is Provenance.SYNTHETIC:
            return _weakest(ClaimCeiling.BEHAVIOURAL_DIAGNOSIS)
        return ClaimCeiling.INSTRUMENT_CHECK

    if labels in (LabelKind.FAULT, LabelKind.PROCESS_PHASE):
        return _weakest(ClaimCeiling.FAULT_DIAGNOSIS)

    # From here the labels mark something an attacker did.
    if rank == 3:  # ATTACK_TOOL: traffic shape, no application content.
        return _weakest(ClaimCeiling.BEHAVIOURAL_DIAGNOSIS)

    if rank == 4:  # ATTACK_WINDOW
        ceiling = ClaimCeiling.DETECTION_WINDOW
        # A detection-window claim on a generator is still a claim about the generator. The
        # repository already refuses to quote synthetic detection as field performance (R4), so
        # the ceiling is capped for synthetic provenance even at this label kind.
        if provenance is Provenance.SYNTHETIC:
            ceiling = _weakest(ceiling, ClaimCeiling.BEHAVIOURAL_DIAGNOSIS)
        return ceiling

    # COMMAND_ACTION: the only kind that can support attribution.
    ceiling = ClaimCeiling.ATTRIBUTION
    if provenance is Provenance.SYNTHETIC:
        ceiling = _weakest(ceiling, ClaimCeiling.BEHAVIOURAL_DIAGNOSIS)
    if split is not SplitStatus.SEALED:
        # An attribution claim is the one most easily fitted to its own labels, so it needs the
        # strongest separation the registry can express.
        ceiling = _weakest(ceiling, ClaimCeiling.DETECTION_WINDOW)
    return ceiling


class CorpusEntry(BaseModel):
    """One corpus, its provenance, and what it can support.

    The ceiling is **not** a field. It is computed by :meth:`ceiling` from the facts, so the
    registry cannot contain an entry that claims more than its own provenance allows.

    Attributes:
        name: The corpus name a declaration would use. Unique in the registry.
        title: The corpus's own title, for a human.
        doi: The persistent identifier, where one exists. Stored as the depositor wrote it.
        url: The landing page a reader should open first.
        provenance: Where the bytes came from.
        labels: What the labels mark, as read from the files.
        split: Whether development and evaluation halves are separated.
        licence: The campaign's licence status.
        licence_id: The SPDX id, where the licence is confirmed.
        domains: Which industrial environments. More than one only where a corpus genuinely spans
            them; a single-plant corpus has exactly one.
        sampling: How readings are spaced.
        signals: How many measured quantities, where known. ``None`` is "not read", never zero.
        duration: The captured span in hours, where known.
        read_by_this_repository: Whether a committed record has already scored this corpus. A
            corpus already scored once cannot be scored again (the data rule in `CLAUDE.md`).
        previous_use: The records that used it, or an empty tuple.
        limitations: Known defects that bound the ceiling, in words. Free text is correct here:
            a limitation is a finding, and findings are prose.
        source_note: How the facts were established, so a reader can re-derive them.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str = Field(min_length=1)
    title: str = Field(min_length=1)
    doi: str | None = None
    url: str | None = None

    provenance: Provenance
    labels: LabelKind
    split: SplitStatus
    licence: LicenceStatus
    licence_id: str | None = None

    domains: tuple[IndustrialDomain, ...] = Field(min_length=1, max_length=4)
    sampling: SamplingRegime
    signals: int | None = Field(default=None, ge=1)
    duration_hours: float | None = Field(default=None, gt=0.0)

    read_by_this_repository: bool = False
    previous_use: tuple[str, ...] = ()
    limitations: tuple[str, ...] = ()
    source_note: str = Field(min_length=1)

    @model_validator(mode="after")
    def _check_consistency(self) -> Self:
        """Refuse facts that contradict each other.

        These are the contradictions a registry accumulates when entries are copied between
        documents: a confirmed licence with no SPDX id, an acquired corpus with no identifier, a
        corpus marked as previously used with no record named.
        """
        if self.licence is LicenceStatus.CONFIRMED and not self.licence_id:
            raise ValueError(
                f"{self.name}: licence is CONFIRMED but no licence_id is recorded. Two "
                "independent surfaces that agree produce an SPDX id; a confirmation without one "
                "is a read, not a confirmation (docs/data-campaign/README.md)."
            )
        if self.read_by_this_repository and not self.previous_use:
            raise ValueError(
                f"{self.name}: marked as already scored but names no record. A corpus scored "
                "once cannot be scored again, so the record that spent it has to be citable."
            )
        if self.previous_use and not self.read_by_this_repository:
            raise ValueError(
                f"{self.name}: names previous use but is not marked as scored. These two facts "
                "decide whether the corpus may be opened again and must agree."
            )
        if self.licence is LicenceStatus.REFUSED and self.licence_id:
            raise ValueError(
                f"{self.name}: a refused licence has no SPDX id to record. Use UNVERIFIED when "
                "the licence is merely unknown."
            )
        return self

    def ceiling(self) -> ClaimCeiling:
        """Return the strongest claim this corpus may appear in.

        Derived from the facts, never stored, so two entries with identical facts cannot disagree.
        """
        return claim_ceiling(
            provenance=self.provenance,
            labels=self.labels,
            split=self.split,
            licence=self.licence,
            domain=self.domains[0],
        )

    def may_support(self, needed: ClaimCeiling) -> bool:
        """Return whether this corpus is strong enough for a claim at ``needed``."""
        return CLAIM_ORDER.index(self.ceiling()) >= CLAIM_ORDER.index(needed)

    def refusal_reason(self, needed: ClaimCeiling) -> str:
        """Return the sentence explaining why ``needed`` is above this corpus's ceiling.

        Written so a declaration that names the wrong corpus gets an instruction rather than a
        verdict, which is the difference between a gate an author can satisfy and one they argue
        with.

        Args:
            needed: The ceiling the caller wanted.

        Returns:
            An empty string when the corpus is strong enough, otherwise the reason and what would
            lift it.
        """
        ceiling = self.ceiling()
        if CLAIM_ORDER.index(ceiling) >= CLAIM_ORDER.index(needed):
            return ""
        limiting = self._limits(needed)
        lift = {
            LabelKind.NONE: "labels read from the files, not the paper",
            LabelKind.FAULT: "attack labels; this corpus's labels mark faults (ADR 0056)",
            LabelKind.PROCESS_PHASE: "command-action labels; this corpus marks process phases",
            LabelKind.ATTACK_TOOL: "application-layer content; this corpus has none (ADR 0040)",
            LabelKind.ATTACK_WINDOW: "command-action labels with an issuer (refusal R6)",
        }.get(self.labels, "a stronger label kind")
        return (
            f"`{self.name}` supports at most {ceiling}; {needed} needs {lift}. "
            f"Limiting facts: {', '.join(limiting)}."
        )

    def _limits(self, needed: ClaimCeiling) -> Sequence[str]:
        """Return the facts that hold ``self`` below ``needed``."""
        found: list[str] = []
        if self.licence is not LicenceStatus.CONFIRMED:
            found.append(f"licence is {self.licence}")
        if self.split is SplitStatus.TAINTED:
            found.append("split is tainted")
        if self.provenance is Provenance.SYNTHETIC:
            found.append("provenance is this repository's own generator")
        found.append(f"labels are {self.labels}")
        if CLAIM_ORDER.index(needed) >= CLAIM_ORDER.index(ClaimCeiling.ATTRIBUTION):
            if self.split is not SplitStatus.SEALED:
                found.append(f"split is {self.split}, and attribution needs it sealed")
        return found


class CorpusRegistry(BaseModel):
    """The whole register, with integrity checks over the set of entries.

    Attributes:
        schema_version: Bumped when a field's meaning changes. A reader refuses a version it does
            not know rather than guessing which fields moved.
        programme: The programme that maintains this register.
        created: When it was created.
        entries: Every corpus, in name order.
        notes: Anything a reader needs that does not belong on one entry.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: int = Field(default=1, ge=1)
    programme: str = "AGC-002"
    created: date
    entries: tuple[CorpusEntry, ...]
    notes: str = ""

    @model_validator(mode="after")
    def _check_unique_and_ordered(self) -> Self:
        """Refuse duplicate names and refuse an unordered register.

        An unordered register produces a different digest from the same content in a different
        order, which silently breaks "immutable manifest" (the mission's own requirement).
        """
        names = [entry.name for entry in self.entries]
        duplicates = sorted({name for name in names if names.count(name) > 1})
        if duplicates:
            raise ValueError(f"duplicate corpus name(s): {', '.join(duplicates)}")
        if names != sorted(names):
            raise ValueError(
                "entries must be in name order so the registry digest is stable under edits that "
                "only reorder it"
            )
        return self

    def by_name(self, name: str) -> CorpusEntry:
        """Return the entry called ``name``.

        Raises:
            KeyError: When the registry does not hold it. A caller wanting a soft answer should
                use :meth:`get`.
        """
        for entry in self.entries:
            if entry.name == name:
                return entry
        raise KeyError(
            f"`{name}` is not in the AGC-002 registry. Register it before declaring a run on it: "
            "an unregistered corpus has no ceiling, and a claim whose corpus has no ceiling "
            "cannot be checked."
        )

    def get(self, name: str) -> CorpusEntry | None:
        """Return the entry called ``name``, or ``None``."""
        for entry in self.entries:
            if entry.name == name:
                return entry
        return None

    def capable_of(self, needed: ClaimCeiling) -> tuple[CorpusEntry, ...]:
        """Return every corpus strong enough for a claim at ``needed``, in name order."""
        return tuple(entry for entry in self.entries if entry.may_support(needed))

    def ceiling_counts(self) -> Mapping[ClaimCeiling, int]:
        """Return how many corpora sit at each ceiling. Used by the Stage III report."""
        counts = dict.fromkeys(CLAIM_ORDER, 0)
        for entry in self.entries:
            counts[entry.ceiling()] += 1
        return counts


def registry_digest(registry: CorpusRegistry) -> str:
    """Return the SHA-256 of the registry's canonical JSON.

    This is the "immutable manifest" the mission asks for: a protocol freezes the digest, and any
    edit — including a reordering that preserves content — produces a different one. Keys are
    sorted and the encoding is UTF-8 with no trailing newline so the digest does not depend on a
    writer's formatting.

    Args:
        registry: The register.

    Returns:
        The hex digest.
    """
    payload = registry.model_dump(mode="json")
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def write_registry(registry: CorpusRegistry, path: Path) -> str:
    """Write ``registry`` to ``path`` and return the digest of what was written.

    The file is written with sorted keys and a trailing newline so a diff is readable, and the
    digest is computed over the same canonical form a reader will recompute, so a reader can
    detect a hand-edit.

    Args:
        registry: The register.
        path: Where to write it. Parent directories are created.

    Returns:
        The digest of the registry content (not of the file bytes).
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = registry.model_dump(mode="json")
    text = json.dumps(payload, sort_keys=True, indent=2, ensure_ascii=False)
    path.write_text(text + "\n", encoding="utf-8")
    return registry_digest(registry)


def load_registry(path: Path) -> CorpusRegistry:
    """Read and validate a registry file.

    Args:
        path: The file :func:`write_registry` wrote.

    Returns:
        The register.

    Raises:
        FileNotFoundError: When ``path`` does not exist.
        ValueError: When the file is not a registry this module understands, including a schema
            version from the future. Guessing at an unknown version is how a field quietly
            changes meaning.
    """
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError(f"{path} does not contain a JSON object")
    version = raw.get("schema_version")
    if version != 1:
        raise ValueError(
            f"{path} declares schema_version {version!r}; this reader knows only 1. A newer "
            "version's fields may mean something else and this module will not guess."
        )
    return CorpusRegistry.model_validate(raw)


def entries_from(records: Iterable[Mapping[str, object]]) -> tuple[CorpusEntry, ...]:
    """Build entries from loose mappings, sorted by name.

    Exists so a discovery script can hand over what it scraped without also having to sort, and so
    the sort happens in exactly one place.

    Args:
        records: One mapping per corpus, in any order.

    Returns:
        The entries in name order.
    """
    built = [CorpusEntry.model_validate(record) for record in records]
    return tuple(sorted(built, key=lambda entry: entry.name))


def _utcnow() -> datetime:
    """Return the current UTC time. Kept private so the module has one clock."""
    return datetime.now(tz=None)
