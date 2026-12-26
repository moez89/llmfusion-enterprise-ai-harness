// Credit display helpers. 1 credit = 1 cent of PAYG-rate usage, so the
// stored cent amount IS the credit count — formatting is the only change.
export function creditAmount(cents) {
  return Number(cents || 0).toLocaleString('en-US');
}

export function formatCredits(cents) {
  return `${creditAmount(cents)} credits`;
}
