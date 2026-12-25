"""The live demo runs the frozen detector, says how it really ended, and stays on this machine."""

import http.client
import json
from collections.abc import Iterator

import numpy
import pytest

from phos.atlas.consistency import feature_scores
from phos.demo.live import BAR, PATIENCE, SETTLE, LivePlant
from phos.demo.server import Screen, start


def play(plant: LivePlant) -> str:
    for _ in range(PATIENCE + SETTLE + 2):
        plant.tick()
        if plant.attempt.outcome:
            break
    return plant.attempt.outcome


def index(plant: LivePlant, key: str) -> int:
    return [signal.key for signal in plant.signals].index(key)


@pytest.fixture
def plant() -> LivePlant:
    return LivePlant(seed=5)


def test_a_changed_gauge_is_found_and_named(plant: LivePlant) -> None:
    exhaust = index(plant, "exhaust_temp_c")
    plant.change(exhaust)
    assert play(plant) == "found"
    assert plant.attempt.named == exhaust
    assert plant.tally == {"found": 1, "wrong": 0, "missed": 0}


def test_a_gauge_atlas_cannot_check_is_counted_as_a_miss(plant: LivePlant) -> None:
    plant.change(index(plant, "turbine_speed_rpm"))
    assert play(plant) == "missed"
    assert plant.tally["missed"] == 1


def test_a_real_failure_is_never_shown_as_a_catch(plant: LivePlant) -> None:
    plant.fail()
    assert play(plant) in {"blamed", "quiet"}
    row = plant.tick()
    assert row.says == row.real
    assert plant.tally == {"found": 0, "wrong": 0, "missed": 0}


def test_only_the_changed_gauge_differs_from_the_truth(plant: LivePlant) -> None:
    plant.change(0)
    row = plant.tick()
    assert row.says[0] != row.real[0]
    assert row.says[1:] == row.real[1:]


def test_the_alarm_is_the_frozen_detectors_own_score(plant: LivePlant) -> None:
    plant.change(index(plant, "exhaust_temp_c"))
    while plant.attempt.alarm_age is None:
        plant.tick()
    scores = feature_scores(plant.model, numpy.array(plant._says))[-1]
    assert float(scores.max()) > BAR


def test_putting_it_back_undoes_the_change(plant: LivePlant) -> None:
    before = [list(row) for row in plant._says]
    plant.change(3)
    play(plant)
    plant.restore()
    assert plant._says == before
    assert plant.attempt.kind == "none"


def test_an_unknown_gauge_is_refused(plant: LivePlant) -> None:
    with pytest.raises(ValueError):
        plant.change(99)


@pytest.fixture
def port(plant: LivePlant) -> Iterator[int]:
    server = start(Screen(plant))
    yield server.server_port
    server.shutdown()
    server.server_close()


def ask(port: int, method: str, path: str, body: str = "", **headers: str) -> tuple[int, bytes]:
    link = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    named = {name.replace("_", "-"): value for name, value in headers.items()}
    link.request(method, path, body or None, named)
    answer = link.getresponse()
    return answer.status, answer.read()


def test_the_page_and_its_state_are_served(port: int) -> None:
    assert ask(port, "GET", "/")[0] == 200
    assert ask(port, "GET", "/screen.js")[0] == 200
    state = json.loads(ask(port, "GET", "/state?epoch=-1&since=-1")[1])
    assert state["fresh"] and state["rows"] and state["kind"] == "none"
    assert len(json.loads(ask(port, "GET", "/gauges")[1])) == 16


def test_a_press_reaches_the_plant(port: int) -> None:
    body = json.dumps({"do": "change", "gauge": 2})
    assert ask(port, "POST", "/act", body, Content_Type="application/json")[0] == 200
    state = json.loads(ask(port, "GET", "/state?epoch=0&since=0")[1])
    assert (state["kind"], state["gauge"]) == ("lie", 2)


def test_nothing_else_is_served_and_no_other_site_may_ask(port: int) -> None:
    assert ask(port, "GET", "/../cli.py")[0] == 404
    assert ask(port, "GET", "/state")[0] == 400
    assert ask(port, "GET", "/", Host="example.com")[0] == 403
    assert ask(port, "POST", "/act", '{"do": "fail"}', Content_Type="text/plain")[0] == 403
    assert ask(port, "POST", "/act", '{"do": "x"}', Content_Type="application/json")[0] == 400
