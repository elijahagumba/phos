"""The 52 HAI 23.05 attacks, transcribed from the manual's timetable before scoring.

Printed pages 31-32 of HAI Dataset Technical Details v4.0. A cooling attack is one whose
target controller is P1-CC. Combined attacks list every controller the manual names.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ManualAttack:
    """One row of the manual's attack timetable."""

    attack_id: str
    start: str
    duration_seconds: int
    controller: str

    @property
    def cooling(self) -> bool:
        """True when the manual names P1-CC as a target controller."""
        return "P1-CC" in self.controller.split("+")


ATTACKS: tuple[ManualAttack, ...] = (
    ManualAttack("A101", "2022-08-12 16:25", 237, "P1-PC"),
    ManualAttack("A102", "2022-08-12 17:35", 198, "P1-PC"),
    ManualAttack("A103", "2022-08-12 18:32", 156, "P1-PC"),
    ManualAttack("A104", "2022-08-12 19:21", 164, "P1-PC"),
    ManualAttack("A105", "2022-08-12 20:43", 161, "P1-PC"),
    ManualAttack("A106", "2022-08-12 21:36", 197, "P1-PC"),
    ManualAttack("A107", "2022-08-12 22:47", 604, "P1-PC"),
    ManualAttack("A108", "2022-08-12 23:35", 96, "P1-FC"),
    ManualAttack("A109", "2022-08-13 00:25", 130, "P1-FC"),
    ManualAttack("A110", "2022-08-13 01:34", 55, "P1-FC"),
    ManualAttack("A111", "2022-08-13 02:21", 131, "P1-FC"),
    ManualAttack("A112", "2022-08-13 03:26", 78, "P1-FC"),
    ManualAttack("A113", "2022-08-13 04:43", 133, "P1-FC"),
    ManualAttack("A114", "2022-08-13 05:40", 627, "P1-FC"),
    ManualAttack("A201", "2022-08-17 01:27", 132, "P1-LC"),
    ManualAttack("A202", "2022-08-17 03:37", 131, "P1-LC"),
    ManualAttack("A203", "2022-08-17 04:21", 68, "P1-LC"),
    ManualAttack("A204", "2022-08-17 05:46", 122, "P1-LC"),
    ManualAttack("A205", "2022-08-17 06:21", 85, "P1-LC"),
    ManualAttack("A206", "2022-08-17 08:36", 196, "P1-PC"),
    ManualAttack("A207", "2022-08-17 09:42", 614, "P1-LC"),
    ManualAttack("A208", "2022-08-17 10:36", 133, "P1-LC"),
    ManualAttack("A209", "2022-08-17 11:35", 85, "P1-CC"),
    ManualAttack("A210", "2022-08-17 12:25", 88, "P1-CC"),
    ManualAttack("A211", "2022-08-17 13:47", 204, "P1-CC"),
    ManualAttack("A212", "2022-08-17 14:25", 127, "P1-CC"),
    ManualAttack("A213", "2022-08-17 15:13", 539, "P1-CC"),
    ManualAttack("A214", "2022-08-17 17:34", 61, "P1-TC"),
    ManualAttack("A215", "2022-08-17 18:16", 147, "P1-TC"),
    ManualAttack("A216", "2022-08-17 19:40", 95, "P1-TC"),
    ManualAttack("A217", "2022-08-17 20:12", 505, "P1-TC"),
    ManualAttack("A218", "2022-08-17 22:41", 214, "P1-PC"),
    ManualAttack("A219", "2022-08-17 23:38", 131, "P1-FC"),
    ManualAttack("A220", "2022-08-18 13:48", 131, "P1-LC"),
    ManualAttack("A221", "2022-08-18 14:58", 82, "P1-HC"),
    ManualAttack("A222", "2022-08-18 16:20", 211, "P1-PC"),
    ManualAttack("A223", "2022-08-18 17:38", 79, "P1-CC"),
    ManualAttack("A224", "2022-08-18 18:45", 107, "P1-LC+P2-SC"),
    ManualAttack("A225", "2022-08-18 19:21", 60, "P1-LC+P2-TC"),
    ManualAttack("A226", "2022-08-18 20:32", 118, "P1-PC+P1-FC"),
    ManualAttack("A227", "2022-08-18 21:41", 132, "P1-FC+P1-LC"),
    ManualAttack("A228", "2022-08-18 23:15", 155, "P1-PC+P2-SC"),
    ManualAttack("A229", "2022-08-19 01:23", 115, "P1-TC+P1-PC"),
    ManualAttack("A230", "2022-08-19 02:43", 154, "P1-TC+P1-PC"),
    ManualAttack("A231", "2022-08-19 04:34", 95, "P1-FC+P3-LC"),
    ManualAttack("A232", "2022-08-19 05:14", 153, "P1-TC+P2-SC"),
    ManualAttack("A233", "2022-08-19 06:46", 2051, "P1-LC+P2-TC"),
    ManualAttack("A234", "2022-08-19 08:24", 529, "P1-CC"),
    ManualAttack("A235", "2022-08-19 09:27", 86, "P1-TC"),
    ManualAttack("A236", "2022-08-19 10:34", 119, "P1-TC"),
    ManualAttack("A237", "2022-08-19 14:18", 189, "P1-PC"),
    ManualAttack("A238", "2022-08-19 14:51", 122, "P1-LC"),
)
