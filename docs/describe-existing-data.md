# Describe Existing Data (Module 7)

For data you already have: any study whose data are collected, **published or
not**, including finished studies still being written up and theses. You bring
the data and, if there is one, the paper or report; HuMeta proposes metadata for
every column; you check it; you download files to deposit with the data.

## What you upload

| What | Needed? | Details |
|---|---|---|
| **The paper's DOI, or the paper** | Recommended | Step 1a. Published? Give the DOI first: HuMeta reads Crossref's record (title, authors and ORCID iDs, year, journal, references) and fills in the dataset's title, authors, paper DOI, description, and the DOIs of the works its methods cite (scales and instruments). If the paper is open access, HuMeta also reads its text (from Unpaywall or the publisher's open copy, only where the site's robots.txt allows), so there's nothing to upload. Otherwise, upload the PDF. Everything filled in stays editable. |
| **Your data file** | Required | CSV or Excel (.xlsx). One row per participant (or per unit, such as a drawing or a school), with the column names in the first row. An Excel file can have several sheets; you choose the one to describe. Summary rows (totals, percentages) are spotted and left out of the counts. |
| **The survey, interview protocol, or other instrument** | Strongly recommended | What participants saw or were asked: the questionnaire (PDF or Word, e.g. a Qualtrics or Google Forms export), interview or observation protocol, or coding scheme. HuMeta reads the questions and answer options from it, so it knows which columns answer the same question (such as a "Why do you do these activities?" list) and records the wording exactly. |
| **A data dictionary** | Recommended | A sheet of the data file or a separate file (Step 2). See *Data dictionaries*. |
| **A few facts** | Required | Title, authors (ORCID iDs optional), year, DOIs for the paper and dataset (only if they have them), who took part, and how ethics review, consent and sharing were handled. HuMeta fills in what it can from the paper. |

Your files stay in your browser session. HuMeta doesn't store them or send them
anywhere.

## What HuMeta proposes, column by column

| Column holds | HuMeta proposes |
|---|---|
| A participant ID | `participant_id` (standard variable) |
| Age | `age_years`, marked as an indirect identifier |
| Race and ethnicity checkboxes | `race_eth_white`, `race_eth_asian`, ... (standard variables) |
| Rating-scale items (1–7) | A name from the header, a `likertN` scale, the item wording from the paper, grouped by header prefix (`CN_`, `NR_`, ...) |
| 0/1 columns side by side | One checklist or set of codes, scale `selected` |
| Sums, totals, scores | "Derived scores", with a note to say how each was calculated |
| Free text | Marked as an indirect identifier: review before sharing |

You first **check the groups**: one row per group of columns (for example, columns E–S, the options for "Why do you do these activities?"), where you give the group a clear name and the question participants were asked; every column in it gets both. Then you **check every row** in a table: rename variables, fix labels, group
columns into the constructs your paper uses, add item wording and the source
scale, and untick columns you won't share. You also define each construct and link it to the HuMeta library catalogue:

* **Same as a Library construct?** HuMeta pre-selects one when your group name
  matches a Library construct's name or synonym ("Belonging" → Sense of
  Belonging). Studies that link the same construct are connected, even when
  they used different instruments.
* **Measured with a Library instrument?** Instruments that measure the chosen
  construct are listed first, and one named in your *source* column is
  pre-selected. Studies that used the same instrument are connected more
  closely still.

**The same item gets the same metadata in every study.** Your file's column
headers stay as they are (the data dictionary records them), but the HuMeta
metadata is shared:

* For a group linked to a Library instrument, you confirm which item each
  column is (HuMeta guesses from the header). Each column then gets the
  instrument's standard name and metadata code, such as `sbm_q01`, so every
  study that used that item describes it identically, whatever its own header
  was (`SB_1`, `Q14`, ...).
* An item whose wording matches a variable already in the HuMeta variable
  catalog is offered that variable's name and code. Untick it if it isn't the
  same item.
* Optionally, download a copy of your data with only the included columns,
  renamed to the HuMeta names (made in your session, nothing kept). Sharing
  that copy makes the files match too, not just the metadata.

