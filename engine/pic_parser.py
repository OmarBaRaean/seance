"""PIC parser: read COBOL field declarations and the input record layout.

Supported PIC shapes (anything else: "the spirits are silent"):
    9(n)  S9(n)  9(n)V9(m)  S9(n)V9(m)  X(n)
Repeated-symbol forms are accepted too: 999, 9(3)99, V99, XXX.

Signed fields in an *input* record must say `SIGN IS LEADING SEPARATE`
(so the sign is a visible '+' or '-' character). Embedded "overpunch"
signs are out of scope.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path


class UnsupportedPic(ValueError):
    """The spirits are silent: a PIC shape or layout we don't support."""

    def __init__(self, detail: str):
        super().__init__(f"The spirits are silent: {detail}")


@dataclass(frozen=True)
class Pic:
    kind: str  # "numeric" or "alnum"
    signed: bool = False
    int_digits: int = 0
    dec_digits: int = 0
    length: int = 0  # alnum only

    @property
    def digits(self) -> int:
        return self.int_digits + self.dec_digits

    @property
    def max_unscaled(self) -> int:
        """Largest integer the digits can hold, ignoring the implied point."""
        return 10**self.digits - 1


@dataclass(frozen=True)
class Field:
    name: str
    pic: Pic
    sign_separate: bool = False  # SIGN IS LEADING SEPARATE
    offset: int = 0

    @property
    def width(self) -> int:
        """Characters this field occupies in a record."""
        if self.pic.kind == "alnum":
            return self.pic.length
        return self.pic.digits + (1 if self.sign_separate else 0)


_SYMBOL = re.compile(r"([9XSV])(?:\((\d+)\))?")


def _expand(pic: str) -> str:
    """'S9(3)V99' -> 'S999V99'."""
    pos, out = 0, []
    while pos < len(pic):
        m = _SYMBOL.match(pic, pos)
        if not m:
            raise UnsupportedPic(f"PIC {pic!r} (unexpected {pic[pos]!r})")
        symbol, count = m.group(1), int(m.group(2) or 1)
        if count < 1:
            raise UnsupportedPic(f"PIC {pic!r} (zero-length repeat)")
        out.append(symbol * count)
        pos = m.end()
    return "".join(out)


def parse_pic(text: str) -> Pic:
    """Parse one PIC string such as '9(5)V99', 'S9(3)' or 'X(10)'."""
    raw = text.strip().upper().rstrip(".")
    if not raw:
        raise UnsupportedPic("empty PIC")
    flat = _expand(raw)

    if set(flat) == {"X"}:
        return Pic(kind="alnum", length=len(flat))

    signed = flat.startswith("S")
    body = flat[1:] if signed else flat
    if "S" in body or "X" in body:
        raise UnsupportedPic(f"PIC {text!r} (mixed or misplaced symbols)")
    if body.count("V") > 1:
        raise UnsupportedPic(f"PIC {text!r} (more than one V)")
    int_part, _, dec_part = body.partition("V")
    if set(int_part) - {"9"} or set(dec_part) - {"9"}:
        raise UnsupportedPic(f"PIC {text!r}")
    if not int_part and not dec_part:
        raise UnsupportedPic(f"PIC {text!r} (no digits)")
    if len(int_part) + len(dec_part) > 18:
        raise UnsupportedPic(f"PIC {text!r} (more than 18 digits)")
    return Pic(kind="numeric", signed=signed, int_digits=len(int_part), dec_digits=len(dec_part))


# ---------------------------------------------------------------------------
# Record layout
# ---------------------------------------------------------------------------

_ACCEPT = re.compile(r"\bACCEPT\s+([A-Z0-9-]+)", re.I)
_ENTRY = re.compile(r"^\s*(\d{2})\s+([A-Z0-9-]+)(.*)$", re.I)
_PIC_CLAUSE = re.compile(r"\bPIC(?:TURE)?\s+(?:IS\s+)?(\S+)", re.I)
_UNSUPPORTED_CLAUSES = ("REDEFINES", "OCCURS", "COMP", "BINARY", "PACKED-DECIMAL", "USAGE")


