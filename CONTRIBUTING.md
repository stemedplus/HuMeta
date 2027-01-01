# Contributing to HuMeta

Thank you for helping build shared infrastructure for research in education, the social sciences, and the humanities.
You do not need to be a programmer to contribute: researchers who add or check
instrument records are as important as people who write code. **No coding?** Start at
[humeta.streamlit.app/?help](https://humeta.streamlit.app/?help) or pick a task labelled
[`no coding needed`](https://github.com/stemedplus/HuMeta/issues?q=is%3Aopen+label%3A%22no+coding+needed%22) ([in the HuMeta library catalogue too](https://github.com/stemedplus/humeta-library/issues?q=is%3Aopen+label%3A%22no+coding+needed%22)): 5–45 minutes each, most with no GitHub account.

By participating you agree to follow our [Code of Conduct](CODE_OF_CONDUCT.md).

## Ways to contribute

| You are… | You could… |
|---|---|
| A researcher | Recommend a theory, framework, or instrument (Module 2's **Suggest to the library** tab, no GitHub needed), add an instrument to the library, check a record's `needs_check` items against the source, report a confusing form, suggest a response scale or standard variable |
| A developer | Fix a bug, pick up a [`good first issue`](../../issues?q=is%3Aopen+label%3A%22good+first+issue%22), add tests, improve accessibility |
| A methodologist | Review evidence records, propose naming or codebook conventions, improve de-identification checks |
| A user | Try the app on a real study plan and [open an issue](../../issues/new/choose) describing what got in the way |
| Anyone with a GitHub account | [Answer another user's question](../../discussions/categories/q-a?discussions_q=is%3Aunanswered) in Discussions Q&A |

**You get credit, with or without GitHub.** Recommendations made in the portal, corrections, and feedback
that leads to a fix are credited, if you agree, on the HuMeta library catalogue website's
[Contributors page](https://stemedplus.github.io/humeta-library/contributors/), with your ORCID iD if you give
one. On GitHub, tick **List me on the HuMeta Contributors page** in your pull request or report: you are added
automatically once it is merged or fixed, and unticking it later takes you off. Reviews, workshop testing, and
other help are added there by maintainers.

See [ROADMAP.md](ROADMAP.md) for where the project is heading.

## Getting set up

The quickest way: [open HuMeta in GitHub Codespaces](https://codespaces.new/stemedplus/HuMeta?quickstart=1). It
installs everything and opens the portal in your browser, with nothing to install on your computer
(`.devcontainer/devcontainer.json`). To work on your own computer instead:

```bash
git clone https://github.com/stemedplus/HuMeta.git
cd HuMeta
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt -r requirements-dev.txt
streamlit run openscience.py
```

Before opening a pull request, run the same checks CI runs:

```bash
python -m pytest -v                       # unit tests + opens every app page headlessly
python -m pytest --cov=oem --cov-report=term   # the same, with test coverage (needs pytest-cov)
ruff check --select F,E9 openscience.py oem tests scripts
```

## How the code is organized

* `oem/` holds logic with **no Streamlit dependency** (`library.py`, `naming.py`,
  `codebook.py`, `vocab.py`). Put new logic here and test it in `tests/`.
* `oem/app/pages/` holds one file per app module, each with a `render()`
  function. Keep pages thin: they should collect input and call into `oem/`.
* `library/` is a snapshot of the published [HuMeta library catalogue](https://github.com/stemedplus/humeta-library); change the library there.

## Pull request workflow

1. Open or comment on an issue first for anything larger than a small fix, so
   effort isn't duplicated.
2. Create a branch from `main` (forks welcome).
3. Keep each pull request focused on one change, with tests for new logic.
4. Fill in the pull request template. CI must pass.
5. A maintainer reviews. Changes to `library/` content also need a check of
   the cited sources.

Commits should describe *why* a change was made. We use squash merges.

### Trying a change on the staging app

The public portal runs `main`. A second app, **https://humeta-staging.streamlit.app**, runs the `staging` branch,
so maintainers can try a pull request or a release candidate in a real deployment before it goes public. Use it for
changes the tests and screenshots can't fully show: new pages, uploads, downloads, layout on phones, or a new
release of the HuMeta profile.

1. Actions tab → **Put on staging** → Run workflow, giving a pull request number, a branch name, or a tag.
2. Wait a few minutes for the staging app to update, then try the change there. Comment on the pull request with
   what you checked.
3. When you're done, run **Put on staging** again with `main`.

Only people with write access can run the workflow. The staging app has **no secrets**, so signing in and
submitting items for review are off there: code that hasn't been reviewed never runs next to a credential.
Contributors without write access can run any branch themselves in GitHub Codespaces.

## Picking up an issue

We assign issues so two people don't do the same work. The rules are simple:

1. **Comment `/take` on the issue.** A bot assigns it to you straight away if it's free and you're within
   the limits below, or explains why not. Comment `/drop` to give it back. Only `good first issue` and
   `help wanted` issues can be taken this way; for anything else, comment that you'd like to work on it
   and a maintainer will reply, usually within 3 days.
2. **One at a time to start.** Until you've had a pull request merged here, you hold one issue at a
   time. After that, up to three.
3. **14 days to show progress.** A draft pull request or a short progress comment counts. If an issue
   is quiet for 14 days we'll check in, and after 7 more days we'll open it up to others. You're
   welcome to pick it up again later.
4. **A pull request without assignment is still welcome.** If no one else is assigned, we'll assign
   you and review it. If someone else is assigned, they keep priority for their 14 days.
5. **Some issues stay with maintainers:** design decisions, the instrument library's records, privacy
   and de-identification, and workflow files in `.github/`, unless the issue says otherwise.
6. **`no coding needed` issues aren't assigned.** Anyone can do them, and more than one answer helps.

We aim to reply to a request or a new pull request within 3 days, and to review within a week. If
you haven't heard from us by then, a friendly nudge in the comments is welcome.

## Using AI tools

You're welcome to use AI coding assistants. HuMeta itself was built with help from one. What matters is that you stand behind your pull request:

- **Understand every change.** Be ready to explain any line and answer review questions in your own words.
- **Run the checks yourself** (`python -m pytest -v` and ruff) and try the change in the app before opening the pull request.
- **Keep it focused** on one issue. AI tools tend to change more than asked; trim anything the issue didn't call for.
- **Check facts and sources.** Metadata standards, instrument details and citations must be right; don't rely on an AI's account of them.
- **Say so if it helped substantially**, with a line in the pull request description. It doesn't count against you; it helps us review.

We may close pull requests whose author can't explain or maintain the changes, however polished they look.

## Decisions we've made

When a review settles a question, we record it here so the next person doesn't trip on it. Follow
these in new work; if you think one should change, open an issue.

| Decision | Why | Settled in |
|---|---|---|
| New logic goes in `oem/` with tests in `tests/`; pages in `oem/app/pages/` only collect input and call into `oem/` | Logic can be tested without Streamlit | Project setup |
| Instrument records are changed in [humeta-library](https://github.com/stemedplus/humeta-library), never in `library/` here | `library/` is a snapshot copied from there | Project setup |
| Text in the app is written for researchers, not developers: plain words, no jargon | Most users are education, social science, or arts & humanities researchers | Project setup |

## Recommending theories, frameworks, and instruments

The easiest way is in the app: **Module 2 → Suggest to the library**, then choose
a theory or framework, an instrument, or a correction. You sign in, fill in a
short structured form, and the app opens a pull request for review. You don't
need a GitHub account. The pull request opens in the
[HuMeta library catalogue](https://github.com/stemedplus/humeta-library) (analysis
recommendations open here, in `suggestions/analyses/`). People who use GitHub
can use the library's issue forms instead, from the
[Library website's Recommend page](https://stemedplus.github.io/humeta-library/recommend/).

## Contributing to the instrument library

The library has its own repository,
[humeta-library](https://github.com/stemedplus/humeta-library); see its
[CONTRIBUTING.md](https://github.com/stemedplus/humeta-library/blob/main/CONTRIBUTING.md).
`library/` here is a snapshot of the published library: don't edit it here
(refresh it with `python scripts/update_library.py`).

## Data and privacy rules (important)

This project deals with human-subjects research. Contributions, issues,
pull requests and test fixtures must **never** contain participant data,
identifiable information, unpublished results, or confidential study details,
not even "fake" data copied from a real dataset. Use the synthetic data
helpers in the app or write obviously artificial values.

If you find sensitive information anywhere in the repository, do not open a
public issue; follow [SECURITY.md](SECURITY.md).

## Security for contributors

HuMeta is used to describe studies about people, so a careless change can expose
someone. Three habits keep contributions safe:

* **Never commit credentials.** No passwords, API keys, tokens, `secrets.toml`
  files or private keys, in code, tests, examples, screenshots or issue text.
  The app runs without secrets in development and in GitHub Codespaces; if a
  change seems to need one, say so in the pull request and a maintainer will
  help. If you commit a credential by mistake, tell a maintainer privately
  ([SECURITY.md](SECURITY.md)) right away: deleting it in a later commit is not
  enough, because it stays in the history. GitHub's push protection also blocks
  many credentials before they're pushed.
* **Keep participant data out of examples,** as the section above says. Use the
  synthetic data helpers or obviously made-up values, and check screenshots and
  uploaded files, not only code.
* **Check a new dependency before adding it.** Every package you add runs
  inside HuMeta, so:
  * prefer the standard library or a package HuMeta already uses;
  * check that the package is actively maintained, widely used, and licensed
    compatibly with AGPL-3.0;
  * copy its exact name from its official page on PyPI: look-alike names
    (`reqeusts` for `requests`) are a common way to slip in malicious code;
  * add it to `requirements.txt` with a minimum version, and say in the pull
    request why it's needed.

  Dependabot and CodeQL check dependencies and code on every pull request, but
  they can't judge whether a new package is trustworthy: reviewers will ask.

Report anything that looks like a vulnerability privately, as
[SECURITY.md](SECURITY.md) describes, never in a public issue.

## Licensing of contributions

Code contributions are licensed under the project's
[AGPL-3.0-or-later](LICENSE) license (inbound = outbound): by submitting a pull
request you confirm you have the right to contribute the code under that
license. Library content contributions are CC BY-SA 4.0 as described above.

## Getting help

Ask in [Discussions Q&A](../../discussions/categories/q-a), where users and contributors
answer each other; the **Stuck?** links at the bottom of each page of the portal open a question
already tagged with that module. Anyone can answer: when a reply solves your question, click
**Mark as answer** so the next person finds it. For a bug, [open an issue](../../issues/new/choose).
Maintainers aim to respond within a week.
