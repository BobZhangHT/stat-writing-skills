# Venue Checklists for Statistics and ML Theory Journals/Conferences

Use this reference when setting the target venue in `stat-paper-plan` and during final checks in `stat-paper-write`.

## When to Read

- Read once when setting the target venue.
- Read again before locking the outline.
- Read again during final submission-readiness checks.

## Submission Facts

The numbers and policies that change are in this one table. Other files point here; correct a value here and nowhere else. Before submitting, read the live page again.

- **Rule**: the journal requires it. **Advice**: the journal's own norm. **House**: set by the owner of these skills.
- **Not stated**: the page was read and is silent. **Not checked**: the page was not read, or only an extract of it, which was silent; ask the live page, not this table.

| Venue | Length of the main paper | Abstract | Review | Statement on AI use | Source, date |
|---|---|---|---|---|---|
| AoS | about 25 pages in the journal's style files (advice) | not checked | not checked | not checked | [1], 2026-12-21 |
| JASA, both sections | 35 pages, counting title page, abstract, figures, tables and references; ACS short communications 25 and articles for the Reviews section 50, counting figures, tables and references; class `article` with `natbib`, 12pt, double-spaced at 26 lines a page, 8.5 x 11 in (rule). Width of the margins: not stated | at most 200 words, no citations (rule) | double-anonymous, supplement included (rule) | required, also when no AI was used (rule) | [2], 2026-12-21 |
| JRSS-B | 30 pages, at most 35 (house) | 200 words, no citations or abbreviations (rule) | not checked | not checked; the publisher is reported to ask for disclosure of any use | [3], 2026-12-21 |
| Biometrika | fewer than 20 pages (advice); Miscellanea at most 8 (rule) | not stated | single-anonymous (rule) | required when AI was used: cover letter and a titled section (rule) | [4], 2026-05-27; length 2026-12-21 |
| Bernoulli | 25 printed pages in the journal's template, counting references but not acknowledgments (rule) | 200 words (rule) | not stated | required in the acknowledgments, also when no AI was used (rule since 2026-11-08) | [5], 2026-12-21 |
| EJS | not checked | not checked | not checked | not checked | [6], 2026-12-21 |
| AOAS | about 20 journal pages; longer only for unusually compelling subject matter (advice) | as nontechnical as possible (advice); length not checked | not checked | not checked | [7], 2026-12-21 |
| Statistica Sinica | 40 double-spaced pages in the journal's template, 12pt, counting references and appendix (rule) | short, without formulas (advice); length not stated | not stated | not stated | [8], 2026-12-21 |
| Biostatistics | not stated; the editors may ask for technical material to move to the supplement (rule) | not checked | not checked | required: cover letter, and Methods or Acknowledgements (rule) | [11], 2026-05-27 |
| Statistics in Medicine, JCGS, JABES, MSL | not checked | not checked | not checked | not checked | none |
| COLT 2027 | 12 PMLR pages, references and appendices not counted (rule) | not stated | double-anonymous (rule) | not stated; the call announces a policy | [9], 2026-12-21 |
| ALT 2027 | no limit; reviewers need not read past page 12 (rule) | not stated | names hidden from the reviewers (rule) | "AI Disclosure" section encouraged for substantive use (advice) | [10], 2026-12-21 |

Sources. The pages marked * refuse automated reading, so only the extract of a web search was read; open them in a browser.

