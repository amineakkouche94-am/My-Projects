%% eng-report.cls -- technical report class for M. A. Akkouche's project reports.
%% Engine: XeLaTeX. Latin Modern text and math, black on white, booktabs tables.
%% MIT licence, same as the project code.
\NeedsTeXFormat{LaTeX2e}
\ProvidesClass{eng-report}[2026/12/18 v2.0 Technical report]
\LoadClass[11pt,a4paper]{article}

% ---------- layout and fonts ----------
\RequirePackage[a4paper,top=27mm,bottom=27mm,left=27mm,right=27mm,headheight=14pt]{geometry}
\RequirePackage{fontspec}
\RequirePackage{unicode-math}
\setmainfont{Latin Modern Roman}[SmallCapsFont={Latin Modern Roman Caps}]
\setsansfont{Latin Modern Sans}
\setmonofont{lmmono10-regular.otf}[BoldFont=lmmonolt10-bold.otf,ItalicFont=lmmono10-italic.otf]
\setmathfont{Latin Modern Math}
\RequirePackage{microtype}
\RequirePackage{xcolor}
\RequirePackage{graphicx}
\RequirePackage{booktabs,tabularx,array,longtable,multirow}
\RequirePackage{colortbl}
\RequirePackage{enumitem}
\RequirePackage{titlesec}
\RequirePackage{fancyhdr}
\RequirePackage{caption}
\RequirePackage{float}
\RequirePackage{listings}
\RequirePackage[most]{tcolorbox}
\RequirePackage{siunitx}
\RequirePackage{amsmath}
\RequirePackage[hyphens]{url}
\RequirePackage{hyperref}
\RequirePackage{bookmark}
\RequirePackage[capitalise,noabbrev]{cleveref}
\RequirePackage{lastpage}
\RequirePackage{csquotes}

% ---------- colours: black ink, greys for diagrams ----------
% The names are kept so that the diagrams of every report compile unchanged.
\definecolor{ink}{gray}{0}
\definecolor{inkSoft}{gray}{0.35}
\definecolor{midBlue}{gray}{0}
\definecolor{lightBlue}{gray}{0.92}
\definecolor{paleYellow}{gray}{0.97}
\definecolor{lightGrey}{gray}{0.94}
\definecolor{lineGrey}{gray}{0.70}
\definecolor{rose}{gray}{0.78}
\definecolor{roseDeep}{gray}{0.15}

\hypersetup{colorlinks=true,linkcolor=black,urlcolor=black,citecolor=black,
  pdfcreator={XeLaTeX},bookmarksnumbered=true}
\urlstyle{tt}

