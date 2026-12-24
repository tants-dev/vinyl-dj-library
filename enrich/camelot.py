"""Musical key parsing and Camelot wheel notation, for harmonic mixing.

See docs/ARCHITECTURE_TARGET.md "Data model" — camelot_key is derived and
stored alongside the standard key so search results don't need a lookup join.

`parse_key` is deliberately forgiving about input format. Typing a key
mid-set is a two-second job at best, and the original exact-match lookup
silently dropped anything that wasn't spelled precisely "Bb minor" — which in
practice meant 19 of the first 44 manual entries stored an unconverted Camelot
code in the `key` column (see docs/DECISIONS.md ADR-009). Whatever notation
goes in, one canonical spelling comes out.
"""

import re
from typing import Optional, Tuple

# Camelot wheel: maps "<root> <major|minor>" -> Camelot code. The spellings
# here are canonical — everything `parse_key` returns is one of these 24.
# Note the spelling of a root depends on its mode (3B is "Db major" but 12A is
# "C# minor"), which is why normalisation goes via pitch class rather than by
# rewriting accidentals.
_CAMELOT_MAP = {
    "B major": "1B", "G# minor": "1A",
    "F# major": "2B", "D# minor": "2A",
    "Db major": "3B", "Bb minor": "3A",
    "Ab major": "4B", "F minor": "4A",
    "Eb major": "5B", "C minor": "5A",
    "Bb major": "6B", "G minor": "6A",
    "F major": "7B", "D minor": "7A",
    "C major": "8B", "A minor": "8A",
    "G major": "9B", "E minor": "9A",
    "D major": "10B", "B minor": "10A",
    "A major": "11B", "F# minor": "11A",
    "E major": "12B", "C# minor": "12A",
}

_CAMELOT_TO_KEY = {code: key for key, code in _CAMELOT_MAP.items()}

# Semitones above C for each natural note.
_NATURAL_PITCH_CLASSES = {"c": 0, "d": 2, "e": 4, "f": 5, "g": 7, "a": 9, "b": 11}

_MINOR_WORDS = {"m", "min", "mi", "minor", "aeolian"}
_MAJOR_WORDS = {"", "maj", "ma", "major", "ionian"}

_CAMELOT_PATTERN = re.compile(r"^(\d{1,2})\s*([ab])$")
_KEY_PATTERN = re.compile(r"^([a-g])\s*([#b]?)\s*(.*)$")


def _pitch_class(letter: str, accidental: str) -> int:
    pc = _NATURAL_PITCH_CLASSES[letter]
    if accidental == "#":
        pc += 1
    elif accidental == "b":
        pc -= 1
    return pc % 12


def _build_canonical_lookup() -> dict:
    """(pitch class, mode) -> canonical key name, derived from _CAMELOT_MAP so
    the two can't drift apart."""
    lookup = {}
    for key in _CAMELOT_MAP:
        root, mode = key.rsplit(" ", 1)
        letter = root[0].lower()
        accidental = root[1:].lower()
        lookup[(_pitch_class(letter, accidental), mode)] = key
    return lookup


_CANONICAL = _build_canonical_lookup()


def _key_options() -> list:
    """The 24 keys as (label, camelot code) pairs, ordered around the wheel.

    Labels carry both notations ("3A - Bb minor") because the UI displays
    Camelot but records are labelled with standard keys.
    """
    return [
        (f"{code} - {key}", code)
        for code, key in sorted(
            _CAMELOT_TO_KEY.items(), key=lambda pair: (int(pair[0][:-1]), pair[0][-1])
        )
    ]


KEY_OPTIONS = _key_options()


def parse_key(raw: Optional[str]) -> Tuple[Optional[str], Optional[str]]:
    """Parse a key written in any common notation.

    Returns ``(canonical_key, camelot_key)``, or ``(None, None)`` if the input
    can't be understood. Accepts, among others::

        "Bb minor"  "B flat minor"  "b-flat min"  "Bbm"  "A#m"
        "F#maj"     "am"            "A"           "3A"   "11a"

    A bare root with no mode is read as major, per convention. A trailing "m"
    is read as minor regardless of case — "Am" for A minor is far more common
    in practice than "AM" for A major.
    """
    if not raw:
        return None, None

    text = " ".join(str(raw).split()).lower()
    if not text:
        return None, None

    # Camelot codes typed straight into the key field — the notation this app
    # displays, so it's the one users reach for.
    camelot_match = _CAMELOT_PATTERN.match(text)
    if camelot_match:
        code = f"{int(camelot_match.group(1))}{camelot_match.group(2).upper()}"
        key = _CAMELOT_TO_KEY.get(code)
        return (key, code) if key else (None, None)

    # Spelled-out and unicode accidentals -> "#"/"b", so "b flat minor" and
    # "A♯m" both reduce to the shorthand form parsed below.
    text = text.replace("♭", "b").replace("♯", "#")
    text = re.sub(r"\s*-?\s*flats?\b", "b", text)
    text = re.sub(r"\s*-?\s*sharps?\b", "#", text)

    key_match = _KEY_PATTERN.match(text)
    if not key_match:
        return None, None

    letter, accidental, rest = key_match.groups()
    mode_word = re.sub(r"[^a-z]", "", rest)
    if mode_word in _MINOR_WORDS:
        mode = "minor"
    elif mode_word in _MAJOR_WORDS:
        mode = "major"
    else:
        return None, None

    key = _CANONICAL.get((_pitch_class(letter, accidental), mode))
    if not key:
        return None, None
    return key, _CAMELOT_MAP[key]


def to_camelot(key: Optional[str]) -> Optional[str]:
    """The Camelot code for a key written in any notation `parse_key` accepts."""
    return parse_key(key)[1]
