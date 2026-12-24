import pytest

from enrich.camelot import _CAMELOT_MAP, _CAMELOT_TO_KEY, KEY_OPTIONS, parse_key, to_camelot


def test_known_keys():
    assert to_camelot("C major") == "8B"
    assert to_camelot("A minor") == "8A"
    assert to_camelot("G major") == "9B"
    assert to_camelot("E minor") == "9A"


@pytest.mark.parametrize("key, code", list(_CAMELOT_MAP.items()))
def test_every_mapped_key_round_trips(key, code):
    assert to_camelot(key) == code


def test_strips_whitespace():
    assert to_camelot(" C major ") == "8B"


def test_unknown_key_returns_none():
    assert to_camelot("not a real key") is None


def test_none_input_returns_none():
    assert to_camelot(None) is None


def test_camelot_wheel_is_complete():
    # 12 major + 12 minor keys, each a distinct Camelot code.
    assert len(_CAMELOT_MAP) == 24
    assert len(set(_CAMELOT_MAP.values())) == 24


# --- parse_key: forgiving input, canonical output -------------------------
#
# Everything below exists because manual entry at the decks produced 19 rows
# holding an unconverted Camelot code in the `key` column (ADR-009). The
# parser has to accept whatever notation is to hand and normalise it.


@pytest.mark.parametrize(
    "written, expected",
    [
        # Spelled-out accidentals — the notation that prompted this.
        ("B flat minor", "3A"),
        ("b-flat min", "3A"),
        ("A sharp minor", "3A"),
        # Shorthand.
        ("Bbm", "3A"),
        ("A#m", "3A"),
        ("F#maj", "2B"),
        ("Gmaj", "9B"),
        ("am", "8A"),
        # Bare root reads as major, per convention.
        ("A", "11B"),
        ("C", "8B"),
        # Unicode accidentals.
        ("G♭ major", "2B"),
        ("A♯m", "3A"),
        # Case and spacing.
        ("  bb  MINOR ", "3A"),
        ("a aeolian", "8A"),
    ],
)
def test_parse_key_accepts_common_notations(written, expected):
    key, camelot = parse_key(written)
    assert camelot == expected
    assert key == _CAMELOT_TO_KEY[expected]


@pytest.mark.parametrize("code", list(_CAMELOT_MAP.values()))
def test_parse_key_accepts_camelot_codes(code):
    """The app displays Camelot, so it's what gets typed back in."""
    key, camelot = parse_key(code)
    assert camelot == code
    assert key == _CAMELOT_TO_KEY[code]


def test_parse_key_accepts_lowercase_camelot():
    assert parse_key("11a") == ("F# minor", "11A")


@pytest.mark.parametrize(
    "written, canonical",
    [
        ("Eb minor", "D# minor"),
        ("A# minor", "Bb minor"),
        ("Gb major", "F# major"),
        ("C# major", "Db major"),
    ],
)
def test_parse_key_normalises_enharmonic_spellings(written, canonical):
    """_CAMELOT_MAP mixes sharp and flat spellings, so equivalent keys have to
    collapse onto the one spelling it uses."""
    assert parse_key(written)[0] == canonical
    assert parse_key(written)[1] == _CAMELOT_MAP[canonical]


@pytest.mark.parametrize("junk", ["", None, "banana", "H minor", "13A", "8Z", "  "])
def test_parse_key_rejects_unparseable_input(junk):
    assert parse_key(junk) == (None, None)


def test_parse_key_output_is_stable_under_reparsing():
    """Canonical output must parse back to itself — the migration re-runs this
    over every stored key on each startup."""
    for key in _CAMELOT_MAP:
        assert parse_key(parse_key(key)[0]) == (key, _CAMELOT_MAP[key])


def test_key_options_cover_the_wheel_in_order():
    codes = [code for _, code in KEY_OPTIONS]
    assert len(KEY_OPTIONS) == 24
    assert set(codes) == set(_CAMELOT_MAP.values())
    assert codes[:3] == ["1A", "1B", "2A"]
    assert codes[-1] == "12B"
    # Each label carries both notations, since records are labelled one way
    # and the app displays the other.
    label = dict((code, label) for label, code in KEY_OPTIONS)["3A"]
    assert "3A" in label and "Bb minor" in label
