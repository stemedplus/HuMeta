# HuMeta: The Social Science, Humanities, and Education Study Metadata Profile

**Version:** 1.0.0-draft.6 · **Status:** Draft for community comment · **Namespace prefix:** `humeta`

The HuMeta profile is a shared way to describe research studies
and the data, instruments, and records they produce across the social
sciences, the humanities, and education. Researchers fill it in themselves,
from study design onward. It adds what general-purpose repository metadata
leaves out:

* **Research field and discipline**: disciplines from the ANZSRC 2020 Fields
  of Research (236 divisions and groups), each mapped to the OECD Fields of
  Science that DataCite uses, so studies can be found across fields
* **Constructs measured**, linked to a shared, defined construct vocabulary
  where one fits, or named by the study
* **People and place**: whether people take part (directly, indirectly, or not
  at all), who they are, and where
* **Sources**: texts, archives, images, artworks, media, online content,
  objects, and existing datasets, with their time period and rights status
* **Evidence type**: study design, data collection and analysis methods
  (quantitative, qualitative, interpretive, and computational), and
  measurement (validity and reliability) evidence
* **Consent and access**: human-subjects review, consent for participation and
  for data sharing, identifiability, sensitivity, access level, and practices
  for public online data
* **CARE**: whether the resource involves Indigenous data and how Indigenous
  authority to control those data is exercised

The profile has a **core**, which applies to every study, and optional **field
modules** for what is specific to a field. There are three, each a starting
point to be developed with researchers in that field:

* **Education**: learners' education levels (UNESCO ISCED 2011), institution
  types, and instructional settings.
* **Social Science**: the social sciences already have a full metadata
  standard, DDI. This module does not duplicate it. It records a few
  study-level details using DDI-Codebook's own elements (kind of data from the
  DDI KindOfData vocabulary; universe, smallest geographic unit, response rate,
  weighting) and links to the study's full DDI documentation, for example at
  ICPSR, the CESSDA Data Catalogue, the UK Data Service, or a Dataverse. What
  HuMeta adds is the link from constructs and measures to theory. The ELSST
  thesaurus for topics is a planned addition.
* **Arts and Humanities**: research activities from TaDiRAH (the Taxonomy of
  Digital Research Activities in the Humanities, DARIAH), the works, creators,
  or objects studied, the languages of the sources, and editorial or encoding
  standards such as TEI. Sources, their period, holdings, and rights are in
  the core.

Where a social-science standard already exists, the profile uses it: units of
analysis and sampling follow the **DDI Alliance controlled vocabularies**, and
collection modes, designs, and source types map to them, so the same terms
work in education, social science, and humanities records.

Every record also carries standard citation metadata, and the profile defines
crosswalks to **DataCite Metadata Schema 4.7**, **DDI-Codebook**, the
**ICPSR Metadata Schema**, and the **ERIC Thesaurus**, with alignments to
DDI-Lifecycle, Dublin Core, schema.org, and other standards, so records work
with DOI registration, repositories, and indexes that people already use.

The profile began as the STEMEd+ Metadata Application Profile for STEM
education research. Its education-specific elements are now the Education
module.

## This repository

This repository is the home of the HuMeta profile, kept separate from the
software that implements it so the standard has its own versions, releases,
and public comment.

* **Versions.** Each release is a tag, such as `v1.0.0-draft.1`, with a
  GitHub release and a [CHANGELOG](CHANGELOG.md) entry. `main` holds the
  next version in progress; cite and implement a tagged release.
