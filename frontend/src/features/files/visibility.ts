type Visibility = { hidden: boolean; effectivelyHidden: boolean };

export const countHidden = (items: Visibility[]): number => items.filter((i) => i.effectivelyHidden).length;

/** Hidden only because an ancestor folder is hidden (the own flag is off). */
export const inheritedOnly = (i: Visibility): boolean => i.effectivelyHidden && !i.hidden;
