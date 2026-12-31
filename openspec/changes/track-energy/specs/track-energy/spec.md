# Spec Delta

## Purpose

Lets the user record how much energy a track has, judged by ear on the FNCTN scale, so records can be chosen and mixes planned the way they actually decide.

## ADDED Requirements

### Requirement: Rate a track
The user SHALL be able to give any track an energy of 1 to 5 stars, change it, and clear it. Choosing the current rating again SHALL clear it. A rating SHALL be saved straight away, without a separate save.

#### Scenario: Rating
- **WHEN** the user chooses the fourth star on an unrated track
- **THEN** the track shows four stars, and still does after the page is reloaded

#### Scenario: Clearing
- **WHEN** a track has four stars and the user chooses the fourth star again
- **THEN** the track has no rating

#### Scenario: Out of range
- **WHEN** a rating other than 1 to 5 is sent
- **THEN** it is refused and the track's rating is unchanged

### Requirement: Failed ratings are explained
When a rating cannot be saved, the system SHALL say so and SHALL keep showing the rating that is stored.

#### Scenario: Server stopped
- **WHEN** the user rates a track and the server cannot be reached
- **THEN** a message says the rating wasn't saved
- **AND** the stars still show the previous rating

### Requirement: Levels have names
While the user is choosing a rating, the system SHALL show the level's name: 1 Floor-setting, 2 Warm-up groove, 3 Workhorse, 4 Lifting / pre-peak, 5 Peak.

#### Scenario: Pointing at a star
- **WHEN** the user points at or focuses the third star
- **THEN** "Workhorse" is shown

### Requirement: Stars wherever tracks are kept
A rated track SHALL show its stars in the library crate, on record and track pages, and in saved crates, and the user SHALL be able to rate from each. The decks strip and Decks page SHALL NOT show them.

#### Scenario: Rated in one place
- **WHEN** a track is rated in the library and a saved crate holding it is opened
- **THEN** the saved crate shows the same rating

#### Scenario: Same track twice on a page
- **WHEN** a track page shows the track at the top and again in its record's list, and the user rates one
- **THEN** both show the new rating

### Requirement: Rating is never asked for
The system SHALL NOT remind the user to rate tracks, count unrated ones or show progress. An unrated track SHALL show no stars until the user points at, selects or focuses it, except on screens without a pointer.

#### Scenario: Unrated record
- **WHEN** a record with no ratings is at the front of the crate
- **THEN** only its selected track shows empty stars to choose from

### Requirement: Ratings belong to the user
Syncing with Discogs, enriching BPM and key, and editing a track's BPM or key SHALL NOT change its rating.

#### Scenario: Sync after rating
- **WHEN** a track is rated and its record is synced again with a new title for that track
- **THEN** the title changes and the rating does not

### Requirement: Rating keeps your place
Rating a track SHALL NOT change the front record, the selected track or the page's scroll position, even when the new rating no longer fits the filters.

#### Scenario: Rating under a filter
- **WHEN** the crate is filtered to 4 stars and the user changes the front track to 3
- **THEN** the record stays at the front until the filters change
