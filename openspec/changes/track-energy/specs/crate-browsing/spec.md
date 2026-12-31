# Spec Delta

## MODIFIED Requirements

### Requirement: Keyboard control
The crate SHALL support these keys: left and right arrows flip records, up and down arrows select a track, `1` and `2` load the selected track onto that deck, `D` switches the live deck, `E` followed by a number from 1 to 5 rates the selected track's energy, and `/` moves to search.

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

#### Scenario: Rating by keyboard
- **WHEN** a track is selected and the user presses `E` then `2`
- **THEN** the track is rated 2 and no deck is loaded

#### Scenario: Waiting for a rating
- **WHEN** the user presses `E`
- **THEN** the row shows that it is waiting for a rating, with the level names

#### Scenario: Changing your mind
- **WHEN** the user presses `E` then Escape, then `1`
- **THEN** the rating is unchanged and the track is loaded onto deck 1

#### Scenario: Another key while waiting
- **WHEN** the user presses `E` then the right arrow
- **THEN** the rating is unchanged and the next record comes to the front

### Requirement: Filters and sorting
The user SHALL be able to filter by genre, artist, year and energy, sort by recently added, artist or release date, and clear every filter at once. Recently added SHALL be the default order.

#### Scenario: Sorting by artist
- **WHEN** the user sorts by artist
- **THEN** the crate is in artist order with the first record at the front

#### Scenario: Clearing filters
- **WHEN** search text, a BPM range and two genres are set and the user clears the filters
- **THEN** every record is back in the crate and every option is back in the lists

### Requirement: Pick several options
Genre, artist, year and energy SHALL each be a list in which the user can tick any number of options. Ticks in one list SHALL match records with any of them. Separate lists SHALL combine.

#### Scenario: Two genres
- **WHEN** the user ticks House and Techno
- **THEN** the crate holds records that are House, Techno or both

#### Scenario: Genre and year
- **WHEN** the user ticks House and 2023
- **THEN** the crate holds only House records from 2023

#### Scenario: Seeing what is set
- **WHEN** two genres are ticked and the list is closed
- **THEN** the genre control shows that two are chosen

## ADDED Requirements

### Requirement: Filtering by energy
Ticking energy levels SHALL leave only records with at least one track at one of those levels, and SHALL highlight the matching tracks. With a BPM range or search text, the same track SHALL have to match them all. Unrated tracks SHALL NOT match.

#### Scenario: Energy and BPM on one track
- **WHEN** 4 stars is ticked with a BPM range of 125 to 130
- **THEN** a record whose 128 BPM track has 4 stars is in the crate with that track selected and highlighted
- **AND** a record with 4 stars on a 140 BPM track and 2 stars on a 128 BPM track is not

#### Scenario: Two levels
- **WHEN** 4 and 5 stars are ticked
- **THEN** the crate holds records with a track at either level

#### Scenario: Energy narrows other lists
- **WHEN** 5 stars is ticked
- **THEN** the genre list offers only genres of records with a 5-star track

#### Scenario: What the list offers
- **WHEN** the energy list is opened
- **THEN** it offers only the levels in use under the other filters, each with its stars, name and number of records
