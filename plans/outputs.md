# Outputs worth sharing

Status: mockup, round 1. Nothing here is a command yet.

One family folder should give four things that look like one set: a picture of where everyone came from with no names, the tree with names, a report on one line, and one-page stories. The mockup is in `design/outputs/`, on the invented family.

```sh
python3 design/outputs/sample.py > /tmp/family.json
python3 design/outputs/build.py /tmp/family.json /tmp/outputs.html
```

## Shared design

- A dot is a person. Its color is the country of birth, on every page.
- A full dot is supported, a half-lit dot is unproven, a ring is only a lead. A dashed line is a link that isn't proven.
- The eight commonest countries get a color and a name on the page. The rest are gray.

Three directions to choose from. A hangs everything on the line of descent and puts the figure first. B is a sheet to print, words on the left and evidence on the right. C reads like a book, with evidence in the margin.

The round picture (B) and the rings (C) crowd when some branches go much deeper than others. The upright tree (A) holds up.

## What code does and what a model writes

| Output | Code | Model |
| --- | --- | --- |
| Picture | All of it | Nothing |
| Tree | All of it | Nothing |
| Line | Who is on it, each link's grade, open questions, searches, requests | A paragraph for each person |
| Story | Finding the pattern, the figure, the list of facts with grades and records | The page |

A model is given only the facts for its page, each with an ID, grade and record. It says which facts every paragraph uses. Code then refuses a page that names a person, date or place outside those facts, or shows a paragraph as surer than its weakest fact. When a fact changes, the page is marked out of date.

## Finding stories

Each pattern is a small search over people, links and records. A find is ranked by how rare it is and how well its links are supported.

- Siblings who married siblings
- Husband and wife with a shared ancestor
- One couple on two branches
- Siblings recorded in different countries
- The same witness or sponsor on several records
- A surname from the mother, or no father on any record
- A wreck, a war, a court case or another event named in a record

## What kin lacks

1. **Where someone was, and when.** A person has places for birth, marriage, death and burial only. A roll that says someone is away in another country leaves no fact a search can find. Add a `residence` claim with a date.
2. **Events.** A shipwreck or a court case sits in a record's text. Add an `event` claim with a date and a few words.
3. **Country of a place.** Read it from the end of the place. Keep the family's exceptions, and any guess about where settlers were born, in `kin.json`.
4. **A name for a line.** `kin.json` could pair a name with the person the line runs through. Without one, use the surname.
