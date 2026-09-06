import { describe, expect, it } from 'vitest';
import {
  batchLabel, consequenceLine, cycleLongLabel, hasErrors, recoveryCycleFor,
  recoveryStatusMeta, tileFigure, todayIso, validateCancellation,
  validateSettle, validateWriteOff,
} from './recoveryLogic';

// Built from escapes so the authored test stays ASCII (preship gate).
const DASH = '\u2014';

const SOURCES = ['INSURER_STATEMENT', 'CLOSURE_SHEET', 'PARTNER', 'OTHER'];
const TODAY = '2026-09-07';

describe('recoveryStatusMeta (spec section 5 + the R2 addendum)', () => {
  it('maps every status to its palette and never to colour alone', () => {
    expect(recoveryStatusMeta('OPEN').fg).toBe('var(--hold)');
    expect(recoveryStatusMeta('APPLIED').fg).toBe('var(--ok)');
    expect(recoveryStatusMeta('RECOVERED_DIRECT').fg).toBe('var(--ok)');
    expect(recoveryStatusMeta('WRITTEN_OFF').fg).toBe('var(--sub)');
    expect(recoveryStatusMeta('NOTHING_PAID').fg).toBe('var(--sub)');
    for (const s of ['OPEN', 'APPLIED', 'RECOVERED_DIRECT', 'WRITTEN_OFF', 'NOTHING_PAID']) {
      expect(recoveryStatusMeta(s).glyph).not.toBe('');
      expect(recoveryStatusMeta(s).label).not.toBe('');
    }
  });

  it('uses the server cell text as the label when given', () => {
    const m = recoveryStatusMeta('APPLIED', false, 'Applied in the Aug 2026 payout');
    expect(m.label).toBe('Applied in the Aug 2026 payout');
  });

  it('paints the one loud state red whatever the status', () => {
    const m = recoveryStatusMeta('OPEN', true, 'DUE FOR DIRECT RECOVERY - carried 2 cycles (D-35)');
    expect(m.fg).toBe('var(--bad)');
    expect(m.label).toContain('DUE FOR DIRECT RECOVERY');
  });
});

describe('recoveryCycleFor (D-46 mirror)', () => {
  it('is the first of the next month, rolling the year', () => {
    expect(recoveryCycleFor('2026-07-20')).toBe('2026-08-01');
    expect(recoveryCycleFor('2026-12-03')).toBe('2027-01-01');
    expect(recoveryCycleFor('2026-01-31')).toBe('2026-02-01');
    expect(recoveryCycleFor('not a date')).toBeNull();
    expect(recoveryCycleFor('2026-13-01')).toBeNull();
  });

  it('labels a cycle in words', () => {
    expect(cycleLongLabel('2026-08-01')).toBe('August 2026');
    expect(batchLabel('2026-07-01', 1)).toBe('batch 2026-07 run 1');
  });
});

describe('consequenceLine', () => {
  const unpaid = { payout_batch: null, net_payable: '1160.00', payout_hold: null };
  const paid = {
    payout_batch: { id: 4, month: '2026-07-01', run_no: 1, status: 'GENERATED',
      status_label: 'Generated', paid: true },
    net_payable: '1160.00', payout_hold: null,
  };

  it('holds an unpaid record and recovers nothing', () => {
    const c = consequenceLine(unpaid, '2026-07-20');
    expect(c.paid).toBe(false);
    expect(c.title).toBe('This record has not been paid');
    expect(c.body).toContain('HOLD it out of every payout');
    expect(c.body).toContain('Nothing is recovered');
  });

  it('opens a recovery of the paid figure for the month after (the addendum wording)', () => {
    const c = consequenceLine(paid, '2026-07-20');
    expect(c.paid).toBe(true);
    expect(c.title).toBe('This record was paid (batch 2026-07 run 1)');
    expect(c.body).toContain('1,160.00');
    expect(c.body).toContain('from August 2026');
    expect(c.body).toContain('whole, only if it fits');
    expect(c.body).toContain('direct recovery after two cycles');
  });

  it('names the paid half when the batch withheld half', () => {
    const c = consequenceLine({ ...paid, payout_hold: {
      kind: 'RENEWAL_5050', kind_label: 'Renewal 50/50 hold', held_amount: '500.00',
      hold_pct: '50.00', batch_id: 4, run_no: 1, created_at: '2026-07-31T00:00:00Z',
    } }, '2026-07-20');
    expect(c.body).toContain('the paid half of');
  });

  it('falls back to the month-after wording while the date is unparsable', () => {
    const c = consequenceLine(paid, '');
    expect(c.body).toContain('from the month after the cancellation');
  });

  it('a DRAFT batch is not paid', () => {
    const c = consequenceLine({ ...paid, payout_batch: { ...paid.payout_batch, paid: false } },
      '2026-07-20');
    expect(c.paid).toBe(false);
  });
});

