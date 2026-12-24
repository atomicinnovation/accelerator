import re
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from fractions import Fraction
from pathlib import Path
from typing import Self

from tasks.shared.ci_timing.errors import CiTimingRefusedError

_DECIMAL = re.compile(r"-?[0-9]+(?:\.[0-9]+)?")
_POSITIVE_DECIMAL = re.compile(r"[0-9]+(?:\.[0-9]+)?")


@dataclass(frozen=True, slots=True)
class StrictFileKind:
    described_as: str
    refusal: type[CiTimingRefusedError]


@dataclass(frozen=True, slots=True)
class StrictTable:
    kind: StrictFileKind
    path: Path
    where: str
    fields: Mapping[str, object]

    def within(self, where: str, fields: Mapping[str, object]) -> Self:
        return type(self)(self.kind, self.path, where, fields)

    def refused(self, why: str) -> CiTimingRefusedError:
        return self.kind.refusal(
            f"{self.path} is not {self.kind.described_as}: {self.where} {why}"
        )

    def refuse_unknown(self, known: frozenset[str]) -> None:
        if unknown := self.fields.keys() - known:
            raise self.refused(f"has unknown keys {sorted(unknown)}")

    def value(self, key: str) -> object:
        if key not in self.fields:
            raise self.refused(f"has no {key}")
        return self.fields[key]

    def text(self, key: str) -> str:
        value = self.value(key)
        if not isinstance(value, str):
            raise self.refused(f"gives {key} as {value!r}, not a string")
        return value

    def decimal(self, key: str) -> Fraction:
        value = self.value(key)
        if not isinstance(value, str) or not _DECIMAL.fullmatch(value):
            raise self.refused(
                f"gives {key} as {value!r}, not a decimal string"
            )
        return Fraction(value)

    def positive_decimal(self, key: str) -> Fraction:
        value = self.value(key)
        if (
            not isinstance(value, str)
            or not _POSITIVE_DECIMAL.fullmatch(value)
            or Fraction(value) <= 0
        ):
            raise self.refused(
                f"gives {key} as {value!r}, not a positive decimal string"
            )
        return Fraction(value)

    def member[E: StrEnum](self, kind: type[E], key: str) -> E:
        value = self.text(key)
        try:
            return kind(value)
        except ValueError:
            raise self.refused(
                f"gives {key} as {value!r}, not one of {', '.join(kind)}"
            ) from None

    def table(self, key: str, name: str) -> Self:
        value = self.value(key)
        if not isinstance(value, dict):
            raise self.refused(f"gives {key} as {value!r}, not a table")
        return self.within(f"{self.where}, {name},", value)

    def tables(self, key: str) -> list[Mapping[str, object]]:
        value = self.fields.get(key, [])
        if not isinstance(value, list) or not all(
            isinstance(each, dict) for each in value
        ):
            raise self.refused(f"gives {key} as {value!r}, not tables")
        return value
