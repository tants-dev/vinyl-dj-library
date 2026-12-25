# deck-strip Specification

## Purpose
Keeps both decks in view while the user looks for the next record, and shows how far each track is from the one that is playing.

## Requirements

### Requirement: Decks visible from the crate
The library page SHALL show a strip with the title, BPM and key of the track on each deck, and the BPM difference between them.

#### Scenario: Both decks loaded
- **WHEN** deck 1 holds a 137 BPM track and deck 2 holds a 136 BPM track
- **THEN** the strip shows both tracks and a difference of 1.0

#### Scenario: Empty deck
- **WHEN** a deck has nothing loaded
- **THEN** the strip shows that deck as empty and shows no BPM difference

### Requirement: Strip stays up to date
The strip SHALL reflect a deck change made in any window within three seconds. An update SHALL NOT change the front record, the selected track or the cursor position.

#### Scenario: Loading from another window
- **WHEN** a track is loaded onto deck 2 in another window
- **THEN** the strip shows it within three seconds and the crate keeps its place

### Requirement: Live deck
Exactly one deck SHALL be marked as live, on both the strip and the Decks page. Deck 1 SHALL be live until the user changes it. The choice SHALL persist across restarts.

#### Scenario: Switching the live deck
- **WHEN** deck 1 is live and the user switches the live deck
- **THEN** deck 2 is marked as live and deck 1 is not

#### Scenario: Swapping decks
- **WHEN** deck 1 is live and the user swaps the decks
- **THEN** the record that was on deck 1 is on deck 2 and deck 2 is live

### Requirement: Pitch to match the live deck
Each track with a BPM SHALL show the pitch change it needs to match the live deck, as a signed percentage to one decimal place. Tracks needing more than 8% either way SHALL be dimmed but still readable and loadable.

#### Scenario: Track slower than the live deck
- **WHEN** the live deck is at 137 BPM and a track is at 131 BPM
- **THEN** the track shows +4.6%

#### Scenario: Out of reach
- **WHEN** the live deck is at 137 BPM and a track is at 120 BPM
- **THEN** the track shows +14.2% and is dimmed

#### Scenario: No live BPM
- **WHEN** the live deck is empty or its track has no BPM
- **THEN** no pitch figures are shown and no tracks are dimmed

### Requirement: Pitch for the other deck
The strip SHALL show, beside the BPM of the deck that is not live, the pitch change it needs to match the live deck. It SHALL be dimmed beyond 8% either way. The live deck SHALL show no pitch figure.

#### Scenario: Next record loaded
- **WHEN** deck 1 is live at 137 BPM and deck 2 holds a 131 BPM track
- **THEN** deck 2 shows +4.6% and deck 1 shows no pitch figure

#### Scenario: Switching the live deck moves the figure
- **WHEN** deck 2 becomes live in that example
- **THEN** deck 1 shows -4.4% and deck 2 shows no pitch figure

#### Scenario: Missing BPM on either deck
- **WHEN** either deck is empty or its track has no BPM
- **THEN** the strip shows no pitch figure

### Requirement: Pitch figures stay current
Pitch figures on the tracks and the strip SHALL update when the live deck, or the track on either deck, changes.

#### Scenario: Live deck changes
- **WHEN** the live deck or its track changes
- **THEN** the pitch figures on the tracks and the strip update without the page reloading
