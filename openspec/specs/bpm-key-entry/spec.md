# bpm-key-entry Specification

## Purpose
Covers how a track's BPM and key are shown, corrected and saved, so values worked out by ear are never lost or hidden.

## Requirements

### Requirement: BPM and key shown independently
Wherever a track is listed, the system SHALL show whichever of BPM and key is known, and SHALL mark only the missing one as missing.

#### Scenario: Key without BPM
- **WHEN** a track has key 8A and no BPM
- **THEN** search results and the crate show 8A and mark only the BPM as missing

### Requirement: Editing on request
BPM and key SHALL be shown as plain values until the user chooses to edit a track. The user SHALL be able to edit from the crate and from the release page, and to cancel without saving.

#### Scenario: Reading a release page
- **WHEN** the user opens a release page
- **THEN** its tracks show their values with no edit fields open

#### Scenario: Cancelling an edit
- **WHEN** the user opens a track's edit fields, changes the BPM and cancels
- **THEN** the original value is shown and nothing is saved

### Requirement: Saving from the crate keeps your place
Saving a BPM or key in the crate SHALL update that track without changing the front record.

#### Scenario: Saving a BPM
- **WHEN** the user saves a BPM for a track in the crate
- **THEN** the new BPM and its pitch figure are shown and the same record is at the front

### Requirement: Corrected key is saved
When saving after a clip analysis, the system SHALL store the key shown in the key field, including any correction the user made.

#### Scenario: Correcting a detected key
- **WHEN** a clip is analysed as 8A and the user changes the key to 9A before saving
- **THEN** 9A is stored

#### Scenario: Accepting a detected key
- **WHEN** a clip is analysed as 8A and the user saves without changing it
- **THEN** 8A is stored

### Requirement: Failed saves are explained
When a BPM or key cannot be saved, the system SHALL say why beside the fields and SHALL keep what the user entered.

#### Scenario: Both fields blank
- **WHEN** the user saves with no BPM and no key
- **THEN** a message beside the fields asks for at least one of them

#### Scenario: Server not running
- **WHEN** the user saves and the server cannot be reached
- **THEN** a message says the value was not saved and the entered values remain

### Requirement: Source of each value
The system SHALL show where a BPM or key came from on the release page and in the crate's edit view, using quiet text that does not compete with the value.

#### Scenario: Value entered by hand
- **WHEN** a track with a hand-entered BPM is shown on its release page
- **THEN** the BPM is marked as entered by hand

#### Scenario: Detected key corrected by hand
- **WHEN** a clip is analysed, the user changes the key but not the BPM, and saves
- **THEN** the key is marked as entered by hand and the BPM as analysed