**Published instruments not in the Library** are linked by their DOI: choose
"No, or not in the Library", then give the instrument's DOI and name. Studies
that give the same DOI are linked (keyword `humeta:instrument-doi:...`), in
Module 6 and on the Library website, even before the instrument is added. When
it is added, its Library record takes over the link automatically.

Each link becomes a keyword for your deposit (`humeta:construct:...`,
`humeta:instrument:...`), which is how the HuMeta library catalogue and Module 6 find
related data. You also name the points
of each rating scale (for example 1 = Strongly agree ... 4 = Strongly disagree).

## What you get

A .zip of metadata files, in three groups. Step 5 shows the same groups next to the download button, and
`START-HERE.md` lists them too.

**Upload with your data.** Put these four files in the same deposit as the data file.

| File | What it is |
|---|---|
| `README.md` | The data described in words: files, variables by construct, scoring, anything still to confirm, privacy notes. |
| `data-dictionary.csv` | One row per column: original header, HuMeta name, label, construct, type, values, item wording, sensitivity, notes. Opens in Excel. |
| `humeta.json` | The HuMeta description of the data set: design, who took part, constructs, ethics and sharing. The HuMeta library catalogue reads it to make the data set's card, and Module 7 reads it back when you update the card. |
| `ddi-codebook.xml` | Variable-level metadata (DDI-Codebook 2.5) for data archives and catalogs. |

**Upload too, if you like.** Useful to anyone re-analyzing the data; not needed for the Library card.

| File | What it is |
|---|---|
| `codebook.csv` / `codebook.json` | The HuMeta codebook, with metadata codes linking variables across studies. |
| `crosswalk.csv` | Every original column mapped to its HuMeta name. |

**Keep for yourself.** Don't upload these.

| File | What it is |
|---|---|
| `START-HERE.md` | What to do with the files, step by step (below). |
| `variable-plan.json` | Constructs and measures. Opens in Module 2. |
| `datacite.json` / `datacite.xml` | Dataset metadata in the DataCite format, for repositories that take it (the XML needs a dataset DOI). Knowledge Commons makes its own from the record's form. |

Example rows of `data-dictionary.csv`:

| column | original_header | humeta_variable | construct | type | values | sensitivity |
|---|---|---|---|---|---|---|
| B | CN_1.Oneness | cn_oneness | Environmental connectedness | ordinal | 1 = Strongly agree; 2 = Agree; 3 = Disagree; 4 = Strongly disagree | none |
| T | Age | age_years | Standard variable | numeric | | quasi_identifier |
| AM | River | river | Natural environment in drawings | binary | 0 = Absent; 1 = Present | none |

## What to do with the files

The page shows these steps after the download, and `START-HERE.md` repeats them
with your DOIs and HuMeta keywords filled in.

1. **Check the two files people will read.** Open `data-dictionary.csv` (in
   Excel) and `README.md`. Correct anything wrong and settle everything marked
   TO CONFIRM.
2. **Check the data file before sharing it.** Delete columns you unticked
   (names, emails, student numbers); remove or explain summary rows; consider a
   reduced or restricted version if the README lists variables that could
   identify people.
3. **Upload four files next to your data**: `README.md` and
   `data-dictionary.csv` (what people read), `humeta.json` (what the HuMeta
   Library reads to make the data set's card; without it the card can't say how
   the data were collected, who took part, or how to use them responsibly), and
   `ddi-codebook.xml` (what data archives read). Already deposited? On
   Knowledge Commons, open the dataset's record, choose **New version** (or
   **Edit** if it isn't published yet), upload the files, keep the data file,
   and publish. Not deposited yet, published or not? Start a deposit in the
   STEMEd+ Data collection with the data and these four files; it gives the
   data a DOI to cite in your paper.
4. **Fill in the record's form.** Use the README's *About the data* text as
   the description; add the paper's DOI (once it is out) under **Related works** as
   *Is supplement to*; add the HuMeta keywords (`humeta:construct:...`) under
   **Keywords**, so HuMeta links the data to other studies.
5. **Put it in the STEMEd+ Commons Library** Data collection, if it isn't
   there yet. By the next morning the data set has a card in the HuMeta
   Library, and Module 6 lists it beside related datasets. To change the card
   later, use its **Update this card in HuMeta** link.