1. * imstat.org/journals-and-publications/annals-of-statistics/annals-of-statistics-manuscript-preparation/
2. tandfonline.com/action/authorSubmission?show=instructions&journalCode=uasa20
3. * academic.oup.com/jrsssb/pages/general-instructions, and rss.org.uk/RSS/media/File-library/Publications/RSS-journal-notes-for-authors-2025.pdf. The 24 pages named in the RSS notes are printed journal pages, not manuscript pages.
4. academic.oup.com/biomet/pages/General_Instructions, and for the length * academic.oup.com/biomet/pages/about
5. bernoullisociety.org/index.php/publications/bernoulli-journal/bernoulli-journal-notes-for-authors, and the policy on AI linked there
6. * imstat.org/journals-and-publications/electronic-journal-of-statistics/electronic-journal-of-statistics-manuscript-submission/
7. * imstat.org/journals-and-publications/annals-of-applied-statistics/annals-of-applied-statistics-manuscript-submission/, and annals-of-applied-statistics-supplement-instructions/ in the same place
8. www3.stat.sinica.edu.tw/statistica/author_instru.html
9. learningtheory.org/colt2027/cfp.html
10. algorithmiclearningtheory.org/alt2027/submission-instructions/
11. academic.oup.com/biostatistics/pages/general_instructions and academic.oup.com/biostatistics/pages/supp_data

Common to most statistics journals: author-year citations (natbib), a supplement for proofs and additional results, statements on the availability of code and data, and a cover letter.

## Annals of Statistics (AoS)

**Publisher:** IMS (Institute of Mathematical Statistics)

**Formatting:**
- Use IMS article style: `\documentclass[aos]{imsart}`
- Author-year citations with `natbib` (`\citet{}`, `\citep{}`)
- `\bibliographystyle{imsart-nameyear}` or `imsart-number`
- Length: Submission Facts; the rest goes to the supplement
- Two-column format is NOT used; single column throughout

**Content expectations:**
- Strong theoretical contribution required (rate-optimal results, minimax theory, new frameworks)
- Proofs must be rigorous and complete (full proofs in the supplement, pointed to from the main text; a main-text sketch only for a new idea)
- Simulation studies are valued but secondary to theory
- Real data applications are optional for purely theoretical papers
- Literature comparison should be thorough and precise

**Submission specifics:**
- Submit via IMS journal system
- Supplementary material uploaded separately
- Keywords and AMS subject classification required
- Data availability statement recommended

**Final-check implications:**
- Verify `\documentclass[aos]{imsart}` is used
- Verify citation style matches IMS requirements
- Check that all theorems have complete proofs (main + supplement)
- Ensure assumptions are precisely stated and discussed
- Verify that each main result is compared explicitly with the closest existing one

## Journal of the American Statistical Association (JASA)

**Publisher:** American Statistical Association / Taylor & Francis

**Tracks covered here:**
- `JASA` = Theory and Methods (T&M)
- `JASA_ACS` = Applications and Case Studies (ACS)

**Last checked:** 2026-12-21 on the live Instructions for Authors page, https://www.tandfonline.com/action/authorSubmission?show=instructions&journalCode=uasa20. It opens in a browser; automated tools may be refused.

### Formatting and template

