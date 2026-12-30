# Governance

HuMeta is an early-stage open-source project run by
[STEMEd+ Commons](https://stemedplus.org/), its managing organization. This
document describes how decisions are made today and how governance is expected
to grow as the community does. It will be revised with contributors' input.

## Managing organization

STEMEd+ Commons runs HuMeta: it hosts the project under the
[stemedplus](https://github.com/stemedplus) GitHub organization, and its
[governance group](https://stemedplus.org/governance/) oversees HuMeta until
HuMeta has its own steering committee (see Planned evolution). The STEMEd+
governance group reviews major plans, such as grant proposals that commit the
project, and changes to this document. Day-to-day decisions stay with HuMeta's
maintainers, as described below.

As the managing organization, STEMEd+ Commons is responsible for coordinating
HuMeta's developers and contributors, supporting and training its users,
keeping the software and its records secure and reliable, maintaining this
governance, and planning for HuMeta's long-term sustainability.

## Roles

* **Users**: researchers, students, and others who use the app or library.
* **Contributors**: anyone who opens an issue, submits a pull request, reviews,
  or adds library content.
* **Library curators**: contributors trusted to review and merge
  instrument-library records (checking sources, licenses, and `needs_check`
  items).
* **Maintainers**: contributors with merge rights to the code; they review pull
  requests, triage issues, and cut releases.
* **Project lead**: currently the founding maintainer, who sets direction and
  resolves disputes until a steering committee is formed, with oversight from
  the STEMEd+ governance group.

Current maintainers are listed in [`.github/CODEOWNERS`](.github/CODEOWNERS).

## How decisions are made

* Day-to-day changes are decided in pull requests by **lazy consensus**: if a
  maintainer approves, CI passes, and no one objects within a reasonable time,
  the change is merged.
* Larger changes (data model, naming rules, licensing, privacy behavior,
  anything affecting how research data are handled) are proposed in an issue
  labeled `proposal` and left open for comment for at least **14 days**.
* Changes to the HuMeta profile itself (elements, vocabularies, crosswalks)
  are proposed and released in its own repository,
  [humeta-profile](https://github.com/stemedplus/humeta-profile); `standard/humeta/`
  here is a copy of a release and is not edited directly.
* Changes to library vocabularies that would rename existing variables or
  codes are not allowed once data may exist; add a new entry instead.
* If consensus cannot be reached, the project lead decides and records the
  reasoning in the issue.
* **The roadmap.** [ROADMAP.md](ROADMAP.md) sets HuMeta's priorities. Anyone
  can suggest a change in an issue; adding, dropping, or reordering a priority
  is a larger change (a `proposal` issue, open at least 14 days). Maintainers
  review the roadmap at least once a year and share it with the STEMEd+
  governance group.
* **Releases and security.** Maintainers merge changes and cut releases.
  Changes reach `main` only through reviewed pull requests with passing checks.
  Vulnerabilities are reported and fixed as described in
  [SECURITY.md](SECURITY.md).

## Licensing

The portal's code is under the GNU AGPL v3.0 or later ([LICENSE](LICENSE)).
The HuMeta profile is under CC BY-SA 4.0 in
[humeta-profile](https://github.com/stemedplus/humeta-profile), and HuMeta
Library records are under CC BY-SA 4.0 (see the library's
[LICENSE.md](https://github.com/stemedplus/humeta-library/blob/main/LICENSE.md)).
Contributors agree that their contributions are released under these
licenses. Changing a license is a larger change (a `proposal` issue, open at
least 14 days) and also needs the STEMEd+ governance group's approval.

## Construct mappings

Which instruments measure which constructs, and how a theory's constructs link
to the shared construct list, will be decided by a **governance committee**,
not by one person. Until the committee is formed, every mapping in the library
is marked `provisional`. Researchers always decide whether an instrument fits
their own construct; the library shows mappings as candidates with their
status. Recommendations are reviewed in the library's repository; see
[humeta-library's suggestions/README.md](https://github.com/stemedplus/humeta-library/blob/main/suggestions/README.md).

## Contributor ladder

Anyone can move up the ladder; each step adds responsibility and, where noted,
access. Ask a maintainer if you are interested in a step.

| Role | What you do | How you get there | Access |
| --- | --- | --- | --- |
| User | Use the portal or the library catalogue; report problems | Nothing needed | None |
| Contributor | Open issues and pull requests, suggest catalogue records, review others' work, answer others' questions in Discussions | One accepted issue, pull request, or catalogue suggestion, or one reply marked as the answer in Discussions Q&A | None: you work in your own copy |
| Library curator | Review and merge catalogue records, checking sources and licenses | At least 5 accepted library contributions over at least 3 months; nominated by a curator or maintainer; no objection from the others within 14 days | Write access to humeta-library, with two-factor sign-in |
| Maintainer | Review and merge code, cut releases, handle security reports | At least 5 merged pull requests and 5 reviews over at least 3 months; nominated by a maintainer; no objection from the others within 14 days | Write access to the HuMeta repositories, with two-factor sign-in |
| Steering committee member | Make technical and scientific decisions and set the roadmap (see Planned evolution) | Elected by contributors and users for a user or contributor seat, or chosen with the STEMEd+ governance group for the ethics and privacy seat | No extra access |

Until the steering committee is formed, the project lead and the maintainers
fill its role, and a nomination needs no objection from the existing curators
and maintainers.

**Stepping down.** Anyone can step down at any time and become **emeritus**:
listed with thanks, with access removed. **Inactivity:** curators and
maintainers with no activity for 12 months are asked whether they want to
continue; if not, or with no reply within 30 days, they become emeritus. The
quarterly access review in [SECURITY.md](SECURITY.md) applies this. Emeritus
members can return by asking; access comes back once a maintainer confirms.

## Planned evolution

As outside contributors and partner institutions join, the project intends to
form a **HuMeta steering committee** (including researchers from several
institutions and at least one member focused on research ethics and data
privacy), working within STEMEd+ Commons. It will have a scientific lead (the
profile, the library catalogue's constructs and evidence, research ethics) and
a technical lead (code, releases, security), and seats elected by users and
contributors. When it grows past seven members, or either area has a standing
workload, it may form a separate scientific board and technical committee. The committee's charter will be
drafted with the STEMEd+ governance group and proposed for public comment like
any larger change. Once it is formed, the steering committee takes over the
project lead's role in resolving disputes, and STEMEd+ Commons remains HuMeta's
managing organization.

## Code of Conduct

HuMeta follows the STEMEd+ Code of Conduct ([CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)).
Conduct reports go to STEMEd+ Commons, not to HuMeta's maintainers, so that the
people who review and merge HuMeta's work never judge reports about themselves
or each other. Anyone named in a report, or with a conflict of interest, steps
aside from handling it, including any decision about consequences.

## Contact

Project lead: Julie C. Libarkin (GitHub [@JLib271](https://github.com/JLib271)).
Conduct concerns: the STEMEd+ Commons contact form,
https://stemedplus.org/contact-us/ (see [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)).
Security or privacy issues: GitHub's private vulnerability reporting (see
[SECURITY.md](SECURITY.md)).
