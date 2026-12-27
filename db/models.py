from typing import List, Optional

from sqlmodel import Field, Relationship, SQLModel


class Release(SQLModel, table=True):
    """A Discogs release in the user's collection (one piece of vinyl)."""

    id: int = Field(primary_key=True, description="Discogs release id")
    title: str
    artists: str
    label: Optional[str] = None
    catalog_number: Optional[str] = None
    year: Optional[int] = None
    format: Optional[str] = None
    genres: Optional[str] = None
    styles: Optional[str] = None
    cover_image_url: Optional[str] = None
    date_added: Optional[str] = Field(
        default=None,
        description="When the record was added to the Discogs collection (ISO "
        "8601, from the collection listing). Distinct from discogs_synced_at, "
        "which is when this row was last pulled and is near-identical across "
        "the whole collection after a full sync.",
    )
    discogs_synced_at: Optional[str] = None

    tracks: List["Track"] = Relationship(back_populates="release")


class Track(SQLModel, table=True):
    """A single track on a release, e.g. position 'A1'."""

    id: Optional[int] = Field(default=None, primary_key=True)
    release_id: int = Field(foreign_key="release.id")
    position: str
    title: str
    artists: Optional[str] = None
    duration: Optional[str] = None

    release: Optional[Release] = Relationship(back_populates="tracks")
    bpm_key: Optional["BpmKeyData"] = Relationship(back_populates="track")


class BpmKeyData(SQLModel, table=True):
    """BPM/key for a track, with provenance. One row per track."""

    track_id: Optional[int] = Field(
        default=None, foreign_key="track.id", primary_key=True
    )
    bpm: Optional[float] = None
    key: Optional[str] = None
    camelot_key: Optional[str] = None
    bpm_source: Optional[str] = Field(
        default=None,
        description="Provenance of `bpm` alone: "
        "'beatport' | 'getsongbpm' | 'local_analysis' | 'manual'",
    )
    key_source: Optional[str] = Field(
        default=None,
        description="Provenance of `key`/`camelot_key`, tracked separately from "
        "`bpm_source` so a track can carry a manually typed BPM alongside a "
        "synced key (see docs/DECISIONS.md ADR-009).",
    )
    confidence: Optional[float] = None
    matched_at: Optional[str] = None

    track: Optional[Track] = Relationship(back_populates="bpm_key")


class BpmKeyConflict(SQLModel, table=True):
    """A disagreement between a stored manual value and one an automated
    source proposed later.

    Enrichment never overwrites a manual value (ADR-012); when it finds one it
    disagrees with, it parks the proposal here for the user to accept or
    reject on /conflicts instead of silently discarding it.
    """

    id: Optional[int] = Field(default=None, primary_key=True)
    track_id: int = Field(foreign_key="track.id", index=True)
    field: str = Field(description="'bpm' | 'key'")
    existing_value: str
    existing_source: Optional[str] = None
    proposed_value: str
    proposed_source: Optional[str] = None
    detected_at: Optional[str] = None
    status: str = Field(default="open", description="'open' | 'accepted' | 'rejected'")

    track: Optional[Track] = Relationship()


class DeckSlot(SQLModel, table=True):
    """What's currently loaded on deck 1 and deck 2 of the /decks view.

    Server-side rather than browser-local so the decks view can live in its
    own window while tracks are loaded into it from the library window
    (ADR-011). A missing row means an empty deck -- nothing is seeded.
    """

    deck: int = Field(primary_key=True, description="1 or 2")
    track_id: Optional[int] = Field(default=None, foreign_key="track.id")
    loaded_at: Optional[str] = None
    live: bool = Field(
        default=False,
        description="Set on the deck you're matching to. Read it through "
        "live_deck() in api/routes/decks.py: with neither set, deck 1 is live.",
    )

    track: Optional[Track] = Relationship()


class SavedCrate(SQLModel, table=True):
    """A named list of tracks, kept for one mix or to take to a set.

    "Saved" sets it apart from the library's own crate view
    (api/routes/crate.py). On screen it's just a crate.
    """

    id: Optional[int] = Field(default=None, primary_key=True)
    name: str
    kind: str = Field(
        default="mix",
        description="'mix': played in order, with notes between tracks. 'set': "
        "played in any order. A set keeps the order and notes it had as a mix.",
    )
    note: Optional[str] = None
    created_at: str


class SavedCrateSection(SQLModel, table=True):
    """A named part of a saved crate, such as its openers."""

    id: Optional[int] = Field(default=None, primary_key=True)
    crate_id: int = Field(foreign_key="savedcrate.id", index=True)
    name: str
    position: int


class SavedCrateTrack(SQLModel, table=True):
    """A track's place in a saved crate. The key allows each track once."""

    crate_id: int = Field(foreign_key="savedcrate.id", primary_key=True)
    track_id: int = Field(foreign_key="track.id", primary_key=True)
    position: int = Field(
        description="From 1, with no gaps, running on through the sections"
    )
    section_id: Optional[int] = Field(
        default=None,
        foreign_key="savedcratesection.id",
        description="None is no section; those tracks come last",
    )


class SavedCrateNote(SQLModel, table=True):
    """How one track mixes into another, within one crate.

    Belongs to the pair rather than to a place in the list, so it shows only
    while the second track comes straight after the first, and comes back if
    they're put together again (docs/DECISIONS.md ADR-018).
    """

    crate_id: int = Field(foreign_key="savedcrate.id", primary_key=True)
    from_track_id: int = Field(foreign_key="track.id", primary_key=True)
    to_track_id: int = Field(foreign_key="track.id", primary_key=True)
    note: str