describe('validateCancellation (client-side mirror of the server rules)', () => {
  const ok = { cancelled_on: '2026-07-20', source: 'INSURER_STATEMENT',
    reference: 'CANC/778', note: '', insurer_recovered_amount: '' };

  it('accepts the spec sample', () => {
    expect(hasErrors(validateCancellation(ok, TODAY, SOURCES))).toBe(false);
    expect(hasErrors(validateCancellation({ ...ok, insurer_recovered_amount: '850.00' },
      TODAY, SOURCES))).toBe(false);
    expect(hasErrors(validateCancellation({ ...ok, insurer_recovered_amount: '1,850' },
      TODAY, SOURCES))).toBe(false);
  });

  it('refuses a future date, an unparsable date and a missing date', () => {
    expect(validateCancellation({ ...ok, cancelled_on: '2026-10-04' }, TODAY, SOURCES)
      .cancelled_on).toBe('A cancellation cannot be dated in the future.');
    expect(validateCancellation({ ...ok, cancelled_on: '2026-02-30' }, TODAY, SOURCES)
      .cancelled_on).toBe('Enter a date as YYYY-MM-DD.');
    expect(validateCancellation({ ...ok, cancelled_on: '' }, TODAY, SOURCES)
      .cancelled_on).toBe('The cancellation date is required.');
    // Today itself is fine.
    expect(validateCancellation({ ...ok, cancelled_on: TODAY }, TODAY, SOURCES)
      .cancelled_on).toBeUndefined();
  });

  it('requires a source from the list', () => {
    expect(validateCancellation({ ...ok, source: '' }, TODAY, SOURCES).source)
      .toBe('Pick the source the cancellation came from.');
    expect(validateCancellation({ ...ok, source: 'PORTAL_FEED' }, TODAY, SOURCES).source)
      .toBe('Pick a source from the list.');
  });

  it('requires a reference OR a note - one of the two is the trace', () => {
    const e = validateCancellation({ ...ok, reference: '', note: '' }, TODAY, SOURCES);
    expect(e.trace).toBe('Give a reference or a note ' + DASH + ' one of these is the trace.');
    expect(hasErrors(validateCancellation({ ...ok, reference: '', note: 'free look' },
      TODAY, SOURCES))).toBe(false);
  });

  it('caps the lengths at the server maxima', () => {
    expect(validateCancellation({ ...ok, reference: 'x'.repeat(201) }, TODAY, SOURCES)
      .reference).toContain('200');
    expect(validateCancellation({ ...ok, note: 'x'.repeat(501) }, TODAY, SOURCES)
      .note).toContain('500');
  });

  it('refuses a negative, sub-paise or non-numeric amount', () => {
    for (const bad of ['-850.55', '850.5501', 'abc', '1e3']) {
      expect(validateCancellation({ ...ok, insurer_recovered_amount: bad }, TODAY, SOURCES)
        .insurer_recovered_amount).toBe('Two decimals at most, never negative.');
    }
  });
});

describe('validateSettle / validateWriteOff', () => {
  it('a settlement needs a date not in the future and a reference', () => {
    expect(hasErrors(validateSettle({ settled_on: '2026-09-04', reference: 'NEFT/2026/0912',
      note: '' }, TODAY))).toBe(false);
    expect(validateSettle({ settled_on: '2026-11-01', reference: 'x', note: '' }, TODAY)
      .settled_on).toBe('A settlement cannot be dated in the future.');
    expect(validateSettle({ settled_on: '2026-09-04', reference: '  ', note: '' }, TODAY)
      .reference).toContain('not a settlement');
  });

  it('a write-off needs its reason', () => {
    expect(validateWriteOff('   ').note).toContain('required');
    expect(hasErrors(validateWriteOff('Partner exited in July.'))).toBe(false);
    expect(validateWriteOff('x'.repeat(501)).note).toContain('500');
  });
});

describe('tile figures and today', () => {
  it('renders a dash for null, never a zero for an unknown', () => {
    expect(tileFigure(null, 0)).toBe(DASH);
    expect(tileFigure(null, 2)).toBe(DASH + ' (2)');
    expect(tileFigure('1160.00', 1)).toContain('1,160.00 (1)');
  });

  it('todayIso is zero-padded local time', () => {
    expect(todayIso(new Date(2026, 8, 7))).toBe('2026-09-07');
    expect(todayIso(new Date(2026, 0, 1))).toBe('2026-01-01');
  });
});
