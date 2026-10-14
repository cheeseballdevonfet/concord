import { describe, expect, it } from 'vitest';
import type { LedgerRow } from '../../api/types';
import {
  compactLabel, compositeStatus, groupAmount, gstAction, gstStatusMeta,
  hasRecovery, isOutstanding, settleFigure,
  normalizeAmount, orDash, outstandingTracks, paymentAction,
  paymentStatusMeta, tdsAction, tdsStatusMeta, toPaise, validateAmount,
  validateChallan, validateDate, validatePaidOn, validatePeriod,
  validateReference, localIsoDate, validateResetReason, canResetPayment,
} from './ledgerLogic';

// Built from escapes so the authored test stays ASCII (preship gate).
const DASH = '\u2014';   // em dash

function row(patch: Partial<LedgerRow>): LedgerRow {
  return {
    batch_id: 1,
    partner_id: 1,
    partner: 'Patel and Co',
    run_no: 1,
    net_payable: '44070.00',
    adjustments: '0.00',          // ADJ-1 build note 4: nothing printed
    recovered: '0.00',            // GAP-S5a R2: nothing netted
    amount_payable: '44070.00',
    tds: '900.00',
    payment_status: 'PENDING',
    payment_status_label: 'Pending',
    amount_paid: null,
    balance_payable: '44070.00', // LEDGER-UX-1: nothing recorded yet
    payment_transfers: 0,
    payment_blocked_reason: null,
    paid_on: null,
    payment_reference: '',
    tds_status: 'PENDING',
    tds_status_label: 'Pending',
    tds_deposited_on: null,
    tds_challan_ref: '',
    drift_reason: null,          // PAY-1: the batch still matches the sheet
    gst_registered: true,
    gst_status: 'AWAITING',
    gst_status_label: 'Awaiting partner deposit',
    gst_period: '',
    notes: '',
    has_entry: false,
    history: [],
    ...patch,
  };
}

// The five spec rows (mockup-spec section 7).
const ANAND = row({
  batch_id: 1, partner: 'Anand Insure', net_payable: '13920.00', tds: '240.00',
  payment_status: 'PAID', payment_status_label: 'Paid', amount_paid: '13920.00',
  paid_on: '2026-07-31', payment_reference: 'UTR-AX-20260731-7714',
  tds_status: 'DEPOSITED', tds_status_label: 'Deposited',
  tds_deposited_on: '2026-07-31', tds_challan_ref: 'CIN-TDS-2026Q1-0007714',
  gst_registered: true, gst_status: 'DEPOSITED',
  gst_status_label: 'Deposited by partner', gst_period: '2026-07',
  has_entry: true,
});
const SUNDAR = row({
  batch_id: 2, partner: 'Sundar Associates', net_payable: '11286.00',
  tds: '114.00', payment_status: 'PAID', payment_status_label: 'Paid',
  amount_paid: '11286.00', paid_on: '2026-07-31',
  payment_reference: 'UTR-SD-20260731-5120',
  tds_status: 'DEPOSITED', tds_status_label: 'Deposited',
  tds_challan_ref: 'CIN-TDS-2026Q1-0005120',
  gst_registered: false, gst_status: 'NA',
  gst_status_label: 'Not applicable (non-GST partner)', has_entry: true,
});
const PATEL = row({
  batch_id: 3, payment_status: 'PARTIAL', payment_status_label: 'Partially paid',
  amount_paid: '22035.00', paid_on: '2026-07-28',
  payment_reference: 'UTR-PT-20260731-3098', has_entry: true,
});
const GREENLEAF = row({
  batch_id: 4, partner: 'GreenLeaf Advisors', net_payable: '51663.00',
  tds: '1056.00', tds_status: 'DEPOSITED', tds_status_label: 'Deposited',
  tds_deposited_on: '2026-07-31', tds_challan_ref: 'CIN-TDS-2026Q1-0003114',
  has_entry: true,
});
const NIRMALA = row({
  batch_id: 5, partner: 'Nirmala Brokers', net_payable: '8400.00',
  tds: '144.00', has_entry: false,
});

