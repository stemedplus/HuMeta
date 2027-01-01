# HuMeta Portal 🔬🌐

A free, open-source, community-driven web app that guides researchers in **education, the social sciences, and the arts and humanities** through a study's life cycle. Describe your study and link it to theories or conceptual models, and through them to the constructs and measures they name. Check, register, and deposit your study design and data, analyze your data in the app, and find related data. HuMeta records each step in the HuMeta profile (**HuMeta: The Social Science, Humanities, and Education Study Metadata Profile**), an open metadata application profile that builds on [DataCite](https://schema.datacite.org/), [DDI](https://ddialliance.org/), and [schema.org](https://schema.org/), so studies can be found, understood, and reused across fields. It started with STEM education research. It runs on Streamlit Community Cloud with **no database**: private work stays with the researcher, and public records live in this GitHub repository after maintainer review.

[![Open in GitHub Codespaces](https://github.com/codespaces/badge.svg)](https://codespaces.new/stemedplus/HuMeta?quickstart=1)

![Module 1 of the HuMeta Portal: a short header, seven step buttons, a row of ways to start, and the first question](docs/images/portal-module-1.png)

<a id="for-developers"></a>

## 🧑‍💻 For developers

HuMeta is plain Python: a [Streamlit](https://streamlit.io/) app on top of a core library with no Streamlit in it.
Help is welcome, and you don't need to know metadata standards to start.

- **Run it in two minutes, nothing to install:** click **Open in GitHub Codespaces** above. Dependencies install,
  and the portal opens in a preview tab. Or run it on your computer (see [CONTRIBUTING.md](CONTRIBUTING.md)).
- **Where things are:**
  - `oem/`: the core, with no Streamlit: the HuMeta profile (`profile.py`), exports (`ddi.py`, DataCite in
    `profile.py`), the variable plan, codebook and survey files (`plan.py`, `codebook.py`, `survey.py`), statistics (`analysis.py`), reading
    existing data (`published.py`, `dictionary.py`). Most of the tests are here, and so are most good first tasks.
  - `oem/app/`: the screens. `openscience.py` is the entry point; each module is a page in `oem/app/pages/`;
    `oem/app/steps.py` draws the step buttons, the start row, and the Notes at the bottom of each module.
  - `standard/humeta/`: the pinned copy of the [HuMeta profile](https://github.com/stemedplus/humeta-profile).
- **Command line:** validate a HuMeta record or export it without opening the portal. A project file saved by the app works too, and the study record inside it is the part that gets checked or exported. Validation errors are
  printed and make the command exit with a nonzero status. DataCite XML needs a DOI in the record.

  ```bash
  python -m oem validate oem/examples/ice-cream-project.json
  python -m oem export oem/examples/ice-cream-project.json --format datacite-json
  python -m oem export oem/examples/ice-cream-project.json --format datacite-xml --output record.datacite.xml
  python -m oem export oem/examples/ice-cream-project.json --format ddi --output record.ddi.xml
  ```

- **Checks:** `python -m pytest -v` (opens every page headlessly too) and
  `ruff check --select F,E9 openscience.py oem tests scripts`. A pull request that changes the screens also gets
  **screenshots** of every module, laptop and phone, saved on the `pr-screenshots` branch.
- **Pick something up:** issues labelled
  [`good first issue`](https://github.com/stemedplus/HuMeta/issues?q=is%3Aopen+label%3A%22good+first+issue%22) and
  [`help wanted`](https://github.com/stemedplus/HuMeta/issues?q=is%3Aopen+label%3A%22help+wanted%22). Comment `/take`
  on one to assign it to yourself, or open an issue to propose your own. [How assignment works](CONTRIBUTING.md#picking-up-an-issue).
- **What to expect:** HuMeta is maintained by a small team. We aim to reply to requests and pull requests within
  3 days and to review within a week. A friendly nudge after that is welcome.
- **Credit:** code contributors are named on the
  [Contributors page](https://stemedplus.github.io/humeta-library/contributors/) and in release notes.

<a id="no-coding"></a>

## 🙋 No coding? Help in 10 minutes

STEMEd+ members, and any education, social science, or arts & humanities researcher: try the made-up example and tell
us what confused you, let Module 7 describe a data file you already have, recommend a theory your field uses, or check
one theory or one fact against a paper. Start at **[humeta.streamlit.app/?help](https://humeta.streamlit.app/?help)**,
or see every task labelled [`no coding needed`](https://github.com/stemedplus/HuMeta/issues?q=is%3Aopen+label%3A%22no+coding+needed%22) (and [in the HuMeta library catalogue](https://github.com/stemedplus/humeta-library/issues?q=is%3Aopen+label%3A%22no+coding+needed%22)).

## 🤝 Community

The project is open source and welcomes contributors: researchers drafting field modules or adding instruments, librarians and data curators, and developers.
Start with [CONTRIBUTING.md](CONTRIBUTING.md) and the [ROADMAP.md](ROADMAP.md). We follow a [Code of Conduct](CODE_OF_CONDUCT.md);
see [GOVERNANCE.md](GOVERNANCE.md) for how decisions are made and [SECURITY.md](SECURITY.md) to report security or privacy problems.
To cite the project, use [CITATION.cff](CITATION.cff).

## 🔗 Live Application Access
The platform is deployed on Streamlit Community Cloud. It also runs anywhere Docker runs (a university server or another cloud host): see the [Dockerfile](Dockerfile).
👉 **HuMeta Portal (beta):** https://humeta.streamlit.app/ · free, no account needed to use it. About HuMeta and how to take part: https://stemedplus.org/humeta/

---

## 🛠️ Key Architectural Layout (Modules 1–7)

The modules follow a study from design to sharing. Modules 1 and 2 define the study: what it is, and the theory and measures behind it. Module 3 checks that description and links it to a DOI by registering the study in the STEMEd+ Commons Library. Study metadata uses one standard throughout: the [HuMeta profile](https://github.com/stemedplus/humeta-profile), which has its own repository, versions, and public comment; the portal uses release v1.0.0-draft.6 (copy in [`standard/humeta/`](standard/humeta/README.md)). It has a core for every study plus optional field modules for Education, Social Science, and Arts and Humanities, each a starting point to be developed with researchers in those fields. The Social Science module uses DDI, the field's existing standard, and links to a study's full DDI documentation rather than recreating it.

1. **Describe Your Study (Module 1):** Start by choosing the study's fields (Education, Social sciences, Arts and humanities, or Other field), which sets its research field and adds a short section for each of the first three; the discipline list (ANZSRC 2020 Fields of Research, mapped to the OECD fields DataCite uses) follows. Then describe the study with the HuMeta profile: title and team (with ORCID iDs), research fields and disciplines, design (topic, research questions, study design, unit of analysis, sampling, data collection and analysis methods), people and place (including studies with no participants), sources (texts, archives, images, artworks, media, online content, objects), the field sections (Education: education level, institution type, instructional setting; Social science: kind of data, universe, geographic unit, response rate, weighting, and a link to the study's DDI documentation; Arts and humanities: TaDiRAH research activities, works or objects studied, languages of the sources, editorial or encoding standards), ethics review, consent for participation and for data sharing, identifiability and access, practices for public online data, and Indigenous data governance (CARE). Answers use the profile's controlled vocabularies. The profile describes the study itself, so it can be written while the study is still being designed; it doesn't ask for a DOI, publisher, or publication year. Saving puts the study profile into a **project file** the researcher downloads and keeps; governance fields are researcher-reported and are not approval or sharing determinations.
2. **Theory and Measures (Module 2):** Theory organizes the module. (1) Choose the framework that guides the study: a theory (e.g., Self-Determination Theory, Social Capital Theory, Framing Theory, Cognitive Load Theory), a theoretical lens (e.g., critical race theory, hermeneutics, material culture studies), your own conceptual framework, or an exploratory/inductive approach. The library of 50 theories and lenses can be browsed by field, kind, and discipline, and searched by name, idea, construct, or author; each shows its constructs and key source before you add it. All theories and lenses are marked **Draft** until experts in each field review them. (2) The framework supplies its constructs, optionally linked to the shared construct list; keep the ones your study addresses and add your own. (3) Give each construct a measure: a library instrument or subscale (shown as candidates with their mapping status; the researcher decides whether one fits, and a governance committee will decide which instruments map to which constructs), researcher-written questions, or codes in a coding scheme for texts, images, media, or interviews. Library instruments can also be searched by name, acronym, author, or what they measure, and added to an existing or new construct. A published instrument that is not in the library is recorded with its name, first author and year, and DOI, so studies using it are matched by DOI; the module can pre-fill a recommendation to add it to the library. (4) Add standard and demographic variables and the timepoints at which measures are repeated. (5) The framework's expected relationships draw the diagram, which you can edit. (6) Review the generated codebook (shared variable names) and save the **variable plan** to the project file. The framework is also recorded in the study profile. Downloads: codebook (CSV/JSON), variable matrix for Module 5, the diagram, and **survey files** to start the survey from: a REDCap data dictionary and a Qualtrics Advanced Format file, one per timepoint, with every question named for its HuMeta variable so the collected data already has the codebook's column names. Item wording is included only when an instrument's terms allow it; otherwise the item is a placeholder with its answer scale, and answer keys are never included. Module 2's **Recommend** tabs are the place to recommend theories, conceptual models, frameworks, and instruments (with an explicit table of what each part of an instrument measures), or to suggest corrections. Each opens a reviewed pull request that adds a structured file to `suggestions/`, and no GitHub account is needed.
3. **Check, Register & Export (Module 3):** Add the constructs measured (suggested from the variable plan in Module 2, linked to library instruments), check the study profile against the profile's responsible-sharing rules (consent, de-identification, review status, CARE), **register the study** in the STEMEd+ Commons Library's [Studies collection](https://works.hcommons.org/collections/stemedplus-studies) (the deposit, with a readable PDF of the study profile and `humeta.json` attached, gives the study its own DOI, which the project then keeps and later datasets link back to), and export HuMeta JSON, DataCite 4.7 JSON/XML (as a study registration), ERIC Thesaurus descriptors, and **DDI-Codebook 2.5** XML for social science archives (ICPSR, CESSDA, the UK Data Service, Dataverse). The DDI file describes the study and, when a Module 2 variable plan is saved, every variable: label, question text, codes and missing codes, grouped by construct, with each variable naming the construct it measures. It validates against the official DDI-Codebook 2.5.1 schema.
4. **Deposit Data in the STEMEd+ Commons Library (Module 4):** Data are shared in the STEMEd+ Commons Library's [Data collection](https://works.hcommons.org/collections/stemedplus-data), which gives each deposit a DOI and keeps restricted files restricted; **the portal never receives data**. The module checks that the study profile names its instruments, constructs, and theories, gives the researcher their HuMeta profile (`humeta.json`) to attach to the deposit and the **HuMeta keywords** to add (`humeta:instrument:<id>`, `humeta:construct:<id>`, `humeta:framework:<id>`, `humeta:version:<id>`), which link the deposit even when its files are restricted, and links to the deposit form. The HuMeta library catalogue website reads the collection daily and links each deposit to the instruments, constructs, and theories it used (its [Datasets](https://stemedplus.github.io/humeta-library/datasets/) pages).
5. **Descriptive & Scale Analytics (Module 5):** Analyze data by construct, using the variable plan from Module 2. Try example data (shaped like your Module 2 plan, or a built-in sample plan if you have none), or upload a private dataset (held in memory for the browser session only and never saved). Columns are matched to the plan by their shared variable names (adjustable); without a plan you define scales by hand. For each construct and measure, and each timepoint: descriptives, a scale score (mean or sum), and Cronbach's alpha with a 95% confidence interval, corrected item-total correlations, and alpha if item deleted; codes show how often each is present. Then relationships and comparisons: correlations of scale scores (n, r, 95% CI, p); group comparisons (Welch's t-test and Mann-Whitney U for two groups; ANOVA, Welch's ANOVA, Kruskal-Wallis, and Games-Howell follow-ups for three or more); before-and-after comparisons (paired t-test and Wilcoxon signed-rank, with pre/post pairs suggested from the plan's timepoints); chi-square tests of association with Cramér's V; and linear or logistic regression with confidence intervals (and odds ratios). Each test reports an effect size and a plain-language summary. Statistics are computed with [pingouin](https://pingouin-stats.org/) (Vallat, 2018). Downloads: scale scores, results tables, a PDF report, and an R script (psych and base R) that reproduces the analyses, including McDonald's omega and the tests chosen, on the researcher's own computer. Links point to other free tools (R, psych, lavaan, JASP, jamovi), and researchers can recommend analyses for the module.
6. **Find Related Data (Module 6):** Datasets in the STEMEd+ Commons Library that share instruments, constructs, or theories with the researcher's study, ranked by what they share (from the dataset index the HuMeta library catalogue website publishes, `data/datasets.json`; see `oem/datasets.py`), and every dataset in the Data collection. **Find variables across studies** searches the **HuMeta variable catalog** (`data/variables.json`, built daily by the HuMeta library catalogue website from each deposit's public data dictionary or codebook; metadata only, see `oem/catalog.py`): researchers tick the variables they want, by construct, instrument, or wording, and get a **data request list**: which datasets to get, open or on request, which columns to take from each under their original names, how to cite them, where the studies aren't directly comparable, and an R script that stacks the downloaded files. Depositors whose data must be restricted keep their description public in a separate documentation record linked to the data (Module 4 and Module 7's START-HERE.md explain how).
7. **Describe Existing Data (Module 7):** For data already collected, **published or not** (including finished studies still being written up), that have little or no metadata. **Upload** the data file (CSV or Excel, one row per participant, column names in the first row) the survey, interview protocol, or coding scheme (PDF, Word, or text; strongly recommended: it gives the exact question wording and which columns answer the same question), and, recommended, the paper or report (PDF: an article, draft, thesis, report, or the survey; or paste the item wording). Link straight to it with `?module=7`. The module reads every column and works out what it holds (participant ID, rating-scale item, 0/1 checklist or code, number, category, free text), leaves out summary rows, finds the paper's DOI (if published), sample size, ethics review, and the wording of its survey items, and **proposes** a HuMeta variable name, label, construct, response scale, item wording, and sensitivity for each column, recognizing standard variables (participant ID, age, race and ethnicity). The researcher reviews and corrects every proposal in a table, defines each construct (and links it to a Library construct where one fits), and names the points of each rating scale. **Output**: a .zip with `START-HERE.md` (what to do with the files: check, upload README, dictionary and DDI next to the data as a new version of the record, fill in related works and HuMeta keywords), `data-dictionary.csv` (one row per original column), `README.md`, `ddi-codebook.xml`, `datacite.json`/`.xml`, `humeta.json`, `variable-plan.json`, `codebook.csv`/`.json`, and `crosswalk.csv`. Everything is rule-based and stays in the session. New constructs, instruments with their items, response scales, and variable names can then be sent to the HuMeta library catalogue as one reviewed suggestion (`suggestions/additions/`), with contributor credit; the suggestion carries metadata only. See [docs/describe-existing-data.md](docs/describe-existing-data.md) and `oem/published.py`.

### HuMeta library catalogue

The instrument library has its own repository,
**[humeta-library](https://github.com/stemedplus/humeta-library)**, for instrument
experts and reviewers: the records, the community recommendations waiting for
review, the validator, and the
**[HuMeta library catalogue website](https://stemedplus.github.io/humeta-library/)** (one
page per instrument, theory or lens, and construct, with search and downloads).
Module 2 links each instrument and theory to its Library page, and its
**Recommend** tabs send recommendations there as pull requests.

The portal reads the library from the files that website publishes
(`data/library.tar.gz`, described by `data/library.json`): at startup, and then
at most hourly, it checks for a new version and switches to it once it has
downloaded and loaded cleanly. If the website can't be reached, the portal keeps
its last good copy, or the snapshot in `library/`. So a change merged in
humeta-library reaches the portal once the Library website rebuilds, with no
change here.

`library/` is that snapshot: a copy of a published library, used by the tests
and as the fallback. Don't edit it here; refresh it with

```bash
python scripts/update_library.py           # copy the currently published library
python scripts/update_library.py --check   # is the snapshot current?
python scripts/update_library.py --from ../humeta-library   # a local checkout (unpublished changes)
```

The site builder in humeta-library uses this repository's `oem/` code (the
library reader, evidence profiles, and DataCite export), so changes there show up
on the Library website at its next build. The website used to be at
`https://stemedplus.github.io/HuMeta/`; that address now forwards each page to the
new one.

The portal runs at https://humeta.streamlit.app/ (`PORTAL_URL` in
`oem/vocab.py`); the Library pages link to it.

The portal's [privacy policy](PRIVACY.md) and [terms of service](TERMS.md) are
published at https://stemedplus.github.io/HuMeta/privacy/ and
https://stemedplus.github.io/HuMeta/terms/ (built by
`scripts/build_library_redirects.py`), and linked from the sidebar and from
the Google and ORCID sign-in screens (give these URLs when registering each app). Update them when what the portal collects or
publishes changes.

### Research measure catalog

Module 2 reads the versioned JSON catalog at
[`catalogs/measure_catalog.json`](catalogs/measure_catalog.json). Add one
reviewed instrument record per measure, using the field definitions and example
in [`catalogs/README.md`](catalogs/README.md). Module 2 matches catalog entries
to included variables, selected frameworks, and saved Module 1 subject areas,
then shows descriptions, evidence, citations, and license/terms for researcher
review. Keep the catalog empty until entries have verified sources; the app
does not establish instrument validity or permissions.

To add or revise catalog entries, edit the JSON file, validate it locally by
opening Module 2, then commit and push the catalog change with the app code.
No secrets setup is needed; deployments read the catalog file from the same
repository revision as `openscience.py`.

---

## 🤖 Community Recommendations
Signed-in researchers can recommend, from Module 2, theories and frameworks,
instruments, corrections, and analyses. Each arrives as a JSON file in
`suggestions/` of [humeta-library](https://github.com/stemedplus/humeta-library), on a
new branch with a pull request to its `main`. Proposed changes to the HuMeta
profile itself (Module 1) open as `proposal` issues in
[humeta-profile](https://github.com/stemedplus/humeta-profile). Maintainers review and merge accepted suggestions;
submissions do not update the app's built-in catalog automatically. Contributors
must confirm that their submission contains no confidential or identifying
information. Pull requests are public, so do not include participant information,
private study details, unpublished results, or other sensitive content.

Configure `GITHUB_PAT` as a fine-grained token limited to this repository,
[humeta-library](https://github.com/stemedplus/humeta-library), and
[humeta-profile](https://github.com/stemedplus/humeta-profile), with
Contents, Pull requests, and Issues: Read and write permissions. The token
is stored only in the Streamlit app's secrets and is not shown to researchers.
The app can only write to `suggestions/analyses/`
here, and to `suggestions/` in humeta-library (recommendations), and only on new
branches. Because the token itself could push to `main`, also turn on a branch
protection rule (or ruleset) for `main` in both repositories that requires a pull
request before merging, so nothing reaches `main` without a maintainer's approval.
GitHub organization policies may require an administrator to approve the token.

---

## 🗂️ Where data lives (no database)

| Data | Where it lives | Who can see it |
| --- | --- | --- |
| Study profile (Module 1) and variable plan (Module 2) | A project file (`*.humeta-project.json`) the researcher downloads and re-opens from the sidebar | Only the researcher — the app keeps no copy |
| Private datasets | In memory for the current browser session (Module 5) | Only the researcher; discarded on reload or when the session ends |
| Research data | Deposited by the researcher in the STEMEd+ Commons Library (Module 4 prepares the deposit) | As the depositor sets it: public, or restricted files with public metadata |
| Theory, instrument, correction, and analysis recommendations | `suggestions/` in humeta-library | Everyone, after a maintainer merges the pull request |
| HuMeta profile proposals | Issues in humeta-profile | Everyone, as soon as they are submitted |
| Research measure catalog | `catalogs/measure_catalog.json` | Everyone |

Researchers should keep project files in storage approved for their study
(for example, their institution's managed drive), since the file can contain
unpublished study details. Public study records belong in the STEMEd+ Commons
Library, where researchers deposit them with a DOI; the app publishes none itself.

---

## 🔐 Researcher sign-in (Google, ORCID)

Every module works without signing in. Signing in is required to submit items
for review (suggestions), and to send feedback
when `FEEDBACK_REQUIRES_SIGN_IN` is on, so that each submission is tied to a real
account. Researchers sign in with **Google** (including university Google
Workspace accounts) or **ORCID**, through Streamlit's built-in OpenID Connect
sign-in. Each provider set up in the secrets
gets its own button; a provider left out is simply not offered. Pull requests
show the submitter's display name and a short hashed account reference, never
an email address. ORCID doesn't share email addresses at all; it sends the
name and ORCID iD.

Set up the shared `[auth]` settings once, then each provider (each is free;
about 10 minutes). Every provider needs the redirect URI
`https://<your-app>.streamlit.app/oauth2callback` (add
`http://localhost:8501/oauth2callback` too for local testing).

**Google**

1. In [Google Cloud Console](https://console.cloud.google.com/), create a
   project, then open **APIs & Services → OAuth consent screen**. Choose
   **External**, fill in the app name and support email, and keep only the
   basic `openid`, `email`, and `profile` scopes.
2. Under **Audience**, click **Publish app** so it is "In production".
   (In "Testing" mode only the test users you list can sign in.) Apps that use
   only the basic scopes don't need Google's verification review.
3. Open **Credentials → Create credentials → OAuth client ID**, choose
   **Web application**, and add the redirect URI.
4. Copy the client ID and secret into `[auth.google]`.

**ORCID**

1. Signed in to your ORCID record, open
   [Developer tools](https://orcid.org/developer-tools) and register a
   **Public API** client: app name, website (the portal's address), a short
   description, and the redirect URI.
2. Copy the client ID (`APP-…`) and secret into `[auth.orcid]`. ORCID offers only
   the `openid` scope and expects the secret in the request body, so keep the
   `client_kwargs` shown below.

Without an `[auth]` section the app still runs; only submissions are disabled. An
older setup with Google's settings written directly in `[auth]` still works and
shows one Google button.

---

## ⚙️ Secrets Deployment Configuration

In Streamlit Community Cloud, open the app's **Settings → Secrets** and add:

```toml
# Fine-grained GitHub token limited to this repository, stemedplus/humeta-library, and stemedplus/humeta-profile:
# Contents: Read and write; Pull requests: Read and write; Issues: Read and write
# (Issues are for the feedback box here and for profile proposals in humeta-profile)
GITHUB_PAT = "your-fine-grained-token"
# Optional; defaults to stemedplus/HuMeta (feedback, published summaries and datasets)
GITHUB_REPO = "stemedplus/HuMeta"
# Optional; defaults to stemedplus/humeta-library (recommendations)
LIBRARY_GITHUB_REPO = "stemedplus/humeta-library"
# Optional; defaults to stemedplus/humeta-profile (profile proposals)
PROFILE_GITHUB_REPO = "stemedplus/humeta-profile"
# Optional: require sign-in to send feedback (for a pilot, or once the app is public)
# FEEDBACK_REQUIRES_SIGN_IN = true
# Optional: anonymous usage counts with GoatCounter (oem/usage.py; see PRIVACY.md). An API key with permission to
# record pageviews. Keep these above the first [section] line. Counting is off without the key.
# GOATCOUNTER_TOKEN = "your-goatcounter-api-key"
# GOATCOUNTER_SITE = "humeta"   # humeta.goatcounter.com (the default)

[auth]
redirect_uri = "https://<your-app>.streamlit.app/oauth2callback"
cookie_secret = "a-long-random-string"   # e.g. python -c "import secrets; print(secrets.token_urlsafe(32))"

# Include the providers you set up; each gets a "Sign in with ..." button.
[auth.google]
client_id = "xxxxxxxx.apps.googleusercontent.com"
client_secret = "..."
server_metadata_url = "https://accounts.google.com/.well-known/openid-configuration"

[auth.orcid]
client_id = "APP-XXXXXXXXXXXXXXXX"
client_secret = "..."
server_metadata_url = "https://orcid.org/.well-known/openid-configuration"
client_kwargs = { scope = "openid", prompt = "login", token_endpoint_auth_method = "client_secret_post" }
```

### The staging app

A second app, [humeta-staging.streamlit.app](https://humeta-staging.streamlit.app), runs the `staging` branch, so
maintainers can try a pull request or release candidate in a real deployment before it goes public (see
CONTRIBUTING.md, "Trying a change on the staging app"). Deploy it on Streamlit Community Cloud from this repository,
branch `staging`, main file `openscience.py`, and **add no secrets**. Sign-in and submitting stay off there.

### Sharing the app with testers

1. Deploy on Streamlit Community Cloud from this repository (main file `openscience.py`) and add the secrets above.
2. While the repository is private, the app is private too. Invite testers from the app's **Share** button by
   email; Streamlit lets them in with Google or a one-time emailed link. That only opens the app: to submit
   anything (or send feedback, with `FEEDBACK_REQUIRES_SIGN_IN`), they also sign in from the sidebar with
   Google or ORCID. No GitHub account is needed.
3. Testers use **Send feedback about this page** at the bottom of any page. Each message becomes a GitHub
   issue labeled `feedback`, with its kind (`feedback: confusing`, `feedback: bug`, …) and page
   (`page: module 2`, …). See them all at
   [issues labeled feedback](https://github.com/stemedplus/HuMeta/issues?q=label%3Afeedback).

For local development, put the same content in `.streamlit/secrets.toml`
(already git-ignored) and use `http://localhost:8501/oauth2callback` as the
redirect URI (it must also be listed in each provider's app registration).

Supabase is no longer used: remove `SUPABASE_URL`, `SUPABASE_KEY`, and
`APP_URL` from existing deployments' secrets.

---

## 🚀 Local Installation & Setup

1. **Clone the Repository:**
   ```bash
   git clone https://github.com/stemedplus/HuMeta.git
   cd HuMeta
   ```

2. **Install Dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Optional — configure secrets** in `.streamlit/secrets.toml` (see above) if
   you want to test sign-in and pull-request submissions.

4. **Launch the app:**
   ```bash
   streamlit run openscience.py
   ```

5. **Run the tests** (the same checks run on every pull request):
   ```bash
   pip install -r requirements-dev.txt
   python -m pytest -v                 # unit tests + opens every app page headlessly
   ruff check --select F,E9 openscience.py oem tests scripts
   ```

---

## 🧭 Project Structure

```text
openscience.py            Streamlit entry point: page config, sidebar, router
oem/                      Core logic with no Streamlit dependency
  library.py              Load instruments, items, constructs, scales, standard variables
  naming.py               Shared variable-naming rules
  codebook.py             Build and export codebooks (CSV / JSON)
  profile.py              HuMeta profile: records, validation, DataCite and ERIC exports
  vocab.py                Controlled vocabularies used by the forms
  app/common.py           Streamlit helpers shared by all pages
  app/pages/              One file per module, each with render()
library/                  Snapshot of the published HuMeta library catalogue (don't edit here)
scripts/update_library.py Refresh library/ from the published library
standard/humeta/          Copy of the pinned humeta-profile release (don't edit here)
humeta-profile.json       Which humeta-profile release the portal uses
scripts/update_profile.py Move standard/humeta/ to a humeta-profile release
tests/                    pytest suite, including an app smoke test
scripts/build_library_redirects.py  Forwards the old Library website address
```

New logic should go in `oem/` with tests in `tests/`; pages should stay thin and
call into it. See [CONTRIBUTING.md](CONTRIBUTING.md).

---

## 📜 Dependencies Checklist (`requirements.txt`)
```text
streamlit>=1.42.0
Authlib>=1.3.2
pandas>=2.0.0
numpy>=1.24.0
PyGithub>=2.1.0
matplotlib>=3.7.0
reportlab>=4.0.0
pingouin>=0.5.4
```

Module 5's statistics use `pingouin` (installed from `requirements.txt`). The
downloadable R script needs R with the `psych` package on the researcher's own
computer; the portal itself does not need R.

---

## 📄 License & Terms
The application code is licensed under the **GNU Affero General Public License, version 3 or (at your option) any later version** (AGPL-3.0-or-later); see [`LICENSE`](LICENSE). Other research institutions and education task forces are welcome to copy, modify, run, and redistribute this platform. If you distribute a modified version, or run a modified version as a service that others use over a network, you must make your modified source code available to its users under the same license.

Copyright (C) 2026 Julie C. Libarkin. Versions released before this change remain available under the MIT License.

The instrument library is developed at [stemedplus/humeta-library](https://github.com/stemedplus/humeta-library) and licensed separately: records are CC BY-SA 4.0, and each instrument's item text carries its own license. See [`library/LICENSE.md`](library/LICENSE.md) (the snapshot keeps that license).

The HuMeta profile itself is developed at [stemedplus/humeta-profile](https://github.com/stemedplus/humeta-profile) and licensed CC BY-SA 4.0; the copy in `standard/humeta/` keeps that license. The profile reuses third-party classifications and vocabularies, including the ANZSRC 2020 Fields of Research (CC BY 4.0, ABS and Stats NZ), TaDiRAH (CC0), and the DDI Alliance controlled vocabularies (CC BY 4.0). Their sources, licenses, and HuMeta's changes are listed in [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md).
