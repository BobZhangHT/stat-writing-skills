# LaTeX Setup for stat-paper-write

Read this in Steps 1 and 2 of `SKILL.md`: the preambles of the common venues, the files of the project, the preamble
of a separate supplement, and the shared macros. For a venue that is not listed (JABES, MSL and others), take its
current template from the journal's page for authors. Page limits, anonymity and the statement on AI use are in the
Submission Facts table of `../../stat-shared-references/stat-venue-checklists.md`.

## Venue-Specific Setup

**AOS / BERNOULLI / EJS / AOAS (IMS journals):**
```latex
\documentclass[aos]{imsart}  % or [bj], [ejs], [aoas]
\usepackage{natbib}
\bibliographystyle{imsart-nameyear}
% Author block:
\begin{aug}
\author{\fnms{First} \snm{Last}\ead[label=e1]{email@univ.edu}}
\address{Department, University, City, Country}
\runauthor{Last et al.}
\runtitle{Short Title}
\end{aug}
```

For **AOAS** (Annals of Applied Statistics), use `\documentclass[aoas]{imsart}` and additionally include subject area classification.

**JASA Theory and Methods and Applications and Case Studies (both tracks):**

Copy the preamble in the JASA block of `../../stat-shared-references/stat-venue-checklists.md`. The same block gives the page format, the two files (anonymous and named), the statement on AI use, alt text, the cover letter, and the Author Contributions Checklist with code and data, which is due with the invited revision. Note the submission category on the title page: Theory and Methods, or Applications and Case Studies.

**Biostatistics (Oxford):**
```latex
% Use Biostatistics template (oup style)
\documentclass{article}
\usepackage{natbib}
\bibliographystyle{biostatistics}  % or per journal guidelines
% Biomedical / health applications with statistical innovation
```

**Statistics in Medicine (Wiley):**
```latex
% Use Wiley NJD class or basic article
\documentclass{article}
\usepackage{natbib}
\bibliographystyle{wileyNJD-AMA}  % or per journal guidelines
```

**JCGS (Journal of Computational and Graphical Statistics):**
```latex
% Use JCGS / Taylor & Francis template
\documentclass[12pt]{article}
\usepackage{natbib}
\bibliographystyle{asa}
% Strong emphasis on reproducibility: link the code repository
```

**JRSS-B:**
```latex
% Use the OUP general template that the RSS notes for authors link
\documentclass[12pt]{article}
\usepackage{natbib}
```

**BIOMETRIKA:**
```latex
% Use Biometrika template
\documentclass{article}
\usepackage{natbib}
\bibliographystyle{biometrika}
```

**STATSINICA:**
```latex
% Use Statistica Sinica template
\documentclass[12pt]{article}
\usepackage{natbib}
```

**COLT:**
```latex
\documentclass[anon]{colt20XX}  % the style file of the year, anonymous
\usepackage{natbib}
% Anonymous author block
```

**ALT:**
```latex
% Replace the class by the one in the ALT template of the year, anonymous
\documentclass{article}
\usepackage{natbib}
```

## Project Structure (Theory/Methodology Paper)

```
paper/
├── main.tex                    # master file
├── imsart.cls                  # or venue-specific class file
├── imsart-nameyear.bst         # or venue-specific bst
├── math_commands.tex           # shared math macros
├── references.bib              # bibliography (only cited entries)
├── sections/
│   ├── 0_abstract.tex
│   ├── 1_introduction.tex
│   ├── 2_setup.tex             # problem setup, model, assumptions
│   ├── 3_main_results.tex      # theorems, comparison with prior work
│   ├── 4_method.tex            # estimator/algorithm (if separate)
│   ├── 5_simulations.tex
│   ├── 6_real_data.tex         # optional
│   └── 7_discussion.tex
├── supplement/
│   ├── supplement_main.tex     # master file for supplement
│   ├── A_proofs_main.tex       # proofs of main theorems
│   ├── B_proofs_lemmas.tex     # auxiliary arguments the main proofs use
│   ├── C_additional_sims.tex   # additional simulations
│   └── D_additional_data.tex   # additional data analysis
└── figures/
```

## Project Structure (Application Paper)

For application papers, the structure shifts to emphasize data and the application. Section files are renamed and reweighted:

```
paper/
├── main.tex                    # master file
├── imsart.cls                  # or venue-specific class file (use [aoas] for AOAS)
├── math_commands.tex
├── references.bib
├── sections/
│   ├── 0_abstract.tex
│   ├── 1_introduction.tex
│   ├── 2_data.tex              # Data and Scientific Background (2-4 pages)
│   ├── 3_method.tex            # Methodology, scoped to the problem
│   ├── 4_theory.tex            # Light theory (1-2 theorems)
│   ├── 5_simulations.tex       # DGPs informed by the real data
│   ├── 6_application.tex       # Application / Real Data Analysis (4-6 pages — LARGEST)
│   └── 7_discussion.tex        # with practical recommendations
├── supplement/
│   ├── supplement_main.tex
│   ├── A_proofs.tex            # proofs (moved to supplement for app papers)
│   ├── B_data_details.tex      # extended data description, preprocessing; first when the proofs use it
│   ├── C_additional_sims.tex
│   ├── D_additional_analyses.tex  # sensitivity, subgroup, robustness
│   └── E_reproducibility.tex   # software, computation, replication notes
├── figures/                     # rich EDA + analysis figures
└── data/                        # data availability docs or links
```