describe('status meta', () => {
  it('never invents a color outside the locked token set', () => {
    // The signed-off mockup used an amber --warn that does NOT exist in
    // tokens.css; Partial/Awaiting ride --hold instead (spec build note 3).
    const tones = [
      paymentStatusMeta('PAID'), paymentStatusMeta('PARTIAL'),
      paymentStatusMeta('PENDING'), tdsStatusMeta('DEPOSITED'),
      tdsStatusMeta('PENDING'), tdsStatusMeta('NA'),
      gstStatusMeta('DEPOSITED'), gstStatusMeta('AWAITING'), gstStatusMeta('NA'),
    ];
    const allowed = /^var\(--(ok|hold|sub|faint|chip|ink)(-bg|-row|-strong)?\)$|^transparent$/;
    for (const t of tones) {
      expect(t.fg).toMatch(allowed);
      expect(t.bg).toMatch(allowed);
      expect(t.row).toMatch(allowed);
      expect(t.mark).toMatch(allowed);
      expect(t.glyph.length).toBeGreaterThan(0);   // shape cue, never color alone
    }
  });

  it('tints only the outstanding-payment rows', () => {
    expect(paymentStatusMeta('PAID').row).toBe('transparent');
    expect(paymentStatusMeta('PARTIAL').row).not.toBe('transparent');
    expect(paymentStatusMeta('PENDING').row).not.toBe('transparent');
  });
});

describe('isOutstanding / outstandingTracks', () => {
  it('is the payment question only', () => {
    expect(isOutstanding(ANAND)).toBe(false);
    expect(isOutstanding(SUNDAR)).toBe(false);
    expect(isOutstanding(PATEL)).toBe(true);
    expect(isOutstanding(GREENLEAF)).toBe(true);
    expect(isOutstanding(NIRMALA)).toBe(true);
  });

  it('counts a pending TDS and an awaiting GST, never an NA one', () => {
    expect(outstandingTracks(ANAND)).toEqual([]);
    expect(outstandingTracks(SUNDAR)).toEqual([]);          // TDS done, GST NA
    expect(outstandingTracks(PATEL)).toEqual(['TDS', 'GST']);
    expect(outstandingTracks(GREENLEAF)).toEqual(['GST']);  // TDS deposited
  });
});

describe('compositeStatus (the drawer verdict, spec states 6-9)', () => {
  it('reads "Fully settled" when all three tracks are closed', () => {
    expect(compositeStatus(ANAND).label).toBe('Fully settled');
  });

  it('names the non-GST case so an NA never reads as an omission', () => {
    expect(compositeStatus(SUNDAR).label).toBe('Fully settled ' + DASH + ' no GST due');
  });

  it('leads with the partial payment and lists what is owed', () => {
    expect(compositeStatus(PATEL).label)
      .toBe('Payment partial ' + DASH + ' TDS + GST outstanding');
  });

  it('leads with the payment when nothing is paid at all', () => {
    // Not paying is the headline; the per-track chips carry the detail.
    expect(compositeStatus(NIRMALA).label).toBe('Awaiting payment');
    expect(compositeStatus(GREENLEAF).label).toBe('Awaiting payment');
  });

  it('says so when the money is paid but a deposit is still owed', () => {
    const paidButOwing = row({
      payment_status: 'PAID', amount_paid: '44070.00', has_entry: true,
    });
    expect(compositeStatus(paidButOwing).label)
      .toBe('Paid ' + DASH + ' TDS + GST outstanding');
  });
});

