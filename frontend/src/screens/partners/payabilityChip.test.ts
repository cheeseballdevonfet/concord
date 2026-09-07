import { describe, expect, it } from 'vitest';
import { NO_REASON_RECORDED, payabilityChip } from './payabilityChip';

// AUD-P6-005. RED before the chip existed: `payabilityChip` was not a module,
// and PartnerRow did not declare is_payable / non_payable_reason at all, so
// the values the serializer sends were unreachable from the only partner
// directory in the app.
describe('payabilityChip', () => {
  it('shows nothing for a payable partner', () => {
    expect(payabilityChip({ is_payable: true, non_payable_reason: null }))
      .toBeNull();
    // A reason on a payable partner is stale data, not a chip: the switch
    // is what decides, never the leftover text beside it.
    expect(payabilityChip({ is_payable: true, non_payable_reason: 'old note' }))
      .toBeNull();
  });

  it('names the state and carries the whole reason on the title', () => {
    const chip = payabilityChip({
      is_payable: false,
      non_payable_reason:
        "BeyondSure's own in-house business (D-04) - booked in the closure "
        + 'file, never paid commission.',
    });
    expect(chip).not.toBeNull();
    expect(chip!.label).toBe('NON-PAYABLE');
    // The full sentence, not a truncation - a cut sentence reads as a label.
    expect(chip!.title).toContain('in-house business (D-04)');
    expect(chip!.title).toContain('never paid commission');
  });

  it('says the same word as the other two screens', () => {
    // The invoice table and the master-payout row already render this
    // state. One state with two names across screens is how a reader
    // decides they are two different things.
    expect(payabilityChip({ is_payable: false, non_payable_reason: 'x' })!.label)
      .toBe('NON-PAYABLE');
  });

  it('never invents a reason it does not have', () => {
    for (const reason of [null, '', '   ']) {
      const chip = payabilityChip({ is_payable: false, non_payable_reason: reason });
      expect(chip!.title).toBe(NO_REASON_RECORDED);
    }
  });
});
