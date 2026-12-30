# Family research

This folder holds one family’s research. `kin` keeps it. Read the research standard in the kin code folder, `docs/research-standard.md`, before the first finding.

**Research goes in through `kin` and nothing else.** Never edit, add or move a file under `kin`, `scans` or `drafts` here. `kin` notices and stops everyone until it is undone. `kin COMMAND --help` explains each command.

1. `kin next` lists open questions, most important first. `kin show ID` gives everything known about a person, record or question. `kin find` looks for a name or place before you add one.
2. `kin start Q012 --as claude-two` checks a question out. The first word is your maker. The rest tells sessions apart. Nobody else can hold that question, or change a person or record you have changed, until you finish.
3. `kin file` saves scans and names them. `person`, `claim`, `note`, `family` and `search` record what you found. Log every search, above all the ones that found nothing.
   When a page shows where someone was living, or something that happened to them, add a dated `residence` or `event` claim. A fact left in a transcription can’t be found or shown on a page.
4. Capture every useful page when you find it, before you read on. Pages whose origin is still unclear go in `inbox`, one folder per collection, with a `source.txt` giving the archive, a link to each page and the image numbers.
5. `kin finish Q012 --status open --next "…"` saves all of it or none of it, and says what is missing. `kin lint Q001` lists loose ends first: anything a page says about someone you changed that no claim deals with. `kin drop` gives the question back.

`kin story` lists stories the research holds. To tell one, read `kin story ID`, use only those facts, and save it with `kin story ID --text @story.json --as NAME`. Don’t work around a refusal. File the missing fact first, or leave it out.

Track every letter, form and paid lookup with `kin request`. It records and never sends.

- Preserve wording, translations, negatives, rival identities and every child. Cite the named entry, such as S9042.3, for a parent link.
- Never promote a lead or merge two people silently. Counting sources proves nothing.
- A parent or identity link needs a blind reading by an agent from another company before it can be probable: `kin read S9042 --as NAME`. If you are that second reader, read only the copy it gives you, and do not open the record or its scan first. Never sign as another company.
- Ask before you search for living people, publish, contact anyone, spend money or open an account.
- Nothing from this folder goes into the kin code, its tests, its issues or its commit messages.
