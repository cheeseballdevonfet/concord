// Central home for the non-ASCII glyphs the Meadow design uses. Declared as
// \u escapes so all authored source stays ASCII (preship gate), while the UI
// still renders the exact typography (times sign, arrows, rupee, middot...).
// In JSX, interpolate these ({G.times}) rather than pasting a literal glyph.
export const G = {
  times: '\u00d7',      // x  multiplication sign
  divide: '\u00f7',     // /  division sign (the GST-inclusive /(1+GST%) step)
  dash: '\u2014',       // --  em dash ("no value" marker)
  minus: '\u2212',      // -   true minus sign
  arrow: '\u2192',      // ->  right arrow
  neArrow: '\u2197',    // up-right arrow (deep-link affordance)
  up: '\u2191',         // up arrow (positive trend delta)
  down: '\u2193',       // down arrow (negative trend delta)
  le: '\u2264',         // <=
  ge: '\u2265',         // >=
  rupee: '\u20b9',      // rupee sign
  caretDown: '\u25be',  // small down triangle (dropdowns)
  middot: '\u00b7',     // middle dot separator
  bullet: '\u2022',     // bullet
  ellipsis: '\u2026',   // ...  (Pending / awaiting-insurer status)
  check: '\u2713',      // check mark (Reconciled status)
  doubleBar: '\u2016',  // double vertical bar (On Hold status)
  triangle: '\u25b3',   // white up-pointing triangle (Mismatch status)
  plus: '+',            // plus (GST addition step in the calc chain)
  quoteL: '\u201c',     // left double quote (raw-source name provenance)
  quoteR: '\u201d',     // right double quote
  quoteSL: '\u2018',    // left single quote (flash: Mapping 'X' saved.)
  quoteSR: '\u2019',    // right single quote
} as const;