describe('record-action availability (spec section 4.5)', () => {
  it('keeps payment open while pending or partial (a top-up is allowed)', () => {
    expect(paymentAction(PATEL)).toEqual({ kind: 'open' });
    expect(paymentAction(NIRMALA)).toEqual({ kind: 'open' });
  });

  // LEDGER-UX-1: a part payment replaced before the rule takes no transfer.
  it('disables payment with the server reason when recording is blocked', () => {
    const replaced = row({
      payment_status: 'PARTIAL', amount_paid: '250.00', has_entry: true,
      payment_blocked_reason: 'This payout\'s part payment was recorded again.',
    });
    expect(paymentAction(replaced)).toEqual({
      kind: 'blocked',
      reason: 'This payout\'s part payment was recorded again.',
    });
  });

  it('makes a recorded track READ-ONLY - the action disappears, not disabled', () => {
    // A disabled "you already did this" button is noise on a closed record.
    expect(paymentAction(ANAND)).toEqual({ kind: 'done' });
    expect(tdsAction(ANAND)).toEqual({ kind: 'done' });
    expect(gstAction(ANAND)).toEqual({ kind: 'done' });
    expect(paymentAction(SUNDAR)).toEqual({ kind: 'done' });
    expect(tdsAction(SUNDAR)).toEqual({ kind: 'done' });
  });

  it('disables TDS with a reason on a zero-TDS batch (spec state 17)', () => {
    const noTds = row({ tds: '0.00', tds_status: 'NA' });
    expect(tdsAction(noTds)).toEqual({
      kind: 'blocked', reason: 'This batch carries no TDS to deposit.',
    });
    expect(tdsAction(PATEL)).toEqual({ kind: 'open' });
  });

  it('disables GST for a non-GST partner, naming them (spec state 18)', () => {
    expect(gstAction(SUNDAR)).toEqual({
      kind: 'blocked',
      reason: 'Sundar Associates is not GST-registered ' + DASH
        + ' there is no GST deposit to record.',
    });
    expect(gstAction(PATEL)).toEqual({ kind: 'open' });
  });

  it('blocks every track on a DRAFT batch with no computed net', () => {
    const draft = row({ net_payable: null, tds: null, tds_status: 'NA' });
    for (const act of [paymentAction(draft), tdsAction(draft), gstAction(draft)]) {
      expect(act.kind).toBe('blocked');
      expect(act.kind === 'blocked' && act.reason).toMatch(/no computed totals/);
    }
  });
});

describe('toPaise', () => {
  it('parses by string so equality never rides binary floating point', () => {
    expect(toPaise('44070.00')).toBe(4407000);
    expect(toPaise('0.01')).toBe(1);
    expect(toPaise('1.1')).toBe(110);
    expect(toPaise('.5')).toBe(50);
    expect(toPaise('1000')).toBe(100000);
  });

  it('strips grouping the mockup displays but the server would reject', () => {
    expect(toPaise('22,035.00')).toBe(2203500);
    expect(toPaise('1,29,339.00')).toBe(12933900);
  });

  it('is null for anything unusable - never a silent 0', () => {
    for (const bad of ['', 'abc', '-5', '1e3', '44070.001', 'NaN', 'Infinity']) {
      expect(toPaise(bad)).toBeNull();
    }
    expect(toPaise(null)).toBeNull();
  });

  it('0.1 + 0.2 style sums cannot desync a PAID equality check', () => {
    // The exact trap this function exists for: 30.00 in paise is 3000, and
    // three 10.00 payments sum to precisely that.
    expect(toPaise('10.00')! * 3).toBe(toPaise('30.00'));
  });
});

describe('normalizeAmount', () => {
  it('sends the server a plain decimal (its parser rejects commas)', () => {
    expect(normalizeAmount('22,035.00')).toBe('22035.00');
    expect(normalizeAmount(' 44070.00 ')).toBe('44070.00');
  });
});

describe('groupAmount', () => {
  it('groups the prefill Indian-style for display', () => {
    expect(groupAmount('184813.55')).toBe('1,84,813.55');
    expect(groupAmount('22035')).toBe('22,035.00');
  });

  it('round-trips back to exactly what the server sent', () => {
    // The display grouping must never change the figure that is POSTed.
    for (const raw of ['184813.55', '44070.00', '8400.00', '0.01']) {
      expect(normalizeAmount(groupAmount(raw))).toBe(
        String(Number(raw).toFixed(2)));
      expect(toPaise(groupAmount(raw))).toBe(toPaise(raw));
    }
  });

  it('passes an unparseable value through rather than inventing one', () => {
    expect(groupAmount(null)).toBe('');
  });
});

