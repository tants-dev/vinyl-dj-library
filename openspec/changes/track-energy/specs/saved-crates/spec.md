# Spec Delta

## ADDED Requirements

### Requirement: Energy in a crate
Each track in a saved crate SHALL show its energy, and the user SHALL be able to rate it there, both while reading and while editing. Rating a track SHALL NOT change the crate's order, notes or sections.

#### Scenario: Rating while editing
- **WHEN** the user is editing a crate, has typed a note that isn't saved yet, and rates a track
- **THEN** the rating is saved and the typed note is still there

### Requirement: Energy line
A mix SHALL show its tracks' energy as a line in playing order, broken where a track isn't rated. A mix with no ratings, and a set, SHALL show no line. The line SHALL have a text equivalent.

#### Scenario: Mix with a gap
- **WHEN** a five-track mix is rated 2, 3, unrated, 4, 5
- **THEN** the line joins the first two tracks and the last two, with a gap at the third

#### Scenario: One track between gaps
- **WHEN** a rated track has unrated tracks on both sides
- **THEN** it shows as a single point

#### Scenario: Changed to a set
- **WHEN** a mix with ratings is changed to a set
- **THEN** the line goes and the tracks keep their stars

### Requirement: Energy line stays current
The line SHALL update when a track in the mix is rated, moved, added or removed, without reloading the page.

#### Scenario: Moving a track
- **WHEN** the user moves a 5-star track one place earlier while editing
- **THEN** the line shows it in its new place
