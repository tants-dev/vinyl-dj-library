# saved-crates Specification

## Purpose
Lets the user keep the tracks of a mix in playing order, with notes on how they blend, or a looser selection to take to a set, to check beforehand and to look back on later.

## Requirements

### Requirement: List of crates
The Crates page SHALL list every saved crate, most recently created first, with its name, type, number of tracks and the date it was created. The main navigation SHALL link to it from every page.

#### Scenario: Several crates
- **WHEN** the user opens the Crates page with two saved crates
- **THEN** both are listed, the one created last first, each with its track count and date

#### Scenario: No crates yet
- **WHEN** the user opens the Crates page with none saved
- **THEN** the page says so and offers to create one

### Requirement: Create and rename a crate
The user SHALL be able to create a crate by giving it a name, and to rename it later. A blank name SHALL be refused with a message.

#### Scenario: Creating a crate
- **WHEN** the user creates a crate named "Winter mix"
- **THEN** the empty crate opens, ready for tracks to be added

#### Scenario: Blank name
- **WHEN** the user submits a name that is empty or only spaces
- **THEN** nothing is saved and a message says a name is needed

### Requirement: Delete a crate
The user SHALL be able to delete a crate after confirming. Its track list and notes SHALL be deleted with it. The tracks themselves SHALL stay in the library.

#### Scenario: Confirmed delete
- **WHEN** the user deletes a crate and confirms
- **THEN** it is gone from the Crates page and its tracks are still in the library with their BPM and key

### Requirement: Crate opens ready to read
A crate SHALL open showing its tracks, each with its sleeve, position on the record, title, artist, BPM and key. Controls that change the crate SHALL stay hidden until the user chooses to edit.

#### Scenario: Checking a crate before practising
- **WHEN** the user opens a crate with three tracks
- **THEN** the three tracks show in playing order with any notes, and no editing controls show apart from the one that starts editing

#### Scenario: Track without a BPM or key
- **WHEN** a track in the crate has no BPM or key
- **THEN** the track is still listed, with the missing value shown as blank or a dash

### Requirement: Mix or set
Each crate SHALL be either a mix, played in order, or a set, played in any order. The user SHALL choose when creating it, with mix as the default, and SHALL be able to change it later without losing the order or notes.

#### Scenario: A set
- **WHEN** the user opens a set
- **THEN** its tracks are listed by BPM, lowest first and unknown last, without numbers, ordering controls or notes between tracks

#### Scenario: A mix
- **WHEN** the user opens a mix
- **THEN** its tracks are numbered in playing order, with the notes between them

#### Scenario: Changing type and back
- **WHEN** the user changes a mix to a set and then back to a mix
- **THEN** its order and notes are as they were

### Requirement: Sections
The user SHALL be able to split a mix or a set into named sections, and to rename, reorder and remove them. Reordering a section SHALL move its tracks with it. Removing one SHALL keep its tracks in the crate. A crate without sections SHALL show no headings.

#### Scenario: Reading a crate with sections
- **WHEN** a crate has sections and is opened for reading
- **THEN** each section with tracks shows as a heading over them, and tracks in no section come last under their own heading

#### Scenario: The usual sections at once
- **WHEN** a crate has no sections and is being edited
- **THEN** Openers, Middle Bridge, Core, Drivers and Closers can be added in one step

#### Scenario: Removing a section
- **WHEN** the user removes a section holding two tracks
- **THEN** both tracks stay in the crate, in no section

### Requirement: Tracks in sections
While editing, the user SHALL be able to put a track in any section, and to choose which section newly found tracks are added to. In a mix, numbering and notes between tracks SHALL run on from one section to the next. In a set, each section SHALL be listed by BPM.

#### Scenario: Moving past the end of a section
- **WHEN** the user moves the last track of a section later in a mix
- **THEN** it becomes the first track of the next section

#### Scenario: Note across a boundary
- **WHEN** the last track of one section and the first of the next have a note
- **THEN** the note shows after the first of the two

### Requirement: Crate count in the library
The library SHALL show how many crates the front record is in, counting a crate once however many of the record's tracks it holds. The count SHALL update when a track is added from the library.

#### Scenario: Record in two crates
- **WHEN** tracks from the front record are in two crates
- **THEN** the record's details say it is in 2 crates

#### Scenario: Record in no crates
- **WHEN** no track from the front record is in a crate
- **THEN** no count is shown

### Requirement: Crate uses current library details
A crate SHALL show each track's current details from the library, not a copy from when it was added.

#### Scenario: Corrected BPM
- **WHEN** the user corrects a track's BPM in the library
- **THEN** every crate holding the track shows the corrected BPM

### Requirement: Add tracks
The user SHALL be able to add a library track to the end of a crate, from a search on the crate, and from the library, record and track pages by choosing a crate. Adding from the other pages SHALL keep the user's place.

#### Scenario: Adding from the crate
- **WHEN** the user searches while editing a crate and picks a result
- **THEN** the track is added after the last one

#### Scenario: Adding from the library
- **WHEN** the user picks a crate for a track in the library
- **THEN** the track is added to the end of that crate, a message confirms it, and the library stays where it was

### Requirement: A track appears once per crate
A crate SHALL hold each track at most once. The same track SHALL be allowed in any number of crates.

#### Scenario: Adding a track that is already there
- **WHEN** the user adds a track the crate already holds
- **THEN** the crate is unchanged and a message says the track is already in it

### Requirement: Remove and reorder tracks
The user SHALL be able to remove a track and, in a mix, move a track earlier or later, using the mouse or only the keyboard. The new order SHALL be saved straight away.

#### Scenario: Moving a track
- **WHEN** the user moves the third track one place earlier
- **THEN** it becomes second, the old second becomes third, and the order is the same after reloading

#### Scenario: Ends of the crate
- **WHEN** a track is first or last
- **THEN** it can't be moved further in that direction

### Requirement: Notes between tracks
The user SHALL be able to write a note between any two neighbouring tracks in a mix. It SHALL look distinct from the tracks, in colour as well as position. The note SHALL belong to that pair, in that order, in that crate. Saving it blank SHALL delete it.

#### Scenario: Reading a note
- **WHEN** a note is written between track one and track two
- **THEN** it shows between them when the crate is opened

#### Scenario: Pair without a note
- **WHEN** two neighbouring tracks have no note and the crate is not being edited
- **THEN** nothing but a gap shows between them

#### Scenario: Same pair in another crate
- **WHEN** the same two tracks are neighbours in a second crate
- **THEN** no note shows there until one is written for that crate

### Requirement: Notes follow their pair
A note SHALL show only while its second track comes straight after its first. When the pair is separated, reversed or one is removed, the note SHALL be hidden but kept, and SHALL show again if the pair is restored.

#### Scenario: Another track moved between
- **WHEN** a third track is moved between two tracks that have a note
- **THEN** the note is not shown anywhere in the crate

#### Scenario: Order put back
- **WHEN** the two tracks become neighbours again in the same order
- **THEN** their note shows again, unchanged

#### Scenario: Pair reversed
- **WHEN** the two tracks swap places
- **THEN** the note is not shown, and a separate note can be written for the new order

### Requirement: Note for the whole crate
The user SHALL be able to write, change and clear one note for the whole crate, shown at the top. Web addresses in it SHALL be links.

#### Scenario: Link to the recording
- **WHEN** the crate's note contains the web address of the finished mix
- **THEN** the crate shows the note with the address as a working link