describe('validateAmount (spec section 9)', () => {
  const NET = '44070.00';

  it('accepts an exact full settlement as PAID', () => {
    expect(validateAmount('44070.00', 'PAID', NET)).toBeNull();
    expect(validateAmount('44,070.00', 'PAID', NET)).toBeNull();
  });

  it('accepts a part payment below the net as PARTIAL', () => {
    expect(validateAmount('22035.00', 'PARTIAL', NET)).toBeNull();
  });

  it('refuses an amount over the net, quoting both figures', () => {
    const err = validateAmount('60000.00', 'PAID', NET);
    expect(err).toContain('exceeds the amount payable');
    expect(err).toContain('60,000.00');
    expect(err).toContain('44,070.00');
  });

  it('refuses a PAID that does not settle the full net', () => {
    expect(validateAmount('22035.00', 'PAID', NET))
      .toMatch(/A PAID payment must settle the full amount payable/);
  });

  it('refuses a PARTIAL equal to the net', () => {
    expect(validateAmount('44070.00', 'PARTIAL', NET))
      .toMatch(/A PARTIAL payment must be less than the amount payable/);
  });

  // GAP-S5a R2: the settle figure is the amount payable, and a batch
  // recovered in full settles at exactly 0.00 (PAID only).
  it('settles against the amount payable, not the members net', () => {
    const r = row({ net_payable: '17400.00', recovered: '5000.00',
      amount_payable: '12400.00' });
    expect(settleFigure(r)).toBe('12400.00');
    expect(hasRecovery(r)).toBe(true);
    expect(hasRecovery(row({}))).toBe(false);
    expect(validateAmount('12400.00', 'PAID', settleFigure(r))).toBeNull();
    expect(validateAmount('17400.00', 'PAID', settleFigure(r)))
      .toContain('exceeds the amount payable');
  });

  it('allows a PAID of 0.00 only when the amount payable is 0.00', () => {
    expect(validateAmount('0.00', 'PAID', '0.00')).toBeNull();
    expect(validateAmount('0.00', 'PARTIAL', '0.00'))
      .toBe('The amount paid must be positive.');
    expect(validateAmount('0.00', 'PAID', NET))
      .toBe('The amount paid must be positive.');
  });

  it('refuses sub-paise precision (the server stores 2dp)', () => {
    expect(validateAmount('999.999', 'PARTIAL', NET))
      .toBe('An amount may have at most two decimal places (paise).');
  });

  it('refuses a non-positive or unparseable amount', () => {
    expect(validateAmount('0', 'PARTIAL', NET))
      .toBe('The amount paid must be positive.');
    expect(validateAmount('0.00', 'PARTIAL', NET))
      .toBe('The amount paid must be positive.');
    expect(validateAmount('', 'PAID', NET)).toBe('An amount is required.');
    expect(validateAmount('abc', 'PAID', NET)).toMatch(/plain amount/);
    expect(validateAmount('-5', 'PAID', NET)).toMatch(/plain amount/);
  });

  it('defers to the server when the batch has no computed net', () => {
    expect(validateAmount('100.00', 'PAID', null)).toBeNull();
  });
});

