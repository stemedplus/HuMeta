# Security and Privacy Policy

HuMeta supports human-subjects research, so we treat **privacy
exposures** (for example, identifiable participant information appearing in a
published dataset or in the repository's history) as security issues, in
addition to ordinary software vulnerabilities.

## Reporting a problem

**Please do not open a public issue.** Instead, use GitHub's private
vulnerability reporting: go to the repository's **Security** tab and choose
**Report a vulnerability**. You can also use the private contact listed in
[GOVERNANCE.md](GOVERNANCE.md#contact).

Please include what you found, where (file, commit, page, or URL), and how to
reproduce it. For privacy exposures, describe the location but **do not copy
the sensitive information into your report.**

## What to expect

* Acknowledgement within **3 business days**.
* An initial assessment within **10 business days**.
* For privacy exposures, we will remove the content from the live app and
  repository as quickly as possible and, where needed, rewrite repository
  history and contact affected data contributors. Copies made by others before
  removal cannot be recalled.
* We will credit reporters who wish to be credited once a fix is released.

## Supported versions

Only the current `main` branch and the deployed app are supported.

## Scope

This policy covers the HuMeta Portal (this repository and the deployed app),
the HuMeta profile ([humeta-profile](https://github.com/stemedplus/humeta-profile)),
and the HuMeta library catalogue ([humeta-library](https://github.com/stemedplus/humeta-library)
and its website). All three are run by STEMEd+ Commons in the
[stemedplus](https://github.com/stemedplus) GitHub organization (see
[GOVERNANCE.md](GOVERNANCE.md)), and each accepts private vulnerability reports.

## Access

* Every member of the `stemedplus` organization must use two-factor sign-in,
  with secure methods only (authenticator apps, passkeys, security keys, or the
  GitHub mobile app; not text-message codes).
* Access follows least privilege: contributors work through pull requests from
  their own copies and hold no write access; triage rights go to people who sort
  issues; write and release rights go only to maintainers.
* Maintainers review every account's access each quarter and whenever someone's
  role changes, and remove access that is no longer needed.
* The app's credentials (its GitHub token, the sign-in keys for Google and
  ORCID, and the token for anonymous usage counts) are stored only in the
  hosting service's secrets, never in the repositories.
* The GitHub token is a fine-grained token limited to the three HuMeta
  repositories (this one, humeta-library and humeta-profile) and to the
  permissions the app needs to open issues and pull requests for reviewed
  submissions. It is replaced at least once a year, and at once if it may have
  been exposed.
* Automated workflows use only their own short-lived token, with the permissions
  each one declares; they use no stored secrets.

## Changes and releases

* Changes reach `main` in all three repositories only through pull requests.
  On this repository the tests must pass before merging.
  Once the project has more than one maintainer, a pull request also needs an
  approving review from someone other than its author.
* Workflows from first-time contributors run only after a maintainer approves
  them, and workflows triggered by comments always run the code on `main`.
* The staging app, where maintainers try pull requests before merging, has no
  secrets: code that hasn't been reviewed never runs next to a credential.
* Workflow actions are pinned to exact commits, and Dependabot proposes updates
  as reviewed pull requests.
* Library records must pass the library's JSON schema before they are published.
  The HuMeta profile is released as tagged versions, and the portal moves to a
  new profile release only through a reviewed update.
* Releases are tagged from `main` with release notes. The **Release files**
  workflow attaches the source code, a software bill of materials (CycloneDX:
  every Python package at its installed version), and SHA-256 checksums to each
  release, and GitHub signs a build provenance attestation for every file. Check
  a download with `gh attestation verify <file> --repo stemedplus/HuMeta`.
  Signed tags are still to come.

## Finding and fixing vulnerabilities

* Dependabot checks Python packages and workflow actions weekly and opens
  security updates when an advisory is published.
* CodeQL scans pull requests made from branches of this repository, every
  change to `main`, and the whole code base weekly; alerts from changes
  contributed from forks are caught when they reach `main`.
* Secret scanning with push protection blocks credentials before they are pushed.

We aim to deploy fixes within these times of confirming a problem:

| Severity | Fix deployed within |
| --- | --- |
| Critical, or any exposure of participant information | 2 days (exposed content is removed first) |
| High | 7 days |
| Medium | 30 days |
| Low | the next release |

## If something goes wrong

1. Contain it: take exposed content offline, revoke or replace any credential
   that may be affected, and pause automated publishing if needed.
2. Assess what was affected and since when, using the repositories' history and
   the organization's audit log.
3. Fix it through a reviewed pull request (rewriting history where privacy
   requires it) and redeploy.
4. Tell the people affected, and the reporter, what happened and what changed.
5. Record what we learned and update this policy if needed.

## Backups and continuity

HuMeta keeps almost nothing that exists in only one place, so recovering from a lost account, host or service
means redeploying, not restoring.

| What | Where it lives | If it's lost |
| --- | --- | --- |
| Code, library records, the HuMeta profile, documentation | The three public GitHub repositories, with full history | Restore from any clone, a release archive, or Software Heritage |
| Each release | Its GitHub release (source archives, SBOM, checksums, signed provenance) and a deposit with its own DOI in the STEMEd+ Commons Library | Download it from either |
| The running portal | Streamlit Community Cloud, built from `main`; it stores no user data | Redeploy from `main`, or run the Dockerfile on another host |
| The library catalogue website | GitHub Pages, rebuilt daily from humeta-library | Rebuild with the Site workflow |
| Researchers' studies and data | Their own deposits, with DOIs, in the STEMEd+ Commons Library; project files kept by the researchers | Not held by HuMeta |
| The app's credentials | The hosting service's secrets only | Issue new ones (see "Access"); none are needed to recover the code |

* **Archived copies.** [Software Heritage](https://www.softwareheritage.org/) archives public GitHub repositories.
  Maintainers ask it to save the three repositories ("Save code now") after each release.
* **Releases with DOIs.** After each tagged release, a maintainer deposits the release's source archive, SBOM and
  checksums in the STEMEd+ Commons Library as a new version of the HuMeta software record. Each release then has its
  own DOI, and every version is listed under one record. This is done by hand, so no repository holds a credential for
  the Library.
* **Accounts.** The `stemedplus` GitHub organization keeps at least two owners, so losing one account doesn't lock
  the project out. Hosting and analytics accounts are tied to a project address, not a personal one.
* **Monitoring.** The uptime check opens an issue when the portal stops answering and closes it when it's back.
  Weekly checks confirm that the Docker image still builds and starts.
* **Moving hosts.** If Streamlit Community Cloud is unavailable or no longer suitable, the portal runs from the
  Dockerfile on any server, such as a university or cloud host, with the same secrets file. Sign-in needs only its
  redirect address updated.

## Privacy practices

* Private study plans and datasets are never stored by the app: plans live in
  researcher-kept project files and uploaded datasets are held in memory for a
  single session.
* Research data are deposited by researchers directly in the STEMEd+ Commons
  Library, never through the portal.
* Sign-in uses OpenID Connect; the app publishes only a hashed account
  reference, never an email address.

We follow guidance from the [OpenSSF](https://openssf.org/) and welcome
suggestions for improving these practices.