* **Comment or propose a change** by opening an
  [issue](https://github.com/stemedplus/humeta-profile/issues/new/choose).
  Proposals stay open for at least 14 days of comment. See
  [CONTRIBUTING.md](CONTRIBUTING.md).
* **Implementations use a released version.** The
  [HuMeta Portal](https://github.com/stemedplus/HuMeta) keeps a copy of one
  release in its `standard/humeta/` folder and records which one in its
  `humeta-profile.json`; it moves to a new release by pull request.
* **Generated files** are built by the HuMeta Portal's reference
  implementation:
  `python HuMeta/scripts/build_profile_artifacts.py --profile-dir .`.
  The Check workflow fails if they are out of date.

## Contents of this repository

| File | What it is |
|---|---|
| `profile.json` | **Source.** Element definitions, obligations, DataCite mappings, rules |
| `vocabularies.json` | **Source.** Controlled vocabularies with permanent term codes and ERIC mappings |
| [`constructs.json`](https://github.com/stemedplus/humeta-library/blob/main/constructs.json) in the [HuMeta library catalogue](https://github.com/stemedplus/humeta-library) | **Source.** The construct vocabulary (shared with the instrument library) |
| [`elements.md`](elements.md) | Readable reference for every element, rule, and vocabulary (generated) |
| `schema/humeta-record.schema.json` | JSON Schema for records (generated) |
| `crosswalks/datacite-4.7.csv` | Element-to-DataCite crosswalk (generated) |
| `crosswalks/alignments.csv` | Every element's alignment to DataCite, Dublin Core, schema.org, ERIC and other standards, with match type (generated) |
| `crosswalks/icpsr.csv` | Two-way crosswalk with the ICPSR Metadata Schema: every element's ICPSR match or none, then ICPSR elements with no HuMeta match (generated) |
| `crosswalks/ddi.csv` | Vocabulary terms mapped to DDI controlled vocabularies, OECD Fields of Science, ISCED, and RightsStatements.org (generated) |
| `crosswalks/eric.csv` | Vocabulary-to-ERIC descriptor crosswalk with verification status (generated) |
| `crosswalks/eric_descriptor_status.json` | Which ERIC descriptors have been verified, and how |
| `examples/` | Example record with its DataCite JSON and XML (fictional study) |
| `stemedplus_disciplines.json` | **Copy** of the STEMEd+ disciplines (ids, labels, definitions, matching words, and the HuMeta discipline terms each corresponds to) that the STEMEd+ Commons boards build from. The source is [stemedplus-theme](https://github.com/stemedplus/stemedplus-theme); the Check workflow fails if this copy differs from it. Schema in `schema/stemedplus_disciplines.schema.json` |
| `endorsement/` | Process and materials for community endorsement of version 1.0 |
| `CHANGELOG.md` | Version history |

Generated files are rebuilt with HuMeta's `scripts/build_profile_artifacts.py`
(see [CONTRIBUTING.md](CONTRIBUTING.md)); CI fails if they are out of date.

## 1. Scope

The profile describes **resources** produced or used in research in the
social sciences, humanities, and education: datasets, instruments, study
registrations, and related texts and software. With the Education module it
covers formal education (early childhood through doctoral, using ISCED 2011
levels, plus adult and workforce education), informal and public learning
(museums, science centers, community and out-of-school programs), and research
with educators. It describes resources; it does not contain participant data.

The core works for studies with people (surveys, interviews, observation,
tests, creative work), studies about people who do not take part (records,
public online posts), and studies of texts, artworks, objects, and other
sources with no participants. A study's research fields are recorded in a
shared element (`study.fields`) rather than by choosing a separate profile,
because many studies cross fields: an education study may analyze students'
photographs or artworks, as humanities research does, and a communication
study may use both surveys and close reading.

The core was first written for education research and was broadened in
1.0.0-draft.1 for the social sciences and humanities. Reviewers from those
fields are invited to propose further terms.

## 2. Record structure and conformance

A HuMeta record is a JSON object with these parts:

* `resource`: citation metadata aligned with DataCite (title, creators with
  ORCID iDs, publisher, publication year, resource type, identifier,
  description, keywords, language, license, funding, collection dates,
  geography, related resources)
* `study`: the core elements, grouped as `design`, `constructs`,
  `discipline`, `population`, `context`, `evidence`, `ethics`, and `care`
* one key per field module: `education` (`education_levels`,
  `undergraduate_levels`, `institution_types`, `modality`,
  `learning_environments`, `pedagogy`), `social_science` (`kind_of_data`,
  `universe`, `geographic_unit`, `response_rate`, `weighting`, `ddi_record`),
  and `humanities` (`research_activities`, `objects_of_study`,
  `source_languages`, `editorial_standards`). A key is `null` or absent when
  the module is not used.

A record **conforms** to version 1.0 of the profile when it (1) validates
against `schema/humeta-record.schema.json`, (2) includes every mandatory
(M) element and every mandatory-if-applicable (MA) element whose condition
holds, and (3) triggers no rule of severity *error*. A module's mandatory
elements are mandatory only in records that include that module. Warnings do not prevent
conformance but should be reviewed. The reference implementation of these
checks is `oem/profile.py` (`validate()`).

### Obligations

| Code | Meaning |
|---|---|
| M | Mandatory: every record |
| MA | Mandatory if applicable: required when its condition holds |
| R | Recommended |
| O | Optional |

### Element summary

| Element | Obl. | Vocabulary |
|---|---|---|
| `resource.title`, `.creators`, `.publisher`, `.publication_year` | M | DataCite |
| `resource.resource_type` | O | DataCite resourceTypeGeneral; chosen at DOI export, not part of the study description |
| `study.fields` | M | `research_field` (OECD FOS) |
| `study.discipline` | R | `discipline` (ANZSRC 2020 FoR divisions and groups, with OECD FOS codes) |
| `study.constructs` | MA (instruments; datasets with direct participants) | construct vocabulary, or a study-specific name |
| `study.design.unit_of_analysis`, `.sampling_procedure` | O | DDI AnalysisUnit, DDI SamplingProcedure |
| `study.population.human_participants` | M | `human_participants` (direct / indirect / none) |
| `study.population.participant_roles` | MA (people take part directly or indirectly) | `participant_role` |
| `study.population.description`, `.sample_size` | R | |
| `study.context.locale` | R | `locale` (US NCES locale types) |
| `study.evidence.study_designs` | MA (datasets, study registrations) | `study_design` |
| `study.evidence.measurement_evidence` | O | `measurement_evidence` |
| `study.evidence.data_collection_methods` | R | `data_collection_method` (mapped to DDI ModeOfCollection) |
| `study.evidence.analysis_methods` | R | `analysis_method` |
| `study.sources.types` | MA (no participants) | `source_type` (mapped to DDI GeneralDataFormat / DataSourceType) |
| `study.sources.description`, `.rights` | R | `source_rights` |
| `study.sources.holdings`, `.time_period` | O | |
| `study.ethics.human_subjects_review`, `.consent_for_sharing`, `.identifiability`, `.access_level` | M | see vocabularies |
| `study.ethics.consent`, `.sensitivity_flags` | R | `consent`, `sensitivity_flag` |
| `study.ethics.online_data` | MA (online sources or platform data) | `online_data_practice` |
| `study.care.indigenous_data` | M | `indigenous_data` |
| `study.care.governance`, `.statement` | MA (Indigenous data) | `indigenous_governance` |
| `study.care.local_contexts_project`, `.local_contexts_labels` | O | Local Contexts |
| **Education module** | | |
| `education.education_levels` | M (in the module) | `education_level` (ISCED 2011) |
| `education.undergraduate_levels` | O | `undergraduate_level` |
| `education.institution_types` | R | `institution_type` |
| `education.modality`, `.learning_environments`, `.pedagogy` | R / R / O | `modality`, `learning_environment`, `pedagogy` |
| **Social Science module** | | |
| `social_science.kind_of_data` | O | `kind_of_data` (DDI KindOfData 1.0.0) |
| `social_science.universe`, `.geographic_unit`, `.response_rate`, `.weighting` | O | DDI-Codebook `universe`, `geogUnit`, `respRate`, `weight` |
| `social_science.ddi_record` | O | link to the study's DDI documentation |
| **Arts and Humanities module** | | |
| `humanities.research_activities` | O | `tadirah_activity` (TaDiRAH 2.0.3) |
| `humanities.objects_of_study`, `.source_languages`, `.editorial_standards` | O | |

Full definitions, cardinalities, and DataCite mappings are in
[`elements.md`](elements.md).

## 3. Responsible-sharing rules

The profile encodes rules that connect consent, identifiability, review, and
Indigenous data governance to the access level a record declares:

| Rule | Severity | Requirement |
|---|---|---|
| R1 | error | Datasets and instruments list at least one construct measured |
| R2 | error | Datasets and study registrations list at least one study design |
| R3 | — | Retired: measurement evidence is recorded with the instrument in the library |
| R4 | error | Open access requires de-identified, anonymous, aggregate, synthetic, or non-participant data |
| R5 | error | Open access requires consent for broad sharing (or no human-subjects data) |
| R6 | error | No open or registered access while human-subjects review is not assessed or pending |
| R7 | error | Indigenous data require a governance arrangement and a CARE statement |
| R8 | error | Indigenous data may be open only under a community agreement or tribal review approval |
| R9 | warning | Education records (US FERPA): confirm institutional review before sharing |
| R10 | warning | Indigenous data status unknown |
| R11 | warning | A specific community or tribal college is involved: confirm Indigenous data status |
| R12 | warning | Direct identifiers must be removed before sharing |

These rules check consistency of what a researcher reports. They are not an
IRB, US FERPA, or other legal determination, and they do not replace review by an
institution or by Indigenous nations and communities.

## 4. CARE and Indigenous data governance

The `care` elements implement the CARE Principles for Indigenous Data
Governance (Collective benefit, Authority to control, Responsibility, Ethics;
Carroll et al., 2020). They ask whether a resource involves Indigenous data,
how Indigenous authority to control those data is exercised, and for a
statement of collective benefit and responsibility. They can point to
Local Contexts Traditional Knowledge or Biocultural Labels and Notices applied
by the community. Following CARE means deferring to Indigenous-led governance;
the profile records that governance but does not substitute for it. Revisions
to these elements should be made with Indigenous data governance experts.

## 5. Vocabularies

Vocabularies are in `vocabularies.json` and the construct vocabulary is in the
HuMeta library catalogue's
[`constructs.json`](https://github.com/stemedplus/humeta-library/blob/main/constructs.json). Rules for maintaining them:

* Term codes are **permanent**. A code is never renamed or reused; a term that
  is no longer needed is marked deprecated in a later version.
* Each term has a label and, where applicable, ERIC descriptors, a DDI
  controlled-vocabulary code (`ddi`: vocabulary, code, match), an OECD Fields
  of Science code (`fos`), an ISCED level (`isced`), or a RightsStatements.org
  statement (`rs`). `crosswalks/ddi.csv` lists every DDI and FOS mapping.
* Vocabularies follow established standards where they exist; for example,
  measurement evidence uses the sources of validity evidence in the
  *Standards for Educational and Psychological Testing*.

## 6. Crosswalks

### Alignments

Every element in `profile.json` lists the standards it corresponds to, under
`alignments`, each with a match type: **exact** (same meaning), **close**
(≈, similar enough to map with care) or **related** (~, overlapping but not
interchangeable). Elements marked `HuMeta` are defined by this profile and
have no equivalent in a general-purpose standard. The standards are listed in
the `standards` block of `profile.json`. The HuMeta Portal shows these
alignments beside each field, `elements.md` shows them per element, and
`crosswalks/alignments.csv` lists them all.

Alignments marked `seeking_input` are ones we are not yet sure of, and we
would welcome comment from people who know those standards. At present these
are the Dublin Core and schema.org alignments for education level, the
Dublin Core alignment for instructional approach, and every DDI-Lifecycle
alignment. In those standards the
terms describe the audience or method a resource is *designed for*. In this
profile they describe the participants or approach *studied*. Please comment
through a GitHub issue.

Education level uses the UNESCO ISCED 2011 levels of education (0–8), plus
two HuMeta additions: adult, continuing or workforce education, and informal
learning. Exports add the ISCED level as a DataCite subject.

### DataCite Metadata Schema 4.7

Resource elements map directly to DataCite properties. Profile vocabularies
map to `subjects` with a `subjectScheme` (e.g. "HuMeta Constructs") and a
`valueURI` for each term; study-specific construct names become plain
`subjects`; ERIC descriptors are added as subjects with
`subjectScheme` "ERIC Thesaurus". Study designs, methods, and population
descriptions become a `Methods` description. Ethics, access, and CARE
information becomes `Other` descriptions and `rightsList` entries. For
datasets, the instrument used is linked with `relationType` `IsCollectedBy`
(added in DataCite 4.5 for instruments), and its publication with
`References`. Sample size maps to `sizes`, collection dates to a `Collected`
date range, and places to `geoLocationPlace`. The generated XML for the
example validates against the official DataCite 4.7 XML Schema (tested in
CI). See `crosswalks/datacite-4.7.csv`.

### DDI-Codebook and the DDI controlled vocabularies

Elements align with DDI-Codebook 2.5 where it has an equivalent (for example
`titl`, `AuthEnty`, `abstract`, `collDate`, `universe`, `anlyUnit`,
`sampProc`, `collMode`, `timeMeth`, `dataSrc`, `timePrd`, `restrctn`). Units
of analysis use the DDI AnalysisUnit vocabulary (2.1.3) and sampling uses DDI
SamplingProcedure (2.0.2) directly. Data collection methods map to DDI
ModeOfCollection (5.0.1), time-related study designs to DDI TimeMethod
(1.2.3), and source types to DDI GeneralDataFormat (2.0.3) and DataSourceType
(1.0.2). The DDI vocabularies are published by the DDI Alliance under CC BY
4.0. The HuMeta Portal exports a study as DDI-Codebook 2.5, for deposit at
ICPSR, Dataverse and CESSDA archives, and validates the output against the
official schema. At the variable level each variable names the construct it
measures as a `concept` from the HuMeta construct list, its ICPSR Subject
Term where one applies, and a metadata code that is the same in every study
using that construct, measure, item and target.

### ICPSR Metadata Schema

The ICPSR Metadata Schema (updated 2026-12-14) describes study-level
metadata for data collections at ICPSR. 31 HuMeta elements align with it
(14 exact, 8 close, 9 related), including five of ICPSR's eight required
elements: Title, Principal Investigators, Summary, Time Periods, and
Geographic Coverage Areas. Of the other three, ICPSR assigns the Study Number
and DOI, and Subject Terms come from ICPSR's own thesaurus; HuMeta keywords
and research fields relate to them, and the
construct vocabulary uses ICPSR Subject Terms to name constructs when no ERIC
descriptor fits. Units of analysis and sampling use the same DDI
vocabularies in both.

`crosswalks/icpsr.csv` lists the match for every HuMeta element, or `none`,
and then the ICPSR elements that no HuMeta element matches, with a note on
each. HuMeta elements with no ICPSR match cover theory and constructs,
education context, ethics, consent and Indigenous data governance, and
humanities sources. ICPSR elements with no HuMeta match are mostly set by the
repository (Study Number, Version History, Citation, ADA Accessibility) or
describe deposited files.

### DDI-Lifecycle

Elements also align with DDI-Lifecycle 3.3 where it has an equivalent, for
example `r:Citation/r:Title`, `s:StudyUnit/r:Abstract`, `r:AnalysisUnit`,
`d:ModeOfCollection`, `c:Universe`, and `c:Concept`. DDI-Lifecycle can link
variables to the questions and instruments they came from and to concepts,
which is how HuMeta links variables, instrument items, and constructs; HuMeta
construct identifiers can serve as the identifiers of DDI concepts. These
alignments are marked `seeking_input` until they are reviewed by people who
work with DDI-Lifecycle. A DDI-Lifecycle export of a study's instrument, item,
variable, and construct links is on the HuMeta Portal's roadmap.

### ANZSRC Fields of Research and OECD Fields of Science

Disciplines are the divisions and groups of the Australian and New Zealand
Standard Research Classification 2020 Fields of Research (ANZSRC FoR). Based
on ABS and Stats NZ material, (c) Commonwealth of Australia and Crown Copyright
New Zealand 2020, used under CC BY 4.0; HuMeta added the OECD FOS mapping (see
`THIRD_PARTY_NOTICES.md`). Each is exported as a DataCite subject with subjectScheme
"ANZSRC Fields of Research", its concept URI
(`https://linked.data.gov.au/def/anzsrc-for/2020/<code>`) as `valueUri`, and
its code as `classificationCode`. The profile's earlier discipline terms are
deprecated; records that use them are moved to their ANZSRC replacements.

Research fields and disciplines also carry OECD Fields of Science (FOS) codes and
are exported as DataCite subjects in the form DataCite uses ("FOS:
Educational sciences", subjectScheme "Fields of Science and Technology
(FOS)", with the FOS code as `classificationCode`).

### Sources and public online data

Source rights map to RightsStatements.org statements where one fits, and are
exported as a `rightsList` entry. A source time period written as a year range
(for example 1850-1900) is exported as a DataCite `Coverage` date. Online data
practices and rules R13–R16 follow the Association of Internet Researchers'
*Internet Research: Ethical Guidelines 3.0*.

### ERIC Thesaurus

Every construct and vocabulary term with an ERIC equivalent lists one or more
ERIC descriptors (`crosswalks/eric.csv`). Descriptors were checked against the
ERIC Thesaurus on 2026-11-01; retired descriptors (shown in ERIC in italics
with a year) are replaced by their current equivalents. Descriptors that could
not yet be confirmed are marked *unverified* and are **excluded from exports**
until confirmed with HuMeta's [`scripts/verify_eric_descriptors.py`](https://github.com/stemedplus/HuMeta/blob/main/scripts/verify_eric_descriptors.py) against the official
thesaurus download.

### Other targets

The STEMEd+ Commons Library and other InvenioRDM repositories, Dublin Core, and
schema.org are candidate future targets. Because the profile is defined as
data, adding a crosswalk does not change the profile.

## 7. Implementations

* **[HuMeta Portal](https://github.com/stemedplus/HuMeta)**: Module 1 is the
  profile form for a study; researchers start by choosing their fields, which adds the matching modules; Module 3
  adds the constructs measured (suggested from the Module 2 variable plan),
  checks the rules, and exports DataCite, ERIC, and DDI-Codebook 2.5 metadata (study and variable
  level, validated against the official DDI-Codebook 2.5.1 schema).
* **`oem/profile.py`** in the HuMeta Portal: reference Python implementation (validation, DataCite
  JSON/XML, ERIC descriptors), with tests in `tests/test_profile.py`.
* **JSON Schema** for use in any language.
* **STEMEd+ Commons sites** (STEMEd+ Jobs, Funding, Awards, Conferences,
  Professional Development, Digest, and STEM+ Education Research Graduate
  Programs) share one discipline list, `stemedplus_disciplines.json`, kept in
  [stemedplus-theme](https://github.com/stemedplus/stemedplus-theme). Each
  discipline maps to HuMeta (ANZSRC 2020) discipline terms in
  `vocabularies.json`. This repository keeps a copy, checked against the
  source on every pull request, so the profile and the sites stay in step.

## 8. Versioning and governance

The profile uses semantic versioning. **Patch** releases fix wording or add
crosswalk entries; **minor** releases add optional elements or vocabulary
terms; **major** releases change mandatory elements or remove anything.
Field modules are developed by working groups of researchers from each field,
and each module is versioned with the profile. Proposed changes are opened as
issues labeled `proposal` and left open for at least 14 days of comment (see [CONTRIBUTING.md](CONTRIBUTING.md) and [GOVERNANCE.md](https://github.com/stemedplus/HuMeta/blob/main/GOVERNANCE.md)). Version
1.0.0 will be released after a public comment period and submitted for
endorsement; see [`endorsement/`](endorsement/).

## 9. License and citation

The profile (this repository, and the construct vocabulary in the [HuMeta library catalogue](https://github.com/stemedplus/humeta-library)'s `constructs.json`) is licensed under
[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) ([LICENSE.md](LICENSE.md)), like the rest
of the HuMeta library. Code implementing it, such as the [HuMeta Portal](https://github.com/stemedplus/HuMeta), is AGPL-3.0-or-later. Cite as:

> Libarkin, J. C., & HuMeta contributors. (2026). *HuMeta: The
> Social Science, Humanities, and Education Study Metadata Profile* (Version
> 1.0.0-draft.6). https://github.com/stemedplus/humeta-profile

A DOI will be registered for version 1.0.0 (DataCite resourceTypeGeneral
`Standard`).

## References

* American Educational Research Association, American Psychological
  Association, & National Council on Measurement in Education. (2014).
  *Standards for educational and psychological testing.* AERA.
* Association of Internet Researchers. (2020). *Internet research: Ethical
  guidelines 3.0* (a. s. franzke, A. Bechmann, M. Zimmer, & C. M. Ess).
  https://aoir.org/reports/ethics3.pdf
* Carroll, S. R., et al. (2020). The CARE Principles for Indigenous Data
  Governance. *Data Science Journal, 19*(1), 43.
  https://doi.org/10.5334/dsj-2020-043
* DataCite Metadata Working Group. (2026). *DataCite Metadata Schema
  Documentation for the Publication and Citation of Research Data and Other
  Research Outputs* (Version 4.7). DataCite e.V. https://schema.datacite.org/
* DDI Alliance. *DDI Controlled Vocabularies* (AnalysisUnit 2.1.3,
  DataSourceType 1.0.2, GeneralDataFormat 2.0.3, ModeOfCollection 5.0.1,
  SamplingProcedure 2.0.2, TimeMethod 1.2.3). CC BY 4.0.
  https://rdf-vocabulary.ddialliance.org/
* DDI Alliance. *DDI-Codebook 2.5.* https://ddialliance.org/Specification/DDI-Codebook/2.5/
* Education Resources Information Center. *ERIC Thesaurus.*
  https://eric.ed.gov/?ti=all
* Global Indigenous Data Alliance. *CARE Principles for Indigenous Data
  Governance.* https://www.gida-global.org/care
* OECD. (2007). *Revised Field of Science and Technology (FOS) classification
  in the Frascati Manual.* http://www.oecd.org/science/inno/38235147.pdf
* RightsStatements.org. *Rights statements.* https://rightsstatements.org/
* Local Contexts. *Traditional Knowledge and Biocultural Labels and Notices.*
  https://localcontexts.org/