describe('required-evidence validators', () => {
  it('requires a payment reference and says why', () => {
    expect(validateReference('  ')).toMatch(/never generates one/);
    expect(validateReference('UTR-PT-20260731-3098')).toBeNull();
  });

  it('requires a TDS challan and says why', () => {
    expect(validateChallan('')).toMatch(/never a bare flag/);
    expect(validateChallan('CIN-TDS-2026Q1-0007714')).toBeNull();
  });

  it('requires a GST period', () => {
    expect(validatePeriod('')).toBe(
      'The GST return period is required (e.g. 2026-07).');
    expect(validatePeriod('2026-07')).toBeNull();
  });

  it('allows a blank optional date but refuses a malformed one', () => {
    expect(validateDate('')).toBeNull();
    expect(validateDate('2026-07-31')).toBeNull();
    expect(validateDate('31/07/2026')).toBe('Enter a date as YYYY-MM-DD.');
  });

  // LEDGER-UX-1: the server refuses a payment with no date (PAY-11); the
  // modal hinted "Optional" and let a blank through to a server 400.
  it('requires the date a payment was made', () => {
    expect(validatePaidOn('')).toMatch(/A payment date is required/);
    expect(validatePaidOn('   ')).toMatch(/A payment date is required/);
    expect(validatePaidOn('31/07/2026')).toBe('Enter a date as YYYY-MM-DD.');
    expect(validatePaidOn('2026-07-31', '2026-09-15')).toBeNull();
  });

  it('refuses a payment dated in the future, and allows today', () => {
    expect(validatePaidOn('2026-09-16', '2026-09-15'))
      .toMatch(/cannot be dated in the future/);
    expect(validatePaidOn('2062-07-20', '2026-09-15'))
      .toMatch(/cannot be dated in the future/);
    expect(validatePaidOn('2026-09-15', '2026-09-15')).toBeNull();
    expect(localIsoDate(new Date(2026, 8, 5))).toBe('2026-09-05');
  });
});

describe('validateAmount on a part-paid payout (LEDGER-UX-1)', () => {
  // The figure is the balance still to pay, and every message names it as
  // that - never as the amount payable, which the reader would then have to
  // reduce by the part payment in their head.
  const BALANCE = '600.00';
  const FIG = 'balance still to pay';

  it('accepts the exact balance as PAID and less as PARTIAL', () => {
    expect(validateAmount('600.00', 'PAID', BALANCE, FIG)).toBeNull();
    expect(validateAmount('250.00', 'PARTIAL', BALANCE, FIG)).toBeNull();
  });

  it('names the balance in every refusal', () => {
    const over = validateAmount('1000.00', 'PAID', BALANCE, FIG);
    expect(over).toContain('exceeds the balance still to pay');
    expect(over).toContain('1,000.00');
    expect(over).toContain('600.00');
    expect(over).not.toContain('amount payable');
    expect(validateAmount('500.00', 'PAID', BALANCE, FIG))
      .toMatch(/must settle the full balance still to pay \(.*600\.00\)/);
    expect(validateAmount('600.00', 'PARTIAL', BALANCE, FIG))
      .toMatch(/must be less than the balance still to pay \(.*600\.00\)/);
  });
});

describe('compactLabel', () => {
  it('drops a trailing parenthetical for the dense table column', () => {
    expect(compactLabel('Not applicable (non-GST partner)'))
      .toBe('Not applicable');
  });

  it('leaves an ordinary label untouched', () => {
    for (const label of ['Paid', 'Partially paid', 'Pending', 'Deposited',
      'Awaiting partner deposit', 'Deposited by partner']) {
      expect(compactLabel(label)).toBe(label);
    }
  });

  it('does not eat a parenthetical that is not at the end', () => {
    expect(compactLabel('Deposited (late) by partner'))
      .toBe('Deposited (late) by partner');
  });
});

describe('orDash', () => {
  it('dashes an absent value rather than rendering blank', () => {
    expect(orDash('')).toBe(DASH);
    expect(orDash(null)).toBe(DASH);
    expect(orDash(undefined)).toBe(DASH);
    expect(orDash('UTR-AX-20260731-7714')).toBe('UTR-AX-20260731-7714');
  });
});

describe('LEDGER-RESET-1: resetting a wrong payment record', () => {
  it('needs a reason of at most 500 characters', () => {
    expect(validateResetReason('   ')).toBe('Say why the payment record is wrong.');
    expect(validateResetReason('x'.repeat(501))).toBe('At most 500 characters.');
    expect(validateResetReason('Typo in the amount')).toBeNull();
  });
  it('is offered only when a payment is recorded', () => {
    expect(canResetPayment('PAID')).toBe(true);
    expect(canResetPayment('PARTIAL')).toBe(true);
    expect(canResetPayment('PENDING')).toBe(false);
  });
});
