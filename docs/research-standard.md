# Research standard

Use the [Genealogical Proof Standard](https://bcgcertification.org/ethics-standards) for conclusions and the [National Genealogical Society guidelines](https://www.ngsgenealogy.org/wp-content/uploads/NGS-Guidelines/Guidelines_Sound-Research2016-FINAL-30Sep2018.pdf) for handling sources. The grades below are `kin`’s own.

## From download to fact

Two ladders. A **file** climbs the first and a **claim** climbs the second. A claim can never stand higher than its files allow. `kin` works out every file’s stage and every claim’s limit from what is on file, so nobody types either. Moving up a grade is still a judgment, made one claim at a time with a written reason.

| File stage | What it means | Highest grade it can support | What moves it up |
| --- | --- | --- | --- |
| Waiting | In the inbox | None | `kin file`, with its archive, page, link and access date |
| Named | Cited, with no copy on file | Speculative | Find and save a copy |
| Filed | Copy saved, its people not yet listed | Speculative | Transcribe it and list every person named |
| Read | Transcribed, citation unfinished | Possible | Finish the citation |
| Sourced | Transcribed and fully cited | Probable for a date or place. Possible for a parent or identity | A blind reading by another company |
| Checked | Second reading agrees on every page. A page that differs on some entries stays Sourced, and its other entries count as checked | Probable for a parent or identity | A second, independent record and a written case make it proven |

**Every new file, in order.**

1. **Save it the day you find it.** File it at once if you know where it came from, even if nobody has read it. The inbox is only for pages whose origin is still being worked out.
2. **Read it cold.** Transcribe before opening the person’s profile, so the page is not read to fit the theory. Enter every name on it, including people who seem unrelated. A line saying what the page is about is not a reading, so a scan stays `filed` until its people are listed. If it names nobody, or was only searched by machine, say so with `--nobody`. A baptism needs an entry for the child and one for each parent, because a parent link has to cite one. Compare each key name with the picture, not with the file’s title, which was often written from an index.
3. **Finish the citation.** Say when an index, transcript or second scan is a version of a record already filed. Versions count once.
4. **Check it.** An agent from another company reads it blind, then compares. If the two differ, enlarge the disputed words, look again, and say which entries are still in doubt: `--agrees no --differs 3,7`, or `--differs none` when only something outside the entries differs. Only claims resting on those entries, or on another entry for the same person, are held at possible. The rest of the page can be used. An unclear godfather no longer blocks a clear mother.
5. **Grade what it says, one claim at a time.** Say why, what would overturn it, and the next check. Check each reason against the transcription, not memory. Before you link a name to a profile, say what besides the name fits.
6. **Look again when the file moves up.** `kin queue raise` lists claims that sit below what their evidence can now carry. Most should stay where they are. Leave them, or raise them with a fresh reason.

`kin queue` shows both ladders and the work at each step, with the files that most ancestors rest on first. Work it in this order: read, source, check, settle, lower, grade, cite, extend, raise. `settle` lists pages two companies read differently, with the entries in doubt. `lower` lists claims graded above their evidence, with what each is missing. `cite` lists statements that cite nothing although a page on file names the person. `extend` lists parents that a page on file names and nobody has added to the tree. `find` is the list for the next search.

**Compiled accounts.** A family history, printed genealogy or family sheet can take a claim to possible and no further, however many of them agree. They often copy one another. Look for the record behind them.

**Grades go down as well.** When a better record or a second reading disagrees, revise the claim to the lower grade and say why.

## Record a finding

1. Start from a question and check it out with `kin start`. `kin show` lists every earlier search on it. Use the person already on file, or add one. A shared name alone establishes nothing.
2. Inspect the highest-quality available record. Capture it when you find it, even if you cannot read it yet: a download if the site allows one, otherwise screenshots, which a later download replaces. Save the full permitted page, both sides, relevant continuations and identifying context. Keep excerpts, index cards, transcripts and images distinguishable. Preserve original spellings and supply a separate translation. Mark uncertain readings and omissions.
3. File each record with its archive, precise locator, URL or call number, date accessed, record type, copy type and informant. When a transcript, index or second scan shows the same entry, say so with `--version-of`. If access is limited, state the gap and next route. Never count those versions as independent evidence.
4. Record each child, including infants, half-siblings and children from prior marriages. Give a documented child a profile and a separate claim for each parent. Enter unplaced names on the family question with `kin family --mention`. A household membership alone need not establish parentage. List sponsors, neighbors and witnesses as entries on the record. [Sibling research](https://www.americanancestors.org/tools/getting-started) often distinguishes namesakes and places of origin.
5. Cite each new assertion with information quality (primary, secondary or unknown) and evidence type (direct, indirect or negative). A death record can be firsthand evidence of a death and secondhand evidence of a birth. For negative evidence, explain both the expected entry and the collection coverage. A failed lookup is not automatically evidence of absence.
6. Log every search with its collection, locality, dates, spellings and page range. `read_in_full` means every page in that scope was read and it is not there. `partly_read` covers a skim or an index search. Use `blocked` when you could not get in and `gap` when the collection lacks those years. Only `read_in_full` can support an absence. When an index search finds nothing, run it the same way for someone known to be in the collection and log the outcome with `--tested`. If that finds nothing either, the search was at fault. Record any unresolved conflict, alternative explanation and concrete next check. Review other relatives before extending a disputed line.
7. Finish the question, read anything `kin` reports, and back up the family folder. Review the original again before claiming proof.

## Grade each claim

| Grade | Test |
| --- | --- |
| Proven | Reasonably exhaustive search, accurate citations, analysis and correlation, conflicts resolved, written conclusion. |
| Probable | Strongest explanation with a specific remaining check. |
| Possible | Credible evidence with competing explanations or missing links. |
| Speculative | A lead worth testing. Keep it out of accepted relationships. |
| Disproven | Evidence rules out this precise assertion. Preserve the argument and contrary evidence. |

**Unreviewed** marks a statement carried over from an earlier tree. It may keep an old label, supported or proposed, but nobody has graded it. Add a graded claim beside it. The imported statement stays as it was.

A new or changed parent or identity claim also needs a second reading before it can be probable or proven. An agent from another company reads the scan with `kin read`, without seeing the first answer, then says with `--agrees` whether the two match, and with `--differs` which entries do not. `kin read` hands over a plain copy of the page, because a scan’s own name, folder, locator and embedded details can all give the answer away. On a crowded page, tell the reader where to look, such as the third entry down, and never who is there. When a company reads a page again, its latest reading is the one that counts, and the earlier one stays on file.

For proven or disproven claims supply `search`, `analysis`, `resolution` and a reason. Include the IDs of competing claims in `addresses`. For other grades supply `next`. A correction to an existing value also needs `supersedes` with the old value and a written resolution. Keep chronology and citations for both. Only probable and proven positive assertions populate new graph links. All claims about one fact are judged together, so filing order never changes the result. To overturn an opposite verdict on the same value, list the earlier claim’s ID in `addresses`. A standing disproof removes the link from the graph and keeps the argument. When you keep two trees, parents, spouses, family groups and identities may never join one to the other. Identity claims always require manual reconciliation. New material stays out of `kin export` unless it is filed with `--clear`. Never clear living people, uncertain life status, recent family records or restricted information.

## What the checks can establish

Broken identifiers, ancestry cycles, missing or altered scans, incomplete citations, invalid grades and missing grounds stop a save. So does anything that would remove what was already filed. Namesakes, unusual lifespans and parental ages, repeated origins, open families and unplaced child mentions go to review. Record mentions explicitly during extraction. Software cannot infer all children from prose, inspect handwriting, determine independence reliably or decide genealogical proof.

**Loose ends.** `kin lint` compares every claim with what the filed pages say, and a finish waits until the people you changed have none. It looks for a page that names a different parent, a baptism that names no father, another child of the same name within five years, a burial of a child who would have to be alive later, a cited entry that does not state the relationship, a copy cited in place of its original, and dates out of order. It also lists plain facts nobody entered, such as the date of a baptism on file a parent the page names, or a child of someone on file. It never says which is right. Answer each one with a claim at the grade it deserves, disproven included, or say in the reason why the record does not count, and name it. Two points take more than an explanation. When a baptism names no father, a father named later stays possible until two separate records name him. And one entry can’t be offered as two people unless each has a marriage, death or burial of their own. When two candidates fit equally well, claim both as possible, so the choice shows. A doubt about where someone came from is a doubt about their parents. It does not make them two people, and it does not weaken the page that names them as somebody’s mother. A question with a parent still in doubt cannot be settled.

To make this work, write each role so the relationship is plain: “child”, “father of child”, “bride”, “mother of bride”, “daughter of testator”.

Passing these checks never makes a link proven.
