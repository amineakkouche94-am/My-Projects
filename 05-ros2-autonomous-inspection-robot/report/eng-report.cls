%% eng-report.cls — engineering report class used by M. A. Akkouche's project reports.
%% Engine: XeLaTeX (fontspec). Palette: pale yellow, light blue, light grey, muted rose accents.
%% MIT licence, same as the project code.
\NeedsTeXFormat{LaTeX2e}
\ProvidesClass{eng-report}[2026/12/13 v1.1 Engineering report]
\LoadClass[11pt,a4paper]{article}

% ---------- layout ----------
\RequirePackage[a4paper,top=24mm,bottom=24mm,left=24mm,right=22mm,headheight=14pt]{geometry}
\RequirePackage{fontspec}
\RequirePackage{unicode-math}
\setmainfont{LibertinusSerif}[Extension=.otf,UprightFont=*-Regular,BoldFont=*-Semibold,ItalicFont=*-Italic,BoldItalicFont=*-SemiboldItalic]
\setsansfont{Inter}[Scale=0.92,BoldFont={Inter SemiBold},BoldItalicFont={Inter SemiBold Italic},Contextuals=NoAlternate]  % no calt: Inter swaps - : ( ) next to capitals and digits for unencoded glyphs, which breaks copy and search
\setmonofont{Fira Code}[Scale=0.80,RawFeature={-calt;-liga}]  % no ligatures: code must show <= literally
\setmathfont{LibertinusMath-Regular.otf}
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

% ---------- palette ----------
\definecolor{ink}{HTML}{2B2F36}        % body text (charcoal)
\definecolor{inkSoft}{HTML}{5A6270}
\definecolor{paleYellow}{HTML}{FFF6D6}
\definecolor{lightBlue}{HTML}{DCEBF7}
\definecolor{midBlue}{HTML}{3F6E9A}    % headings / links (AA contrast on white)
\definecolor{lightGrey}{HTML}{EEF0F2}
\definecolor{lineGrey}{HTML}{C9CED6}
\definecolor{rose}{HTML}{E8B4B8}
\definecolor{roseDeep}{HTML}{A6474F}   % small warnings / FALSE claims
\color{ink}