For application papers, the figures directory and §2/§6 are where the paper's quality is judged. Plan accordingly.

## Preamble of a Separate Supplement

```latex
% Compiled in paper/supplement/ (latexmk -cd), so shared files are one folder up
\documentclass[aos]{imsart}  % match main paper class; copy a .cls or .bst that only paper/ has into supplement/
\usepackage{...}             % same packages
\input{../math_commands.tex} % shared math notation; the bibliography is \bibliography{../references}

% Renumber with S prefix
\renewcommand{\thesection}{S.\arabic{section}}
\renewcommand{\thetheorem}{S.\arabic{theorem}}
\renewcommand{\theequation}{S.\arabic{equation}}
\renewcommand{\thefigure}{S.\arabic{figure}}
\renewcommand{\thetable}{S.\arabic{table}}
\setcounter{page}{1}

\begin{document}
\title{Supplementary Material for `[Paper Title]'}
\author{[same authors as main paper]}
\maketitle

\section{Proofs of the main results}
\label{sec:supp:proofs}
\begin{proof}[Proof of Theorem~1 of the main paper]
Fix $n$ and write ... [the first mathematical move]
\end{proof}
```

In the main paper, refer to supplement results textually:
```latex
% In the main paper:
Theorem 1 establishes the rate of convergence; the full proof,
together with the auxiliary lemmas it uses, is given in Section S.1
of the Supplement.
```

In the supplement, do **not** write subsection headings like `\subsection{Proof of Theorem~\ref{thm:saturation}}` if `thm:saturation` is a label defined in the main paper. When the supplement compiles standalone, that `\ref` becomes `??` and the heading reads "Proof of Theorem ??". Instead, use a textual reference. See "A worked example: the cross-file reference bug" in `../../stat-shared-references/stat-latex-audit.md` for the bug and the correct patterns.

This pattern avoids LaTeX cross-reference fragility and ensures that the supplement compiles and prints correctly on its own.

## math_commands.tex

The default name. A project that already has a macro file keeps it, and the files above import that one.

Statistics-specific notation:

```latex
% math_commands.tex — statistics paper notation

% Spaces and sets
\newcommand{\R}{\mathbb{R}}
\newcommand{\N}{\mathbb{N}}
\newcommand{\Rd}{\mathbb{R}^d}

% Probability and expectation
\newcommand{\E}{\mathbb{E}}
\newcommand{\Prob}{\mathbb{P}}
\newcommand{\Var}{\mathrm{Var}}
\newcommand{\Cov}{\mathrm{Cov}}

% Convergence
\newcommand{\convd}{\xrightarrow{d}}
\newcommand{\convp}{\xrightarrow{p}}
\newcommand{\convas}{\xrightarrow{a.s.}}
\newcommand{\convLp}[1]{\xrightarrow{L^{#1}}}

% Norms
\newcommand{\norm}[1]{\|#1\|}
\newcommand{\abs}[1]{|#1|}
\newcommand{\inprod}[2]{\langle #1, #2 \rangle}

% Operators
\DeclareMathOperator*{\argmin}{arg\,min}
\DeclareMathOperator*{\argmax}{arg\,max}
\DeclareMathOperator{\tr}{tr}
\DeclareMathOperator{\diag}{diag}
\DeclareMathOperator{\rank}{rank}
\DeclareMathOperator{\sign}{sign}
\DeclareMathOperator{\supp}{supp}

% Order notation
\newcommand{\Op}{O_p}
\newcommand{\op}{o_p}

% Common distributions
\newcommand{\Normal}{\mathcal{N}}
\newcommand{\Uniform}{\mathrm{Unif}}

% Function classes
\newcommand{\cF}{\mathcal{F}}
\newcommand{\cH}{\mathcal{H}}
\newcommand{\cG}{\mathcal{G}}
\newcommand{\cX}{\mathcal{X}}
\newcommand{\cY}{\mathcal{Y}}
\newcommand{\cP}{\mathcal{P}}

% Vectors and matrices (bold)
\renewcommand{\vec}[1]{\boldsymbol{#1}}
\newcommand{\mat}[1]{\mathbf{#1}}

% Estimators
\newcommand{\htheta}{\hat{\theta}}
\newcommand{\hthetaML}{\hat{\theta}_{\mathrm{ML}}}

% Add paper-specific notation below
```