6. **The other files.** `codebook.csv`/`.json` and `crosswalk.csv` can be
   uploaded too. Keep the rest: `variable-plan.json` reopens in Module 2, and
   `datacite.json`/`.xml` are for repositories that take DataCite metadata.
   ICPSR, Dataverse and OSF accept `ddi-codebook.xml` as documentation.

## Adding to the HuMeta library catalogue

The last step is optional. Constructs that are new to the Library, the
published scales your items came from (with their items and response scale),
new rating scales, and your variable names can be sent to the HuMeta library catalogue as
one suggestion. Library maintainers review it before anything is added, and
you are credited on the Contributors page. The suggestion carries metadata
only: no data. Item wording is added to the Library only where the scale's
license allows it.

## How it works

Rules, not AI: column types come from the values, names from the headers
(`oem.naming`), item wording from matching header words to sentences in the
paper, and standard variables from the HuMeta library catalogue. Code: `oem/published.py`
(engine) and `oem/app/pages/published_data.py` (page); tests in
`tests/test_published.py`.

## Adding your instrument to the HuMeta library catalogue

Step 6b, optional. Share the survey, interview protocol, or coding scheme you
used, so others can find, reuse, and cite it, and so studies that use it get
the same metadata.

* Choose its kind from the same list as Module 1 (survey, interview,
  observation, ...).
* The instrument file from Step 2 is named, with what is and isn't sent (the
  file itself never is). No file yet? Upload it here: HuMeta fills in wording
  for items that have none.
* For each section, say who wrote it. A section from (or adapted from)
  published instruments can carry **several DOIs**; the DOIs given in Step 3
  are offered, so they needn't be typed again. **Your team's sections** are added with
  their wording, licensed **CC BY 4.0**. **Sections from published
  instruments** are recorded as links to those instruments (which instrument,
  which items), never copied. That is how studies that used the same published
  instrument are linked. A published instrument that isn't in the Library yet
  is named so maintainers can add it. **Adapted sections** carry the adapted
  wording and what they came from, for maintainers to check.
* Contact details (emails, phone numbers) in the wording stop the contribution
  until they're removed.
* Maintainers review it with a draft Library record. Then deposit the
  instrument file in the HuMeta Instrument Library collection on Knowledge
  Commons for a DOI.

Published items are also found by their wording: if your items match a
Library instrument's items word for word, Step 4 links the group to that
instrument and fills in the item numbers for you.

## A new version of an earlier dataset

In the study details, **Previous version of this data set** takes the earlier version's DOI or web address. HuMeta
records it as *Is new version of* (DataCite `IsNewVersionOf`, in `datacite.json`/`.xml` and `humeta.json`), adds
"New version of" and a *Changes from the previous version* section to the README, and the next steps say how to keep
the versions together: for an earlier version in the STEMEd+ Commons Library, choose **New version** on its record (the
new data get their own DOI, and one DOI always points to the latest); otherwise add the link under **Related works**.
A web address works when there is no DOI; the README notes the date it was checked.

## Data dictionaries (Step 2)

If the data file has a **data dictionary** on its own sheet, HuMeta finds it, checks it against the data, and uses
it to answer most of Step 2. Two layouts are read:

* **Under the columns:** one dictionary column under each data column, with rows **Label** (the header, exactly),
  **Variable** (the measure or group), **Type**, and **Values** (what each code means, and what a blank means).
* **One row per column:** columns **Column**, **Group**, **Label** (wording), **Type**, **Values**.

The check lists what to **fix** and what to **check**: labels that don't match their headers (or a dictionary
that has slipped out of line with the columns), columns with no entry, totals or stray cells under the table, IDs with
no answers, types that don't fit the data (a "number" with written answers, a "0/1" column of text), values the
dictionary doesn't describe, blanks it doesn't explain, and scores whose description doesn't match the spreadsheet
formula (the columns it names, and the number of items).

In Step 2, each Variable group becomes a group of questions, with its answer choices from Values; scores keep their
description as the calculation; ID and demographic columns are recognized; and a Type of **ignore** leaves the column
out of the shared data.