% ---------- metadata macros ----------
\newcommand{\reporttitle}[1]{\def\@reporttitle{#1}}
\newcommand{\reportsubtitle}[1]{\def\@reportsubtitle{#1}}
\newcommand{\reportauthor}[1]{\def\@reportauthor{#1}}
\newcommand{\reportprogramme}[1]{\def\@reportprogramme{#1}}
\newcommand{\reporttype}[1]{\def\@reporttype{#1}}
\newcommand{\reportversion}[1]{\def\@reportversion{#1}}
\newcommand{\reportdate}[1]{\def\@reportdate{#1}}
\newcommand{\reportstatus}[1]{\def\@reportstatus{#1}}
\newcommand{\reportrepo}[1]{\def\@reportrepo{#1}}
\newcommand{\reportlink}[1]{\def\@reportlink{#1}}
\newcommand{\shorttitle}[1]{\def\@shorttitle{#1}}
\reportsubtitle{}\reportprogramme{}\reportstatus{}\reportrepo{}\reportlink{}\shorttitle{}
\reporttype{Technical report}\reportversion{1.0}\reportdate{\today}

\AtBeginDocument{\hypersetup{pdftitle={\@reporttitle},pdfauthor={\@reportauthor},
  pdfsubject={\@reporttype},pdfkeywords={\@shorttitle}}}

% ---------- headings ----------
\titleformat{\section}{\normalfont\Large\bfseries}{\thesection}{1em}{}
\titleformat{\subsection}{\normalfont\large\bfseries}{\thesubsection}{1em}{}
\titleformat{\subsubsection}{\normalfont\normalsize\bfseries}{\thesubsubsection}{1em}{}
\titleformat{\paragraph}[runin]{\normalfont\normalsize\bfseries}{}{0pt}{}[.]
\titlespacing*{\section}{0pt}{3.2ex plus 1ex minus .2ex}{1.6ex plus .2ex}
\titlespacing*{\subsection}{0pt}{2.6ex plus 1ex minus .2ex}{1.1ex plus .2ex}
\titlespacing*{\paragraph}{0pt}{1.2ex plus .5ex}{0.6em}
\setlength{\parindent}{1.5em}
\setlength{\parskip}{0.25em plus 0.1em}
\linespread{1.04}
\setlist{itemsep=0.1em,topsep=0.35em,leftmargin=1.8em}

% ---------- header / footer ----------
\pagestyle{fancy}
\fancyhf{}
\renewcommand{\headrulewidth}{0.4pt}
\fancyhead[L]{\small\itshape\@shorttitle}
\fancyhead[R]{\small\itshape\@reportauthor}
\fancyfoot[C]{\small\thepage}
\fancypagestyle{plain}{\fancyhf{}\renewcommand{\headrulewidth}{0pt}\fancyfoot[C]{\small\thepage}}

% ---------- captions, tables ----------
\captionsetup{font=small,labelfont=bf,labelsep=period,skip=6pt}
\renewcommand{\arraystretch}{1.15}
\newcommand{\thead}[1]{\bfseries #1}
\newcommand{\headrow}{}
\newcolumntype{Y}{>{\raggedright\arraybackslash}X}

% ---------- abstract and framed remarks ----------
\newenvironment{notebox}[1][Summary]{%
  \par\addvspace{0.6em}\begin{center}\small\bfseries #1\end{center}\vspace{-0.9em}%
  \begin{list}{}{\setlength{\leftmargin}{2.2em}\setlength{\rightmargin}{2.2em}\setlength{\listparindent}{1.2em}%
  \setlength{\parsep}{0.2em}}\item\relax\small}{\end{list}\par\addvspace{0.4em}}
\tcbset{remark/.style={breakable,sharp corners,colback=white,colframe=black,boxrule=0.4pt,
  left=6pt,right=6pt,top=4pt,bottom=4pt,fonttitle=\small\bfseries,coltitle=black,colbacktitle=white,
  titlerule=0.4pt,titlerule style=black}}
\newtcolorbox{evidencebox}[1][Note]{remark,title=#1}
\newtcolorbox{warnbox}[1][Correction]{remark,title=#1}
\newcommand{\statustag}[1]{\textsc{#1}}

% ---------- code listings ----------
\lstdefinestyle{eng}{basicstyle=\ttfamily\small,frame=tb,framerule=0.4pt,rulecolor=\color{black},
  xleftmargin=1.2em,numbers=left,numberstyle=\tiny\color{inkSoft},numbersep=7pt,breaklines=true,
  breakatwhitespace=false,columns=fullflexible,keepspaces=true,showstringspaces=false,
  keywordstyle=\bfseries,commentstyle=\itshape\color{inkSoft},stringstyle=\color{black},
  tabsize=2,captionpos=b,aboveskip=8pt,belowskip=8pt}
\lstset{style=eng}
\lstdefinelanguage{ARMasm}{morekeywords={mov,movs,movw,movt,mvn,ldr,ldrb,ldrh,ldrsh,ldrsb,str,strb,strh,add,adds,sub,subs,mul,cmp,it,ite,b,bl,bx,bne,blo,cbz,push,pop,mrs,lsls,rsb},
  sensitive=false,comment=[l]{@},morecomment=[l]{//},morestring=[b]"}
\lstdefinelanguage{VHDL08}[]{VHDL}{morekeywords={rising_edge,to_signed,to_unsigned,resize,shift_right,signed,unsigned,std_logic,std_logic_vector,natural,integer,boolean,generic,assert,report,severity,others}}

% ---------- title page: title, author, link ----------
\renewcommand{\maketitle}{%
  \begin{titlepage}
  \centering
  \vspace*{0.28\textheight}
  {\LARGE\bfseries\@reporttitle\par}
  \vspace{2.4em}
  {\large\@reportauthor\par}
  \vspace{1.4em}
  \ifx\@reportlink\@empty\else{\small\url{\@reportlink}\par}\fi
  \vfill
  \end{titlepage}%
  \setcounter{page}{1}}
\RequirePackage{tikz}
\usetikzlibrary{positioning,arrows.meta,shapes.geometric,calc,fit}
\tikzset{blk/.style={draw=black,fill=lightBlue,minimum height=9mm,
  minimum width=24mm,align=center,font=\small},
  blkY/.style={blk,fill=paleYellow},
  blkR/.style={blk,fill=rose!45},
  arr/.style={-{Stealth[length=2.2mm]},draw=black,semithick}}
\endinput