def _code_lines(source: str) -> list[str]:
    """Strip comments and sequence areas; join nothing (entries are one per line)."""
    lines = []
    for line in source.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("*>"):
            continue
        if len(line) > 6 and line[6] in "*/":  # fixed-format comment indicator
            continue
        lines.append(line.split("*>")[0].rstrip())
    return lines


def _data_entries(lines: list[str]) -> list[tuple[int, str, str]]:
    """(level, name, rest-of-entry) for each data entry in the DATA DIVISION.

    Continuation lines (an entry split over lines) are joined until the period.
    """
    entries: list[tuple[int, str, str]] = []
    in_data = False
    pending: list[str] = []
    for line in lines:
        upper = line.upper()
        if "DATA DIVISION" in upper:
            in_data = True
            continue
        if "PROCEDURE DIVISION" in upper:
            break
        if not in_data or upper.strip().endswith("SECTION."):
            continue
        pending.append(line.strip())
        if line.rstrip().endswith("."):
            m = _ENTRY.match(" ".join(pending))
            pending = []
            if m:
                entries.append((int(m.group(1)), m.group(2).upper(), m.group(3)))
    return entries


def input_record_name(source: str) -> str:
    """Name of the data item the program ACCEPTs (its one input record)."""
    names = {m.group(1).upper() for m in _ACCEPT.finditer("\n".join(_code_lines(source)))}
    if not names:
        raise UnsupportedPic("program has no ACCEPT, so there is nothing to feed the ghost")
    if len(names) > 1:
        raise UnsupportedPic(f"program ACCEPTs several items {sorted(names)}; only one input record is supported")
    return names.pop()


def parse_record(source: str, record_name: str | None = None) -> list[Field]:
    """Elementary fields of the input record, in order, with offsets.

    `record_name` defaults to the item named in the program's ACCEPT.
    The record may be a group (01 with 05 children) or a single elementary item.
    """
    target = (record_name or input_record_name(source)).upper()
    entries = _data_entries(_code_lines(source))

    start = next((i for i, (_, name, _) in enumerate(entries) if name == target), None)
    if start is None:
        raise UnsupportedPic(f"no data item named {target}")
    top_level = entries[start][0]

    group = [entries[start]]
    for entry in entries[start + 1 :]:
        if entry[0] <= top_level:
            break
        group.append(entry)

    fields: list[Field] = []
    offset = 0
    for level, name, rest in group:
        upper = rest.upper()
        for clause in _UNSUPPORTED_CLAUSES:
            if re.search(rf"\b{clause}\b", upper):
                raise UnsupportedPic(f"{name} uses {clause}, which is out of scope")
        m = _PIC_CLAUSE.search(rest)
        if not m:
            continue  # group item
        pic = parse_pic(m.group(1))
        sign_separate = bool(re.search(r"\bSIGN\s+(?:IS\s+)?LEADING\s+SEPARATE\b", upper))
        if pic.kind == "numeric" and pic.signed and not sign_separate:
            raise UnsupportedPic(f"{name} is signed; input fields need SIGN IS LEADING SEPARATE")
        if re.search(r"\bSIGN\b", upper) and not sign_separate:
            raise UnsupportedPic(f"{name}: only SIGN IS LEADING SEPARATE is supported")
        field = Field(name=name if name != "FILLER" else f"FILLER@{offset}", pic=pic,
                      sign_separate=sign_separate, offset=offset)
        fields.append(field)
        offset += field.width

    if not fields:
        raise UnsupportedPic(f"{target} has no fields with a PIC")
    return fields


def parse_program(path: str | Path) -> list[Field]:
    """Convenience: input record layout of a .cbl file."""
    return parse_record(Path(path).read_text(encoding="utf-8"))
