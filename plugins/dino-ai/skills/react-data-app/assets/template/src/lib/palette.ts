// One categorical palette for both themes. Each colour has at least 3:1
// contrast against the light and the dark card background in styles.css, and
// the four stay apart under the common forms of colour blindness. Four is the
// limit: a series named "Other" and any series past the fourth are grey.
export const PALETTE = ['#0072B2', '#D55E00', '#009E73', '#C2639A'] as const;
export const OTHER_COLOUR = '#6F7C87';

const OTHER_NAMES = new Set(['other', 'others', 'all other', 'all others']);

/** Colours for series names, in order of first appearance. */
export function seriesColours(names: string[]): Record<string, string> {
  const colours: Record<string, string> = {};
  let used = 0;
  for (const name of names) {
    if (OTHER_NAMES.has(name.toLowerCase()) || used >= PALETTE.length) {
      colours[name] = OTHER_COLOUR;
    } else {
      colours[name] = PALETTE[used]!;
      used += 1;
    }
  }
  return colours;
}
