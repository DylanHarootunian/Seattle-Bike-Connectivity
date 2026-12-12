%% trb.bst -- minimal BibTeX style for the TRB paper template.
%% Numbered references in order of first citation, formatted as in the
%% TRB Word template:
%%   article        Authors. Title. \textit{Journal}, year. volume:pages.
%%   inproceedings  Authors. Title. Presented at booktitle, address, year.
%%   book           Authors. Title. publisher, address, year.
%%   techreport     Authors. \textit{Title.} number. institution, address, year.
%%   incollection   Authors. Title. In \textit{Booktitle} (Editors, ed.),
%%                  publisher, address, year, pp. pages.
%% Any entry may also carry url and note, printed last.

ENTRY
  { address author booktitle editor institution journal note number pages
    publisher school title type url volume year }
  {}
  {}

INTEGERS { nameptr namesleft numnames }
STRINGS { s t }

FUNCTION {field.or.null}
{ duplicate$ empty$ { pop$ "" } 'skip$ if$ }

FUNCTION {emph}
{ duplicate$ empty$ { pop$ "" } { "\textit{" swap$ * "}" * } if$ }

% acc field -> acc, joined with ", " when both are non-empty
FUNCTION {add.comma.field}
{ duplicate$ empty$
    { pop$ }
    { swap$ duplicate$ empty$ { pop$ } { ", " * swap$ * } if$ }
  if$
}

% First author "Last, F. M.", the rest "F. M. Last"
FUNCTION {format.names}
{ 's :=
  #1 'nameptr :=
  s num.names$ 'numnames :=
  numnames 'namesleft :=
  ""
  { namesleft #0 > }
  { nameptr #1 =
      { s nameptr "{vv~}{ll}{, f.}{, jj}" format.name$ }
      { s nameptr "{f.~}{vv~}{ll}{, jj}" format.name$ }
    if$
    't :=
    nameptr #1 >
      { namesleft #1 >
          { ", " * t * }
          { t "others" = { " et~al." * } { ", and " * t * } if$ }
        if$
      }
      { t * }
    if$
    nameptr #1 + 'nameptr :=
    namesleft #1 - 'namesleft :=
  }
  while$
}

% Editors: all "F. M. Last"
FUNCTION {format.editors}
{ 's :=
  #1 'nameptr :=
  s num.names$ 'numnames :=
  numnames 'namesleft :=
  ""
  { namesleft #0 > }
  { s nameptr "{f.~}{vv~}{ll}{, jj}" format.name$ 't :=
    nameptr #1 >
      { namesleft #1 > { ", " * t * } { " and " * t * } if$ }
      { t * }
    if$
    nameptr #1 + 'nameptr :=
    namesleft #1 - 'namesleft :=
  }
  while$
}

FUNCTION {output.bibitem}
{ newline$ "\bibitem{" write$ cite$ write$ "}" write$ newline$ }

FUNCTION {fin.entry}
{ write$ newline$ }

FUNCTION {authors.block}
{ author empty$ { "" } { author format.names add.period$ " " * } if$ }

FUNCTION {title.block}
{ title empty$ { "" } { title add.period$ " " * } if$ }

FUNCTION {ital.title.block}
{ title empty$ { "" } { "\textit{" title add.period$ * "} " * } if$ }

% appends url and note to the string on the stack
FUNCTION {tail}
{ url empty$ 'skip$ { " \url{" * url * "}." * } if$
  note empty$ 'skip$ { " " * note add.period$ * } if$
}

FUNCTION {article}
{ output.bibitem
  authors.block title.block *
  journal emph year add.comma.field add.period$ *
  volume empty$
    { pages empty$ 'skip$ { " " * pages * add.period$ } if$ }
    { " " * volume *
      pages empty$ 'skip$ { ":" * pages * } if$
      add.period$ }
  if$
  tail fin.entry
}

FUNCTION {book}
{ output.bibitem
  authors.block title.block *
  publisher field.or.null address add.comma.field year add.comma.field
  duplicate$ empty$ 'skip$ { add.period$ } if$ *
  tail fin.entry
}

FUNCTION {inproceedings}
{ output.bibitem
  authors.block title.block *
  "Presented at " booktitle field.or.null *
  address add.comma.field year add.comma.field add.period$ *
  tail fin.entry
}

FUNCTION {techreport}
{ output.bibitem
  authors.block ital.title.block *
  number empty$ 'skip$ { number add.period$ * " " * } if$
  institution field.or.null address add.comma.field year add.comma.field
  duplicate$ empty$ 'skip$ { add.period$ } if$ *
  tail fin.entry
}

FUNCTION {incollection}
{ output.bibitem
  authors.block title.block *
  "In " booktitle emph *
  editor empty$
    'skip$
    { " (" * editor format.editors *
      editor num.names$ #1 > { ", eds.)" } { ", ed.)" } if$ * }
  if$
  publisher add.comma.field address add.comma.field year add.comma.field
  pages empty$ 'skip$ { ", pp. " * pages * } if$
  add.period$ *
  tail fin.entry
}

FUNCTION {thesis}
{ output.bibitem
  authors.block ital.title.block *
  type empty$ { "Thesis" } { type } if$
  school add.comma.field year add.comma.field add.period$ *
  tail fin.entry
}

FUNCTION {misc}
{ output.bibitem
  authors.block title.block *
  year empty$ 'skip$ { year add.period$ * } if$
  tail fin.entry
}

FUNCTION {conference} { inproceedings }
FUNCTION {proceedings} { book }
FUNCTION {inbook} { incollection }
FUNCTION {booklet} { book }
FUNCTION {manual} { techreport }
FUNCTION {mastersthesis} { thesis }
FUNCTION {phdthesis} { thesis }
FUNCTION {unpublished} { misc }
FUNCTION {default.type} { misc }

READ

FUNCTION {begin.bib}
{ preamble$ empty$ 'skip$ { preamble$ write$ newline$ } if$
  "\begin{thebibliography}{99}" write$ newline$
}

FUNCTION {end.bib}
{ newline$ "\end{thebibliography}" write$ newline$ }

EXECUTE {begin.bib}
ITERATE {call.type$}
EXECUTE {end.bib}
