"""
Раскладка занятий дня на шкале времени.

Позиции считаются в минутах от начала шкалы, а в пиксели их переводит CSS
(переменная --ppm, пикселей на минуту). Пересекающиеся по времени занятия
раскладываются по колонкам, чтобы блоки не накладывались друг на друга.
"""

import datetime as dt
from dataclasses import dataclass

from .services import Occurrence

DEFAULT_START_HOUR = 8
DEFAULT_END_HOUR = 18
MIN_BLOCK_MINUTES = 20


def minutes_of(t: dt.time) -> int:
    return t.hour * 60 + t.minute


@dataclass
class Block:
    occ: Occurrence
    top: int      # минут от начала шкалы
    height: int   # длительность в минутах
    column: int = 0
    columns: int = 1
    color: int = 0

    @property
    def left_pct(self) -> float:
        return round(100 * self.column / self.columns, 3)

    @property
    def width_pct(self) -> float:
        return round(100 / self.columns, 3)


def hour_range(occurrences: list[Occurrence]) -> tuple[int, int]:
    """Границы шкалы в часах: не уже 8–18 и с запасом под все занятия дня."""
    start = min([DEFAULT_START_HOUR] +
                [o.start_time.hour for o in occurrences])
    end = max(
        [DEFAULT_END_HOUR]
        + [o.end_time.hour + (1 if o.end_time.minute else 0)
           for o in occurrences]
    )
    return start, end


def layout_day(occurrences: list[Occurrence], start_hour: int) -> list[Block]:
    origin = start_hour * 60
    blocks = [
        Block(
            occ=o,
            top=minutes_of(o.start_time) - origin,
            height=max(minutes_of(o.end_time) -
                       minutes_of(o.start_time), MIN_BLOCK_MINUTES),
        )
        for o in sorted(occurrences, key=lambda o: (o.start_time, o.end_time))
    ]

    # 1. Делим занятия на группы, которые пересекаются между собой по времени.
    clusters: list[list[Block]] = []
    current: list[Block] = []
    current_end = -1
    for block in blocks:
        if current and block.top >= current_end:
            clusters.append(current)
            current, current_end = [], -1
        current.append(block)
        current_end = max(current_end, block.top + block.height)
    if current:
        clusters.append(current)

    # 2. Внутри группы ставим каждое занятие в первую свободную колонку.
    for cluster in clusters:
        column_ends: list[int] = []
        for block in cluster:
            for index, end in enumerate(column_ends):
                if block.top >= end:
                    block.column = index
                    column_ends[index] = block.top + block.height
                    break
            else:
                block.column = len(column_ends)
                column_ends.append(block.top + block.height)
        for block in cluster:
            block.columns = len(column_ends)

    return blocks