No dictionary? Step 2 offers **Start a data dictionary**: the file comes back with a *Data Dictionary* sheet under the
columns, labels filled in and Type and Values guessed from the data, for the researcher to finish.

## Step 2: choose how first

Step 2 opens with the choice: **answer HuMeta's questions** (recommended), or
**upload a filled-in measures template**. For the template, the steps come
first: download it (pre-filled with every column, and with the groups from a
data dictionary or survey file when there is one), fill it in, upload it. For
the questions, a box lists what HuMeta can read (a data dictionary, in the data
file or a separate file; the instrument; the paper from Step 1a), then the
questions follow.

## Guided questions (Step 2)

Upload your instrument with the data. A **Qualtrics survey file (.qsf)** is the
most accurate (Qualtrics: Tools → Import/Export → Export Survey); a PDF, Word,
or text survey, protocol, or coding scheme also works. HuMeta groups the
instrument's questions with the data columns that hold their answers and asks,
one group at a time:

* Do these belong together? (remove columns that don't)
* What do they measure? (construct, one-sentence definition, measure name)
* Where did these questions come from? (your team, a published instrument with
  its DOI or citation, or adapted from one)
* Are these items, codes, rubric criteria, or open responses, and what are the
  answer choices? (read from the survey)
* Is there an overall score? How is it determined, and which column holds it?

The other columns (participant ID, demographics, survey metadata) are checked
in one table; Qualtrics metadata such as IP address and location are left out.
A summary shows construct → measure → items, and the answers can be saved as a
measures template to keep, share, or upload later.

### Making it easier

* **Save and come back.** *Save my answers so far (.json)* keeps everything
  answered, finished or not. Upload it under *Continue from saved answers* to
  pick up where you left off, or to describe another file with the same
  columns (another wave, site, or time point).
* **REDCap.** Upload the project's data dictionary (.csv) as the instrument.
  Calculated fields become scores, with their formula.
* **What matched.** HuMeta says how many of the instrument's question columns
  it found in the data and lists the rest; link renamed columns by hand under
  *Link columns that were renamed*.
* **The participant ID and demographics** (age, gender, race and ethnicity) are
  never grouped as measures; they go to *The other columns*.
* **Checks against the data.** If the data hold values that aren't among the
  answer choices, HuMeta says so. If they hold the answer text ("Agree", as in a
  Qualtrics export with choice text), HuMeta describes them with the codes and
  can use the codes in the copy of the data with HuMeta names.
* **Library suggestions.** When a group's wording or title matches a Library
  instrument, *Use these details* fills in its construct, definition, name, and
  reference.
* **Copy answers to other groups**: the same source, answer choices, or score
  in one step.
* **Repeated measures.** Columns named for a time point (`LICS_1_pre`,
  `LICS_1_post`, `W2_LICS_1`, `baseline_…`) are grouped with the same question
  at the other time points, and their HuMeta names end in the time point
  (`_pre`, `_post`, `_mid`, `_fu`, `_t1` … `_t6`). For one file per time point,
  pick the file's time point and reuse your saved answers for each file. The
  measures template's Items sheet has a *Time point* column too.

## The measures template

The template is the other way through Step 2 (and how saved answers come back). Module 7 pauses at Step 2 until one way is complete. The **HuMeta measures template**
which says how your data columns relate to what you measured:

> Construct → Measure → Items → Response options

* **Measures** sheet, one row per measure: the construct and its one-sentence
  definition, the measure (a survey or scale, an interview coding scheme, an
  observation protocol, a rubric, drawing codes), its kind (the Module 1
  list), and its reference (a DOI or citation, or THIS STUDY).
* **Items** sheet, one row per data column, already listed: pick its measure
  (the construct fills in), say what it is (Item, Code, Rubric criterion,
  Open response, Score, Theme, Participant ID, Demographic, Other, Leave out),
  and give its wording or definition and its response options
  (`1 = Strongly agree; 2 = Agree; ...`). The values found in your data are
  filled in for you to label. A **Score** (from a measure's items) or a
  **Theme** (from codes) says how it is calculated or built.

Already have a document listing your constructs, measures, and items (a table
in your paper, a codebook)? Upload it and HuMeta fills in the template from it.
