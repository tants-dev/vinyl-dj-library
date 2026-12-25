# crate-browsing Specification

## Purpose
Lets the user flip through their record collection like a crate, seeing one sleeve at a time with the BPM and key of every track on it.

## Requirements

### Requirement: One record at the front
The library page SHALL show one record at the front of the crate, with its cover, title, artist, label, catalogue number and year. The top edges of the records behind it SHALL be visible, and the front record's place in the crate SHALL be shown.

#### Scenario: Opening the library
- **WHEN** the user opens the library with no filters
- **THEN** the first record in the current sort order is at the front
- **AND** its place is shown, such as "1 of 53"

### Requirement: Track details beside the sleeve
The front record's tracks SHALL be listed beside the sleeve with position, title, BPM and key, without opening another page.

#### Scenario: Record with BPMs
- **WHEN** a record with BPM and key data is at the front
- **THEN** each track shows its BPM and Camelot key

#### Scenario: Track without a BPM
- **WHEN** a track on the front record has no BPM
- **THEN** the track offers an Analyse action for that track

### Requirement: Tracks grouped by side
Tracks SHALL be grouped by record side and ordered by track number within each side. A record with more than eight tracks SHALL show one side at a time.

#### Scenario: Numbers above nine
- **WHEN** a side has tracks A1 to A10
- **THEN** A10 is listed after A9

#### Scenario: Turning over a long record
- **WHEN** a record with 16 tracks over two sides is at the front and the user moves past the last track of side A
- **THEN** side B is shown with its first track selected

#### Scenario: No side letters
- **WHEN** a record's positions have no side letters
- **THEN** all its tracks appear in one list in number order

### Requirement: Flipping between records
The user SHALL be able to move to the previous or next record by keyboard, pointer and trackpad swipe. Flipping SHALL NOT wait for the server.

#### Scenario: Flipping forward
- **WHEN** the user presses the right arrow key
- **THEN** the next record comes to the front with its first track selected

#### Scenario: End of the crate
- **WHEN** the last record is at the front and the user presses the right arrow key
- **THEN** the last record stays at the front

### Requirement: Keyboard control
The crate SHALL support these keys: left and right arrows flip records, up and down arrows select a track, `1` and `2` load the selected track onto that deck, `D` switches the live deck, and `/` moves to search.

#### Scenario: Loading a deck
- **WHEN** a track is selected and the user presses `1`
- **THEN** that track is loaded onto deck 1
- **AND** the page shows that it was loaded

#### Scenario: Typing in a field
- **WHEN** the cursor is in a text field, number field or dropdown and the user presses `1`
- **THEN** no track is loaded

#### Scenario: Finding out the keys
- **WHEN** the user presses `?` or chooses Keys in the navigation
- **THEN** every key and what it does is listed, and none of them act until the list is closed

#### Scenario: Leaving search
- **WHEN** the cursor is in search and the user presses Enter or Escape
- **THEN** the crate responds to its keys again and the search text is kept

### Requirement: Searching narrows the crate
Searching SHALL leave only records where the record or one of its tracks matches the text, across artist, title, label and catalogue number. The crate SHALL update as the user types.

#### Scenario: Matching a track title
- **WHEN** the user searches for the title of one track
- **THEN** the record containing it is at the front with that track selected and highlighted

#### Scenario: No matches
- **WHEN** nothing matches the search and filters
- **THEN** the page says so and offers to clear them

### Requirement: Filtering by BPM
A BPM range SHALL leave only records with at least one track in that range, and SHALL highlight the matching tracks. Other tracks on those records SHALL stay visible.

#### Scenario: Range matches part of a record
- **WHEN** the range is 130 to 145 and a record has tracks at 131 and 120
- **THEN** the record is in the crate with the 131 track highlighted and the 120 track visible but not highlighted

#### Scenario: Range combined with text
- **WHEN** a BPM range and search text are both set
- **THEN** a track is highlighted only if it is in the range and either it or its record matches the text

### Requirement: Filters and sorting
The user SHALL be able to filter by genre, artist and year, sort by recently added, artist or release date, and clear every filter at once. Recently added SHALL be the default order.

#### Scenario: Sorting by artist
- **WHEN** the user sorts by artist
- **THEN** the crate is in artist order with the first record at the front

#### Scenario: Clearing filters
- **WHEN** search text, a BPM range and two genres are set and the user clears the filters
- **THEN** every record is back in the crate and every option is back in the lists

### Requirement: Pick several options
Genre, artist and year SHALL each be a list in which the user can tick any number of options. Ticks in one list SHALL match records with any of them. Separate lists SHALL combine.

#### Scenario: Two genres
- **WHEN** the user ticks House and Techno
- **THEN** the crate holds records that are House, Techno or both

#### Scenario: Genre and year
- **WHEN** the user ticks House and 2023
- **THEN** the crate holds only House records from 2023

#### Scenario: Seeing what is set
- **WHEN** two genres are ticked and the list is closed
- **THEN** the genre control shows that two are chosen

### Requirement: Filters narrow each other
Each list SHALL offer only options that have records under the current search, BPM range and other lists, with the number of records beside each. A list SHALL NOT be narrowed by its own ticks. A ticked option SHALL stay in its list even when it has no records.

#### Scenario: BPM range narrows artists
- **WHEN** the BPM range is 130 to 145
- **THEN** the artist list offers only artists with a track in that range on one of their records

#### Scenario: Adding a second genre
- **WHEN** House is ticked and no other filter is set
- **THEN** the genre list still offers Techno

#### Scenario: Counts are accurate
- **WHEN** an option shows a count of 5 and it becomes the only tick in its list
- **THEN** the crate holds 5 records

### Requirement: Using a pick list
The user SHALL be able to type to find an option, and to move through, tick and close a list by keyboard. The list SHALL stay open while options are ticked. Options already ticked SHALL be listed first when it opens.

#### Scenario: Finding an artist
- **WHEN** the user opens the artist list and types part of a name
- **THEN** only artists containing that text are listed

#### Scenario: Keyboard in a list
- **WHEN** a list is open and the user presses an arrow key or `1`
- **THEN** the crate does not flip and no deck is loaded

#### Scenario: Closing a list
- **WHEN** a list is open and the user presses Escape
- **THEN** the list closes, its ticks are kept and the crate responds to its keys

### Requirement: Keeping your place
The crate SHALL return to the same record, filters and sort order after the user opens another page and comes back.

#### Scenario: Returning from a release page
- **WHEN** the user filters the crate, flips to a record, opens its page and goes back
- **THEN** the same record is at the front with the same filters set
