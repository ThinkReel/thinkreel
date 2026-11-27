/*!
 * SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
 * Copyright (c) 2026 ThinkReel
 */

export function budgetTotals(project) {
  const ledger = project.ledger || [];
  const settlements = new Map();
  for (const entry of ledger) {
    const match = /^settlement:(\d+):(usage|estimate)$/.exec(entry.purpose);
    if (match) settlements.set(Number(match[1]), { entry, basis: match[2] });
  }
  let known = 0, estimated = 0;
  ledger.forEach((entry, index) => {
    if (entry.purpose.startsWith("settlement:")) return;
    const settlement = settlements.get(index);
    if (!settlement) estimated += entry.reserved_cny;
    else if (settlement.basis === "usage") known += settlement.entry.units;
    else estimated += settlement.entry.units;
  });
  if (!ledger.length) estimated = project.reserved_cny || 0;
  return { known, estimated };
}
