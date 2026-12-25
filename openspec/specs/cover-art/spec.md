# cover-art Specification

## Purpose
Keeps record covers on the user's own machine, so the crate shows real sleeves without an internet connection.

## Requirements

### Requirement: Covers saved during sync
A Discogs sync SHALL save a local copy of each record's cover when there is none, or when the cover's address has changed.

#### Scenario: First sync with existing records
- **WHEN** the user syncs and existing records have no local cover
- **THEN** their covers are downloaded

#### Scenario: Cover already saved
- **WHEN** a record's cover is saved and its address has not changed
- **THEN** it is not downloaded again

### Requirement: Cover failures do not stop a sync
A cover that cannot be downloaded SHALL NOT stop the sync or affect the record's other details. It SHALL be tried again on the next sync.

#### Scenario: One download fails
- **WHEN** one cover fails to download during a sync
- **THEN** the sync finishes and every record's details are saved

### Requirement: Covers work offline
Pages SHALL use the local cover when there is one.

#### Scenario: No internet connection
- **WHEN** covers have been saved and the laptop is offline
- **THEN** the crate shows the saved covers

### Requirement: Stand-in sleeve
When a cover is missing or cannot be loaded, the crate SHALL show a plain sleeve with the artist, title and catalogue number.

#### Scenario: Cover cannot be loaded
- **WHEN** a record has no local cover and its online cover cannot be loaded
- **THEN** a plain sleeve with its artist, title and catalogue number is shown
