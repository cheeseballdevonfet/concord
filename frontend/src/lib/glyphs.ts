// Central home for the non-ASCII glyphs the Meadow design uses. Declared as
// \u escapes so all authored source stays ASCII (preship gate), while the UI
// still renders the exact typography (times sign, arrows, rupee, middot...).
// In JSX, interpolate these ({G.times}) rather than pasting a literal glyph.
export const G = {
  times: '\u00d7',      // x  multiplication sign
  dash: '\u2014',       // --  em dash ("no value" marker)
  minus: '\u2212',      // -   true minus sign
  arrow: '\u2192',      // ->  right arrow
  neArrow: '\u2197',    // up-right arrow (deep-link affordance)
  le: '\u2264',         // <=
  ge: '\u2265',         // >=
  rupee: '\u20b9',      // rupee sign
  caretDown: '\u25be',  // small down triangle (dropdowns)
  middot: '\u00b7',     // middle dot separator
  bullet: '\u2022',     // bullet
} as const;