\hypersetup{colorlinks=true,linkcolor=midBlue,urlcolor=midBlue,citecolor=midBlue,
  pdfcreator={XeLaTeX, eng-report.cls},bookmarksnumbered=true}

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
\newcommand{\shorttitle}[1]{\def\@shorttitle{#1}}
\reportsubtitle{}\reportprogramme{}\reportstatus{}\reportrepo{}\shorttitle{}
\reporttype{Technical report}\reportversion{1.0}\reportdate{\today}

\AtBeginDocument{\hypersetup{pdftitle={\@reporttitle},pdfauthor={\@reportauthor},
  pdfsubject={\@reporttype},pdfkeywords={\@shorttitle}}}

% ---------- headings ----------
\titleformat{\section}{\sffamily\Large\bfseries\color{midBlue}}{\thesection}{0.7em}{}
\titleformat{\subsection}{\sffamily\large\bfseries\color{ink}}{\thesubsection}{0.6em}{}
\titleformat{\subsubsection}{\sffamily\normalsize\bfseries\color{inkSoft}}{\thesubsubsection}{0.5em}{}
\titlespacing*{\section}{0pt}{1.6ex plus .4ex}{0.9ex}
\titlespacing*{\subsection}{0pt}{1.3ex plus .3ex}{0.6ex}
\setlength{\parindent}{0pt}
\setlength{\parskip}{0.55em plus 0.15em}
\linespread{1.06}
\setlist{itemsep=0.15em,topsep=0.3em,leftmargin=1.4em}

% ---------- header / footer ----------
\pagestyle{fancy}
\fancyhf{}
\renewcommand{\headrulewidth}{0.4pt}
\renewcommand{\headrule}{\color{lineGrey}\hrule height\headrulewidth}
\fancyhead[L]{\sffamily\footnotesize\color{inkSoft}\@shorttitle}
\fancyhead[R]{\sffamily\footnotesize\color{inkSoft}\@reportauthor}
\fancyfoot[L]{\sffamily\footnotesize\color{inkSoft}\@reporttype\ \textbullet\ v\@reportversion}
\fancyfoot[R]{\sffamily\footnotesize\color{inkSoft}\thepage\,/\,\pageref*{LastPage}}
\fancypagestyle{plain}{\fancyhf{}\renewcommand{\headrulewidth}{0pt}%
  \fancyfoot[R]{\sffamily\footnotesize\color{inkSoft}\thepage\,/\,\pageref*{LastPage}}}

% ---------- captions, tables ----------
\captionsetup{font={small,sf},labelfont={bf,color=midBlue},skip=4pt}
\renewcommand{\arraystretch}{1.18}
\newcommand{\thead}[1]{\sffamily\bfseries\small #1}
\newcommand{\headrow}{\rowcolor{lightBlue}}
\newcolumntype{Y}{>{\raggedright\arraybackslash}X}

% ---------- callout boxes ----------
\newtcolorbox{evidencebox}[1][Note]{enhanced,colback=paleYellow,colframe=paleYellow!60!rose,
  boxrule=0.5pt,arc=2pt,left=7pt,right=7pt,top=5pt,bottom=5pt,fonttitle=\sffamily\bfseries\small,
  coltitle=ink,colbacktitle=paleYellow!70!rose,title=#1,breakable}
\newtcolorbox{notebox}[1][Note]{enhanced,colback=lightBlue!55,colframe=lightBlue!80!midBlue,
  boxrule=0.5pt,arc=2pt,left=7pt,right=7pt,top=5pt,bottom=5pt,fonttitle=\sffamily\bfseries\small,
  coltitle=ink,colbacktitle=lightBlue,title=#1,breakable}
\newtcolorbox{warnbox}[1][Correction]{enhanced,colback=rose!18,colframe=rose,
  boxrule=0.5pt,arc=2pt,left=7pt,right=7pt,top=5pt,bottom=5pt,fonttitle=\sffamily\bfseries\small,
  coltitle=ink,colbacktitle=rose!45,title=#1,breakable}
\newcommand{\statustag}[1]{\tcbox[on line,colback=lightGrey,colframe=lightGrey,boxrule=0pt,arc=2pt,
  left=2pt,right=2pt,top=0.5pt,bottom=0.5pt]{\sffamily\scriptsize\textsc{#1}}}

% ---------- code listings ----------
\lstdefinestyle{eng}{basicstyle=\ttfamily\footnotesize,backgroundcolor=\color{lightGrey!70},
  frame=single,rulecolor=\color{lineGrey},framerule=0.4pt,xleftmargin=4pt,xrightmargin=4pt,
  numbers=left,numberstyle=\tiny\color{inkSoft},numbersep=6pt,breaklines=true,
  breakatwhitespace=false,columns=fullflexible,keepspaces=true,showstringspaces=false,
  keywordstyle=\color{midBlue}\bfseries,commentstyle=\color{inkSoft},
  stringstyle=\color{roseDeep},tabsize=2,captionpos=b,aboveskip=6pt,belowskip=6pt}
\lstset{style=eng}
\lstdefinelanguage{ARMasm}{morekeywords={mov,movs,movw,movt,mvn,ldr,ldrb,ldrh,ldrsh,ldrsb,str,strb,strh,add,adds,sub,subs,mul,cmp,it,ite,b,bl,bx,bne,blo,cbz,push,pop,mrs,lsls,rsb},
  sensitive=false,comment=[l]{@},morecomment=[l]{//},morestring=[b]"}
\lstdefinelanguage{VHDL08}[]{VHDL}{morekeywords={rising_edge,to_signed,to_unsigned,resize,shift_right,signed,unsigned,std_logic,std_logic_vector,natural,integer,boolean,generic,assert,report,severity,others}}

% ---------- title page ----------
\newcommand{\metalabel}[1]{\textcolor{inkSoft}{\sffamily\small #1}}
\renewcommand{\maketitle}{%
  \thispagestyle{empty}%
  \begin{tikzpicture}[remember picture,overlay]
    \fill[lightBlue] (current page.north west) rectangle ([yshift=-62mm]current page.north east);
    \fill[paleYellow] ([yshift=-62mm]current page.north west) rectangle ([yshift=-66mm]current page.north east);
    \fill[rose!60] ([yshift=-66mm]current page.north west) rectangle ([yshift=-67mm]current page.north east);
  \end{tikzpicture}%
  \vspace*{4mm}
  {\sffamily\small\color{inkSoft}\MakeUppercase{\@reporttype}\par}
  \vspace{5mm}
  {\raggedright\sffamily\fontsize{24}{29}\selectfont\bfseries\color{ink}\@reporttitle\par}
  \vspace{3mm}
  {\raggedright\sffamily\large\color{inkSoft}\@reportsubtitle\par}
  \vspace{24mm}
  \begin{tabularx}{\linewidth}{@{}p{32mm}Y@{}}
    \metalabel{Author} & \@reportauthor\\
    \ifx\@reportprogramme\@empty\else \metalabel{Programme} & \@reportprogramme\\\fi
    \metalabel{Edition} & v\@reportversion\ \textbullet\ \@reportdate\\
    \ifx\@reportstatus\@empty\else \metalabel{Status} & \@reportstatus\\\fi
    \ifx\@reportrepo\@empty\else \metalabel{Repository} & \@reportrepo\\\fi
  \end{tabularx}
  \vspace{8mm}
}
\RequirePackage{tikz}
\usetikzlibrary{positioning,arrows.meta,shapes.geometric,calc,fit}
\tikzset{blk/.style={draw=midBlue,fill=lightBlue,rounded corners=2pt,minimum height=9mm,
  minimum width=24mm,align=center,font=\sffamily\small},
  blkY/.style={blk,draw=paleYellow!50!ink,fill=paleYellow},
  blkR/.style={blk,draw=roseDeep!70,fill=rose!35},
  arr/.style={-{Stealth[length=2.2mm]},draw=inkSoft,thick}}
\endinput
