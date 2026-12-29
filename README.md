# kin

A command line tool for family research done with AI agents. It keeps the evidence behind every statement, stops guesses from turning into facts, and lets several agents work at once without overwriting each other.

Your family stays on your computer, in a folder of its own. `kin` has no server and no account, and it sends nothing anywhere. An agent you use with it may send what it reads to the company that runs it.

## Try it

You need Python 3.9 or later and Git. The tree page draws PDF pages and large scans only on a Mac.

```sh
git clone https://github.com/danromero/kin.git
cd kin
export KIN_HOME=~/kin-sample
./kin init --sample     # an invented family
./kin next              # what to work on
./kin show A:3          # everything known about someone
./kin goal              # each great-great-grandparent and what they rest on
open ~/kin-sample/out/tree.html
```

## Start your own

```sh
unset KIN_HOME                         # the family folder is ~/kin-family unless KIN_HOME names another
./kin init "Your Name" --country ie
./kin ask "Who were my father’s parents?" --next "Find his birth certificate." --people A:1
```

Then open your agent in the family folder. `kin init` puts an `AGENTS.md` there with the rules. If you are starting from a family story and nothing else, [this prompt](docs/start-with-an-assistant.md) helps with the first search. Add `--partner "Their Name"` to keep a second tree beside yours. The two never mix, and they meet only on the tree page.

To run it from anywhere, link it into a folder on your path: `ln -s "$PWD/kin" /usr/local/bin/kin`.

## How it works

Everything is one of four things, each a small file with fixed fields.

- **Record** (`S0142`): one document, its citation, the people it names, and its scans.
- **Person** (`A:41`): every claim about them, each with a grade, a reason and the exact entry it rests on.
- **Question** (`Q012`): what is unknown, the next check, and every search made, including the ones that found nothing.
- **Request** (`L012`): one letter, form or paid lookup, and each step from drafted to answered.

An agent checks out a question, works in its own draft, and saves all of it or none of it.

```sh
kin start Q012 --as claude                                  # check out a question
kin file Q012 scan.jpg --type baptism --country ie …        # save a scan and what it says
kin claim Q012 A:41 father A:45 --grade possible --cite S0376.2:primary:direct …
kin claim Q012 A:41 residence "Port Example, Sampleland" --when 1851 …  # or event "Lost at sea" --when … --where …
kin search Q012 --what … --scope … --result read_in_full …  # above all when nothing was found
kin finish Q012 --status open --next "Read 1781."
```

- **Grades are limited by evidence.** A page nobody has transcribed can only support a guess. A family history can’t take a claim past possible.
- **Parents need a second reader.** An agent from another AI company reads the scan without seeing the first answer. Until the two agree, the link can’t be called probable.
- **Nothing on a page goes unweighed.** `kin lint` lists what the pages say that no claim deals with, such as a second child of the same name. A finish waits until each one is answered.
- **Nothing filed disappears.** The family folder has its own Git history, and `kin` refuses a save that would drop something.

The [research standard](docs/research-standard.md) explains the grades. `kin COMMAND --help` explains each command.

## Pages to share

```sh
kin page                 # everything below, on one page
kin page picture         # where everyone came from, with no names
kin page tree A:41       # the ancestors of one person
kin page line A:41       # one line, with its open questions
kin story                # stories the research holds, such as two sisters who married two brothers
kin page story ID
```

Each page is one file in `out/pages` that opens in any browser. A dot is a person and its color is the country they were born in. A full dot is supported, a half-lit dot is unproven and a ring is only a lead.

Code finds the stories and draws every page, so the same research always gives the same page. A model is only needed to tell a story in prose. `kin story ID` prints the facts it may use, and `kin story ID --text @story.json --as claude` refuses the result if it names a person, place, date or number those facts don’t give, or calls something settled that isn’t. If a fact changes later, the page goes back to the plain facts until someone tells the story again.

Pages with names can name living people. They leave out their dates and places.

## The family folder

| Location | Purpose |
| --- | --- |
| `kin/`, `scans/`, `drafts/` | The research. Written by `kin` only. |
| `inbox/` | Downloads nobody has filed yet. |
| `out/` | Rebuilt after each save: `kin.db`, `tree.html`, `family.ged` ([GEDCOM 7](https://gedcom.io/specifications/FamilySearchGEDCOMv7.html)) and reports. |
| `workspace/` | Letters, notes and told stories. |
| `kin.json` | Settings. |

Back this folder up yourself. Its Git history is on the same disk, and the scans are not in it.

`kin.json` can hold:

| Setting | Meaning |
| --- | --- |
| `sides` | The person each tree starts from, such as `["A:1", "B:1"]` |
| `child` | The name at the bottom of the tree page when there are two trees |
| `owner` | Who must say yes before a letter is sent |
| `readers` | More agents or people, each with a company, such as `{"ann": "ann"}` |
| `downloads` | A folder to check for archive images nobody has filed |
| `reports` | `false` builds only the database |
| `lines` | Lines by name, such as `{"The Sample line": "A:41"}`. Without it, the grandparents’ lines |
| `countries` | The country for a town or state that ends a place, such as `{"Sampleshire": "Sampleland"}` |
| `settlers` | Where to guess someone was born when their family had just crossed, such as `{"Newland": ["Oldland", 1700]}` |
| `export` | Where `kin export` writes the part you marked as cleared |

## Privacy

`kin` refuses a family folder inside the code folder. If you change the code, run `make setup`, then `git config kin.family PATH`. Before each commit and push, the check looks for every name, place, exact date and archive number in your research and stops if it finds one. It can’t recognize a detail it has no record of, a short name on its own, or a surname that is also an ordinary word, so read your changes too.

Please never put a real family in an issue or a pull request.

## Thanks

The second reading and the fixed search results follow ideas in [genealogy-harness](https://github.com/grod220/genealogy-harness). The grades build on the [Genealogical Proof Standard](https://bcgcertification.org/ethics-standards).

[MIT License](LICENSE)
