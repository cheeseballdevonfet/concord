import { describe, expect, it } from 'vitest';
import { blockedActionNotes } from './blockedActions';

const prem = (can: boolean, blocked: string | null) => ({
  can_correct: can, blocked, net_premium: '100.00', od_amount: null,
});
const unl = (inPayout: boolean, can: boolean, blocked: string | null) => ({
  in_payout: inPayout, can_unlink: can, blocked, batch_id: 1, batch_status: 'GENERATED',
});

describe('blockedActionNotes', () => {
  it('says why each refused button is missing, in the server words', () => {
    expect(blockedActionNotes({
      premium_correction: prem(true, 'REFUSED: record 7 is APPROVED.'),
      payout_unlink: unl(true, true, 'This record is approved.'),
    })).toEqual([
      'Correct premium is not offered: REFUSED: record 7 is APPROVED.',
      'Take out of payout is not offered: This record is approved.',
    ]);
  });

  it('says nothing when the button is offered', () => {
    expect(blockedActionNotes({
      premium_correction: prem(true, null), payout_unlink: unl(true, true, null),
    })).toEqual([]);
  });

  it('says nothing to a role that could never press it', () => {
    expect(blockedActionNotes({
      premium_correction: prem(false, 'blocked'), payout_unlink: unl(true, false, 'blocked'),
    })).toEqual([]);
  });

  it('says nothing about taking out a record that is in no payout', () => {
    expect(blockedActionNotes({ payout_unlink: unl(false, true, 'not in a payout') }))
      .toEqual([]);
  });
});
