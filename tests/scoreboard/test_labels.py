"""Labels name normal, fault and tampering, and a kept alert catches the event it lands in."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from phos.scoreboard import NOT_AVAILABLE, EventKind, catch_counts, label_run


def _at(minute: int) -> datetime:
    return datetime(2026, 12, 15, 0, minute, tzinfo=UTC)


def test_every_event_is_labelled_with_a_start_and_an_end() -> None:
    labelled = label_run(
        normal=[(_at(0), _at(5), ("flow",))],
        faults=[(_at(10), _at(20), ("level",))],
        tampering=(_at(30), _at(40), ("level", "flow")),
    )
    assert [event.kind for event in labelled] == [
        EventKind.NORMAL,
        EventKind.FAULT,
        EventKind.TAMPERING,
    ]
    for event in labelled:
        assert event.end >= event.start
        assert event.signals


def test_an_alert_inside_an_event_catches_that_class_only() -> None:
    labelled = label_run(
        normal=[(_at(0), _at(5), ("flow",))],
        faults=[(_at(10), _at(20), ("level",))],
        tampering=(_at(30), _at(40), ("flow",)),
    )
    counts = catch_counts(labelled, [_at(12), _at(0)])
    assert counts["fault"] == {"caught": 1, "of": 1}
    assert counts["normal"] == {"caught": 1, "of": 1}
    assert counts["tampering"] == {"caught": 0, "of": 1}


def test_an_alert_on_the_boundary_counts() -> None:
    labelled = label_run(
        normal=[],
        faults=[(_at(10), _at(20), ("level",))],
        tampering=None,
    )
    assert catch_counts(labelled, [_at(20)])["fault"]["caught"] == 1
    assert catch_counts(labelled, [_at(21)])["fault"]["caught"] == 0


def test_three_way_accuracy_is_the_words_not_available() -> None:
    """The arms do not decide fault from tampering, so the field is not a number."""
    assert NOT_AVAILABLE == "not available"
    assert not isinstance(NOT_AVAILABLE, int | float)


def test_a_zero_length_label_is_an_instant() -> None:
    instant = _at(4)
    labelled = label_run(normal=[(instant, instant, ())], faults=[], tampering=None)
    assert labelled[0].contains(instant)
    assert not labelled[0].contains(instant + timedelta(seconds=1))
