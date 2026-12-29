# Outputs worth sharing

Status: built, in direction A. `kin page` and `kin story`. The design is still open to change.

One family folder gives four things that look like one set: a picture of where everyone came from with no names, the tree with names, a report on one line, and one-page stories.

- `scripts/places.py`: the country a place is in, and the guess when no birthplace is on file.
- `scripts/pages.py`: the facts about each person, the picture, the tree and the line.
- `scripts/stories.py`: finding stories, the facts for a writer, and the check on what comes back.
- `app/pages.html`, `.css`, `.js`: the page.

The three first mockups are in Git at `c64763b`, under `design/outputs`.

## Design

- A dot is a person. Its color is the country of birth, on every page of a family.
- A full dot is supported, a half-lit dot is unproven, a ring is only a lead. A dashed line is a link that isn’t proven.
- The eight commonest countries get a color and a name on the page. The rest are gray.
- The figure comes first. A line hangs on the line of descent, with each open question under the person it is about.

## What is fixed and what a model writes

| Output | Code | Model |
| --- | --- | --- |
| Picture, tree, line | All of it | Nothing |
| Story | Finding it, the figure, the facts, how sure each paragraph is, the list of what isn’t proven | The title and the prose |

The check on a told story is made of fixed rules:

1. Every paragraph lists the facts it uses.
2. Every name, date and number in it must be in those facts or the records they cite.
3. A paragraph resting on something unproven has to say so, and can’t say probably.
4. Every unproven link the story depends on has to be in it.
5. When a fact it used changes, the telling is set aside.

It can’t catch a wrong claim made in ordinary words, such as calling two people friends. Someone still has to read it.

## Stories it finds

- Two siblings who married two siblings
- Siblings who ended up in different countries, or were lost on the way
- A husband and wife with the same ancestor

Ideas not built: the same witness on several records, a surname from the mother, no father on any record.
