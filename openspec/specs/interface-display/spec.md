# interface-display Specification

## Purpose
Sets what every page must do to stay readable in a dim room from a step or two away, and consistent from one page to the next.

## Requirements

### Requirement: Readable in a dim room
Every page SHALL use a dark background. Text SHALL have a contrast ratio of at least 4.5:1 against its background, including hints and dimmed tracks.

#### Scenario: Dimmed track
- **WHEN** a track is dimmed because it is out of reach
- **THEN** its text still has a contrast ratio of at least 4.5:1

### Requirement: BPM leads
On the crate, BPM SHALL be the largest text in each track row, at 28px or more, and BPM and key SHALL each line up in their own column.

#### Scenario: Scanning a tracklist
- **WHEN** a record with several BPMs is at the front
- **THEN** the BPMs line up in one column and are the largest text in their rows

### Requirement: Accent colour has one meaning
The accent colour SHALL be used only for the live deck, the current selection and the current page.

#### Scenario: Ordinary buttons
- **WHEN** a page shows a button that is not selected
- **THEN** the button does not use the accent colour

### Requirement: Navigation shows where you are
Every page SHALL show links to Home, Library, Decks and Analyse, with the current page marked.

#### Scenario: On the Decks page
- **WHEN** the user opens Decks
- **THEN** Decks is marked as the current page

### Requirement: Occasional actions kept out of the way
Sync, Enrich, Quit and the time of the last sync SHALL be available from a menu, not shown permanently. Progress and results of a sync or enrichment SHALL be visible after the menu closes.

#### Scenario: Starting a sync
- **WHEN** the user starts a sync from the menu
- **THEN** the page shows that it is running, and then its result

#### Scenario: Values in dispute
- **WHEN** there are open BPM or key conflicts
- **THEN** the library page shows how many, with a link to review them

### Requirement: Fits a laptop screen
On a 1280x720 window, the crate SHALL show the search, front sleeve, decks strip and at least eight tracks without scrolling the page.

#### Scenario: Small laptop window
- **WHEN** a record with eight tracks is at the front in a 1280x720 window
- **THEN** all eight tracks and the decks strip are visible without scrolling

### Requirement: Visible focus and reduced motion
Every control SHALL show a visible focus indicator when reached by keyboard. When the system asks for reduced motion, records SHALL change without animation.

#### Scenario: Reduced motion
- **WHEN** reduced motion is turned on and the user flips to the next record
- **THEN** the next record appears without a slide