- LaTeX manuscripts use the `article` class with `natbib`. The page links a template that also works in Quarto and Overleaf (https://github.com/quarto-journals/jasa).
- Numbers for the page are in Submission Facts. Two ways to meet the spacing: the template's `\spacingset{1.9}` (24 or 25 lines a page), or `setspace`. With 1-inch margins, `\setstretch{1.75}` gives the 26 lines that JASA describes as double spacing; `\doublespacing` gives 27.
- State `letterpaper`: on a TeX installation set to A4, the template itself comes out on A4.
- The instructions ask for sufficient margins without a number; the template aims at 1 inch.
- Any other spacing (`\onehalfspacing`, single) is non-compliant, and the page limit assumes double spacing.
- Tables and figures stand in the text near their first mention, not at the end.
- Captions and text name no color, not even beside a line type ("the dashed line", not "the dashed blue line"), because one file serves print and screen.

JASA submission preamble:

```latex
\documentclass[12pt,letterpaper]{article}
\usepackage[margin=1in]{geometry}
\usepackage{amsmath,amssymb,amsthm}
\usepackage{graphicx,booktabs,natbib,caption,subcaption,setspace}
\usepackage[hidelinks]{hyperref}
\usepackage{bm,xcolor,microtype,threeparttable,multirow,mathtools}

\theoremstyle{plain}
\newtheorem{theorem}{Theorem}
\newtheorem{proposition}{Proposition}
\newtheorem{lemma}{Lemma}
\newtheorem{corollary}{Corollary}
\theoremstyle{definition}
\newtheorem{definition}{Definition}
\theoremstyle{remark}
\newtheorem{remark}{Remark}

\setstretch{1.75}          % 26 lines a page
\bibliographystyle{apalike}
```

### Length and abstract

- What the 35 pages count is in Submission Facts. Long proofs, extra simulations and overflow tables and figures go to the supplement.
- The first 100 words of the abstract state the motivation and the contribution; the rest amplifies them.
- An abstract that runs to 350 to 400 words usually has two fixes: cut the second motivating paragraph (the introduction will carry that material), and merge the result-and-implication sentences.
- Keywords: three to five, none of them in the title.

### Citation style

- **Author-year citations** with `natbib`. The instructions name `plain.bst` or `apalike.bst`; the linked template uses `agsm.bst`.

### Supplementary material

- Treat supplementary material as **separate uploaded file(s)** for both T&M and ACS.
- Keep the main manuscript within the page limit and move overflow material to the supplement:
  - T&M: long proofs, technical lemmas, extended simulations
  - ACS: extended data description, additional validation, software / reproducibility documentation, extra analyses
- Do not assume cross-file LaTeX linking will be preserved in production. Prefer textual references to supplementary sections.

### Reproducibility

JASA has an established reproducibility-review workflow covering **all original research manuscripts**.

- As of September 1, 2021, all original research manuscripts submitted to JASA undergo reproducibility review. Authors are required to provide reproducibility materials when invited to revise.
- Authors must complete the **Author Contributions Checklist (ACC)** form. The ACC documents the data and code artifacts supporting computational findings.
  - ACC guide: https://jasa-acs.github.io/repro-guide/pages/acc.html
  - The ACC form is due with the invited revision, together with the code and data, as a separate PDF; the final version is published with the article. Preparing it before the first submission saves time later.
- A separate **reproducibility-package template** (not a LaTeX manuscript template) is suggested by the JASA Associate Editors of Reproducibility, providing a skeletal directory structure for `manuscript/`, `data/`, `code/`, `output/`, plus environment management (renv, conda, Docker).
  - Repository: https://github.com/jasa-acs/repro-template
  - Use is suggested but not required.

### AI disclosure

The Taylor & Francis publisher-level AI policy applies unless the live JASA instructions state a stricter journal-specific rule.

- AI tools must not be listed as authors.
- The manuscript carries a declaration on generative AI even when none was used; the instructions suggest a sentence for that case.
- Where AI was used, the declaration names the tool and version, how it was used, and why.
- Authors remain fully responsible for accuracy, originality, references, and integrity.
- Generative AI must not be used to create or manipulate research results, clinical images, or other research-output figures.
- Official policy: https://taylorandfrancis.com/our-policies/ai-policy/

### Peer review and anonymity

- Review is double-anonymous; the associate editor knows the authors.
- Submit two files: an anonymous manuscript, and one with the names and institutions. The supplement is anonymous too.
- Remove what identifies the authors: funding, acknowledgments, "our earlier work" with a citation, unpublished work, and names inside code or repository links. The authors choose whether the reproducibility materials are anonymous too (rule); these skills link them anonymously (house).
- A preprint is allowed; anonymity then cannot be guaranteed.

### Cover letter

Prepare a cover letter for first submission even if the portal labels it optional. At minimum include:

- manuscript title
- target track (Theory and Methods or Applications and Case Studies)
- statement that the work is original and not under review elsewhere
- brief fit argument for JASA
- note any preprint, conference abstract, or prior public dissemination
- note any restricted-data or reproducibility constraints
- AI-use disclosure if requested by the journal or portal

For ACS, state the applied significance clearly.

### Track-specific editorial expectations

**JASA Theory and Methods (T&M):**
- Strong methodological contribution
- Real theoretical content (proofs in the supplement if necessary to stay within the page limit)
- Empirical validation through simulation studies
- Real-data analysis expected in most cases

**JASA Applications and Case Studies (ACS):**
- Application-driven paper
- Specific scientific question and dataset required
- Application section must carry real weight
- Reproducibility and practical utility matter heavily
- ACS has its own editorial team and reviewer pool of applied statisticians and domain experts
- Reproducibility editor may review code and data

### Other first-submission checks

- JASA is a hybrid open-access journal under Taylor & Francis Open Select.
- Add a concrete data-availability path and code-availability path.
- Alt text is required for every image that carries information.
- If using figures, follow Taylor & Francis image and artwork rules:
  - images and figures policy: https://authorservices.taylorandfrancis.com/editorial-policies/images-and-figures/
  - manuscript layout guide: https://authorservices.taylorandfrancis.com/publishing-your-research/writing-your-paper/journal-manuscript-layout-guide/

### Final-check implications

- Compile and run the LaTeX audit with `--venue jasa` (`jasa-acs-short` and `jasa-review` for the two other paper types; command in `stat-latex-audit.md`). It measures pages, type size, line spacing, paper and margins in the PDF and lists what it did not check.
- One anonymous manuscript, one with the names and institutions, and an anonymous supplement.
- Declaration on generative AI, whether or not any was used.
- Alt text for the figures; no color named in captions or text.
- Code repository prepared in the reproducibility-template structure if practical, so that the checklist asked for at revision is quick to fill in.

### Note on choosing track

If the paper would not exist without a specific dataset and scientific question, submit to ACS. If the method is the primary contribution and the data is illustrative, submit to T&M.

## Journal of the Royal Statistical Society, Series B (JRSS-B)

**Publisher:** Oxford University Press for the Royal Statistical Society

**Last checked:** 2026-12-21; see Submission Facts for what could be read.

**Formatting:**
- The OUP general LaTeX template, which the RSS notes for authors link; author-year citations, single column
- Length and abstract: Submission Facts. Five or six keywords in alphabetical order that also appear in the summary
- Comments on a figure or table belong in the text, not in its caption
- Alt text for every figure of the main article at submission, under the caption and preceded by `Alt text:`
- Read papers may have discussion and rejoinder (invited)

**Reproducibility:**
- The code goes to the editors and reviewers with the submission, and to a public repository with a DOI before acceptance

**Content expectations:**
- Among the most prestigious venues; expects foundational contributions
- Strong methodology with deep theoretical analysis
- Novel ideas preferred over incremental improvements
- Discussion papers: selected papers receive invited discussions from other statisticians
- Supplementary material for additional proofs and experiments

**Submission specifics:**
- Submit via ScholarOne
- Cover letter recommended
- Associate Editor system with careful matching

**Final-check implications:**
- Ensure the contribution is substantial enough for JRSS-B's prestige level
- Verify the methodology is general enough (not too niche)
- Check that the theoretical analysis is thorough, not just sketch-level
- Ensure the paper tells a compelling intellectual story

## Biometrika

**Publisher:** Oxford University Press (on behalf of the Biometrika Trust)

**Last checked:** 2026-05-27 against the official Biometrika author-guidelines page.

**Formatting:**
- Biometrika provides a style guide and LaTeX template.
- At first submission, exact house-style conformance is not required, but accepted papers must be revised to match the journal's style.

**Content expectations:**
- Biometrika publishes regular papers, synthesis papers, and miscellanea. Lengths: Submission Facts.

**Peer review / anonymity:**
- Authors are identified to editors and reviewers. Reviewers are anonymous to authors.

**Supplement policy:**
- Submit a PDF of the main paper and a separate PDF file for any Supplementary Material.
- Treat the supplement as a separate submission artifact.
- Do not build the paper around linked cross-file LaTeX references.

**Accessibility and disclosure:**
- Alt text is required for all figures in the main article and should appear in the main manuscript directly under the relevant figure legend, preceded by `Alt text:`.
- If generative AI or AI-assisted technologies were used in the writing process, disclose this in the cover letter and in the manuscript before the Acknowledgement section under the title `Declaration of the use of generative AI and AI-assisted technologies`.

**Data and materials:**
- Where ethically feasible, Biometrika strongly encourages authors to make data and software available.
- Public datasets should be fully cited in the reference list, including the `[dataset]` tag and a persistent identifier when applicable.

**Final-check implications:**
- Treat Biometrika as a short-paper venue.
- Add alt text and AI disclosure to the venue-specific final pass.

## Bernoulli

**Publisher:** Bernoulli Society, with IMS

**Last checked:** 2026-12-21 on the journal's notes for authors (updated 2026-11-05) and its policy on AI.

**Formatting:**
- IMS article style: `\documentclass[bj]{imsart}`; do not change its margins or type size
- Author-year citations with natbib, `\bibliographystyle{imsart-nameyear}`
- Length: Submission Facts. A longer paper may be rejected for that reason alone
- Keywords in alphabetical order
- The acknowledgments state how generative AI was used, or that it was not

**Content expectations:**
- Probability and statistics theory
- Strong mathematical rigor required
- Connections to probability theory valued
- Empirical verification through simulations expected
- Clean, precise mathematical writing

**Submission specifics:**
- Submit via IMS journal system
- AMS subject classification required
- Supplementary material for long proofs

**Final-check implications:**
- Verify IMS formatting is correct
- Ensure probability-theory connections are explicit if relevant
- Check that assumptions connect to known probabilistic conditions

## Electronic Journal of Statistics (EJS)

**Publisher:** IMS (open access)

**Formatting:**
- IMS article style: `\documentclass[ejs]{imsart}`
- Author-year citations with natbib
- `\bibliographystyle{imsart-nameyear}`
- Single column, in the style of a typical statistical journal (advice). Length: Submission Facts

**Content expectations:**
- Good venue for solid methodology + theory papers
- Detailed proofs can go in main body
- Comprehensive simulation studies welcome
- Code availability encouraged

**Submission specifics:**
- Submit via IMS system
- Open access (no cost to authors)
- Faster turnaround than some print journals

**Final-check implications:**
- Read the length rule on the live page; whatever it allows, avoid padding
- Use the space for thorough proofs and experiments, not repetition
- Verify IMS formatting

## Annals of Applied Statistics (AOAS)

**Publisher:** IMS (Institute of Mathematical Statistics)

**Last checked:** 2026-05-27 against the official AOAS manuscript-submission and supplement-instructions pages; length and abstract again on 2026-12-21. No page found asks for a significance statement.

**Formatting:**
- Use the IMS/AOAS LaTeX template with `\documentclass[aoas]{imsart}`.
- Use author-year citations.
- Submit the main manuscript as a PDF file.

**Content expectations:**
- AOAS is an application-driven venue. The paper must be framed around substantive scientific or policy questions with real data.
- The abstract and introduction are written for a general audience: the scientific or policy question, why it matters, and how the analysis answers it. Length: Submission Facts.
- Methodological innovation matters, but the application must carry real weight.

**Supplement policy:**
- The paper and supplement must be separate files.
- Do not use `\ref{}` or other cross-file LaTeX references from the main paper into the supplement.
- Cite the supplementary material in text and add a reference-list entry for it.
- Supplemental files posted with the paper may include data, code, algorithms, and supporting material.

**Reproducibility:**
- AOAS strongly encourages submission of data sets, computer algorithms, and supporting material.
- Applied papers should include a concrete data-availability path and a code-availability path.
- If public release is restricted, state the restriction and the closest feasible access path.

**Final-check implications:**
- Look for a policy on AI use on the journal page and in the submission portal.
- Keep the application central.
- Treat the supplement as a separate artifact.
- Include a concrete data/code availability path.

**Note on positioning:** AOAS reviewers are sophisticated about both statistics and applications. Papers that hide weak methodology behind an interesting application get rejected; so do papers that bolt a token application onto a methodology paper.

## Statistica Sinica

**Publisher:** Institute of Statistical Science, Academia Sinica

**Last checked:** 2026-12-21 on the author instructions.

**Formatting:**
- The journal's template is mandatory; a paper in another format is returned
- Author-year citations, single column. Length: Submission Facts
- Running title below 45 characters
- Supplement submitted at the same time, as one PDF of at most 10 MB

**Content expectations:**
- Methodology + theory contributions
- Values both theoretical depth and practical relevance
- Simulation studies and real data expected
- Good venue for papers with strong Asian connections

**Submission specifics:**
- Submit via journal's online system
- Cover letter required

## COLT (Conference on Learning Theory)

**Publisher:** JMLR Proceedings

**Last checked:** 2026-12-21 on the COLT 2027 call for papers (deadline January 29, 2027, anywhere on Earth).

**Formatting:**
- JMLR/COLT LaTeX style: `\documentclass[anon]{colt20XX}`
- Author-year citations with natbib, single column
- Length and anonymity: Submission Facts. Acknowledgments wait for the camera-ready version
- All proofs are in the submission, in appendices where needed. Novelty and significance are judged on the main paper, so it carries enough of the argument to convince a reviewer who does not open the appendix

**Content expectations:**
- Pure learning theory: generalization bounds, online learning, bandit theory, statistical learning
- Mathematical rigor paramount
- Proofs must be complete (main + appendix)
- Simulations optional but can strengthen the paper
- Connections to statistical theory valued
- Open problems and conjectures appreciated

**Submission specifics:**
- Submit via Microsoft CMT (2027; the system varies by year), as one PDF
- Author response period
- Acceptance rate ~25-30%

**Final-check implications:**
- Verify anonymization is correct (no author names, no identifying self-citations)
- Check that the main body stands alone without the appendix
- Ensure the theory contribution is clear in the introduction
- Verify the paper fits COLT's scope (not pure statistics, not pure ML)

## ALT (Algorithmic Learning Theory)

**Publisher:** PMLR (Proceedings of Machine Learning Research)

**Last checked:** 2026-12-21 on the ALT 2027 submission instructions (that deadline was October 12, 2026).

**Formatting:**
- The ALT template, based on the JMLR and PMLR style; single column
- Length and anonymity: Submission Facts. The first 12 pages present the contribution and the main arguments

**Content expectations:**
- Learning theory, computational learning theory, statistical learning theory
- Mathematical rigor required
- Broader scope than COLT (includes computational aspects, online learning)
- Proofs should be complete

**Submission specifics:**
- Submit via OpenReview; a new profile without an institutional email can wait two weeks for approval

## Biostatistics

**Publisher:** Oxford University Press

**Last checked:** 2026-05-27 against the official Biostatistics author-guidelines and supplementary-data pages.

**Submission format:**
- First submission is format-neutral. A readable PDF or Word file is acceptable; exact house style is not required at first submission.
- Revised manuscripts must follow the journal's formatting and file-organization requirements.

**Reproducible research policy:**
- Biostatistics uses reproducible-research kite-marks:
- `D` = data freely available
- `C` = code freely available
- `R` = both data and code freely available
- Data and code supporting these marks are published electronically as Supplementary Materials.

**Supplement policy:**
- Biostatistics uses a main manuscript plus Supplementary Materials.
- Supplementary material is online-only material associated with the paper.
- The supplementary material should carry the same title, authors, and affiliations as the main manuscript, with `Supplementary Materials` appended to the title.
- Cross-referencing from the main paper to the supplementary material is expected when relevant. Do not enforce a blanket ban on main-to-supplement references for this venue.

**AI disclosure:**
- If AI is used to generate content, images, code, process data, or for translation, disclose this in the cover letter and in the manuscript.
- Put the manuscript disclosure in the Methods or Acknowledgements section.
- AI tools do not qualify as authors.

**Accessibility:**
- Alt text is required for all figures in the main article and should appear in the manuscript directly under the relevant figure legend, preceded by `Alt text:`.

**Editorial implications:**
- The editors may require technical material or extensive simulations to be moved into the Supplementary Materials.
- The main paper should stay focused; heavy technical overflow belongs online.

**Final-check implications:**
- Support the `D/C/R` reproducibility path explicitly.
- Allow main-paper references to the supplementary material.
- Do not force house-style LaTeX on the initial draft if the submission is still at first-submission stage.

## Other Applied Statistics Journals

These are application-paper venues with their own specializations. They share core expectations with AOAS and JASA ACS, with substantive problems, real data, validation, and reproducibility, but each has a domain focus. Their submission rules: Submission Facts.

### Statistics in Medicine (Wiley)
- Medical statistics applications
- Broader scope than Biostatistics (includes more methodology with medical motivation)

### Journal of Computational and Graphical Statistics (JCGS)
- Methods with computational or visualization emphasis
- Application paper track exists; methodology with strong computational implementation also fits
- Software/reproducibility especially important

### Journal of Agricultural, Biological, and Environmental Statistics (JABES)
- Applications in agriculture, biology, environment, ecology
- Domain-specific data structures (spatial, longitudinal, ecological)

### Annals of Applied Probability (AAP)
- Probability-driven applications
- Different from AOAS — leans more probabilistic than statistical

When in doubt, check the journal's recent issues to confirm fit before submission.

## Mathematical Statistics and Learning (MSL)

**Publisher:** European Mathematical Society (EMS)

**Formatting:**
- EMS journal style, single column. Whether citations are author-year or numeric: not checked. Length: Submission Facts

**Content expectations:**
- Mathematical foundations of statistics and machine learning
- Strong emphasis on mathematical rigor
- Connections between statistics and mathematics
- Newer journal (est. 2018), building reputation

## Statistics-Specific Citation Conventions

### Author-Year Style (Most Stat Journals)

```latex
\usepackage{natbib}
\bibliographystyle{plainnat}  % or apalike, imsart-nameyear, asa, biometrika

% In text:
\citet{bickel2009}  → Bickel et al. (2009)
\citep{bickel2009}  → (Bickel et al., 2009)
\citet[Theorem 3]{bickel2009}  → Bickel et al. (2009, Theorem 3)
```

### Common Statistics References to Include

Depending on the topic, consider citing foundational works:
- Nonparametrics: Tsybakov (2009), Wasserman (2006)
- High-dimensional: Bühlmann & van de Geer (2011), Wainwright (2019)
- Minimax theory: Yang & Barron (1999), Tsybakov (2009)
- Semiparametrics: Bickel et al. (1993), van der Vaart (1998)
- Empirical processes: van der Vaart & Wellner (1996)

## Minimal Submission Checklist

Before submission, verify:

- [ ] Venue-specific LaTeX template is correctly applied
- [ ] Citation style matches venue requirements (author-year vs numeric)
- [ ] Page length, abstract length, anonymity and the statement on AI use follow the Submission Facts of the venue, read again on its live page
- [ ] All theorems have complete proofs (main + supplement)
- [ ] Assumptions are stated, labeled, and discussed
- [ ] Comparisons with prior work are explicit
- [ ] Simulation study includes multiple DGPs, sample sizes, and comparison methods
- [ ] The number of replications is stated, and the reader can judge the Monte Carlo error of the main comparisons (`stat-evidence-checks.md`)
- [ ] The six checks of `stat-evidence-checks.md` are answered for every simulation and data section
- [ ] Real data analysis is present (if venue expects it)
- [ ] Code/data availability statement is included
- [ ] Cover letter is prepared (if required)
- [ ] Keywords and subject classification are provided
- [ ] Supplementary material is properly organized and referenced
