import { describe, expect, it } from 'vitest';
import type {
  RenewalHoldRow, RenewalHoldTest, RenewalHoldsOverview,
} from '../../api/types';
import { G } from '../../lib/glyphs';
import {
  NOTE_MAX, bareMoney, cleanNote, emptyFilterLine, isMeets, leftOutLine,
  noteError, resultMeta, shareLine, sharePct, stripTiles, testVerdict,
  totalLine, visibleRows,
} from './renewalHoldsLogic';

function row(over: Partial<RenewalHoldRow>): RenewalHoldRow {
  return {
    partner_id: 1, partner: 'Synthetic Advisory LLP', partner_type: 'TYPE_1',
    partner_type_label: 'Type 1',
    quarter: { share: '35.10', total: '76046.00', note: '' },
    year: { share: '35.10', total: '76046.00', note: '' },
    result: 'MEETS_QUARTER', result_label: 'Meets 30% - quarter',
    held: '1842.37', held_count: 3, held_note: 'quarter',
    would_pay: '2137.15', would_pay_note: 'net of GST and TDS',
    releasable: true, ...over,
  };
}

function test(over: Partial<RenewalHoldTest>): RenewalHoldTest {
  return {
    key: 'QUARTER', name: 'Quarter', range: 'Jul-Sep 2026', releases: false,
    empty: false, total_premium: '126819.00', fresh_premium: '15725.00',
    portability_premium: '0.00', top_up_premium: '15725.00',
    below_floor_count: 1, below_floor_premium: '22000.00', share: '12.40',
    needed: '30.00', met: false, ...over,
  };
}

describe('results are word plus glyph plus shape', () => {
  it('gives each result its own glyph and shape', () => {
    const seen = new Set<string>();
    for (const r of ['MEETS_QUARTER', 'DOES_NOT_MEET', 'CANNOT_TEST', 'RELEASED'] as const) {
      const m = resultMeta(r);
      seen.add(m.glyph + '|' + m.shape + '|' + m.border);
    }
    expect(seen.size).toBe(4);
    expect(resultMeta('MEETS_YEAR')).toEqual(resultMeta('MEETS_QUARTER'));
  });
  it('knows which results meet', () => {
    expect(isMeets('MEETS_QUARTER')).toBe(true);
    expect(isMeets('MEETS_YEAR')).toBe(true);
    expect(isMeets('RELEASED')).toBe(false);
    expect(isMeets('DOES_NOT_MEET')).toBe(false);
  });
});

describe('the filter', () => {
  const rows = [
    row({ partner_id: 1, result: 'MEETS_QUARTER' }),
    row({ partner_id: 2, result: 'MEETS_YEAR' }),
    row({ partner_id: 3, result: 'DOES_NOT_MEET' }),
    row({ partner_id: 4, result: 'RELEASED' }),
    row({ partner_id: 5, result: 'CANNOT_TEST' }),
  ];
  it('shows everything on All and both kinds of meets on Meets 30%', () => {
    expect(visibleRows(rows, 'ALL')).toHaveLength(5);
    expect(visibleRows(rows, 'MEETS').map((r) => r.partner_id)).toEqual([1, 2]);
  });
  it('shows exactly its own result otherwise', () => {
    expect(visibleRows(rows, 'DOES_NOT_MEET').map((r) => r.partner_id)).toEqual([3]);
    expect(visibleRows(rows, 'RELEASED').map((r) => r.partner_id)).toEqual([4]);
    expect(visibleRows(rows, 'CANNOT_TEST').map((r) => r.partner_id)).toEqual([5]);
  });
  it('says why a filter is empty', () => {
    expect(emptyFilterLine('MEETS', 'August 2026'))
      .toBe('No partner meets the 30% as of August 2026.');
    expect(emptyFilterLine('RELEASED', 'August 2026')).toContain('released');
  });
});

describe('figures are formatted, never computed', () => {
  it('prints money bare and a missing value as a dash', () => {
    expect(bareMoney('126819.00')).toBe('1,26,819.00');
    expect(bareMoney(null)).toBe(G.dash);
  });
  it('prints the share to one decimal in the table and exactly in the drawer', () => {
    expect(shareLine({ share: '31.60', total: '402300.00', note: '' })).toBe('31.6% fresh');
    expect(totalLine({ share: '31.60', total: '402300.00', note: '' })).toBe('4,02,300.00 total');
    expect(sharePct(test({ share: '31.60' }))).toBe('31.60%');
  });
  it('never rounds a share across the threshold', () => {
    expect(shareLine({ share: '29.996', total: '100000.00', note: '' })).toBe('29.996% fresh');
    expect(shareLine({ share: '30.00', total: '100000.00', note: '' })).toBe('30.0% fresh');
    expect(shareLine({ share: '29.94', total: '100000.00', note: '' })).toBe('29.9% fresh');
  });
  it('a period with no share shows a dash and its reason, never 0', () => {
    const none = { share: null, total: null, note: 'no health business' };
    expect(shareLine(none)).toBe(G.dash);
    expect(totalLine(none)).toBe('no health business');
    expect(sharePct(test({ share: null }))).toBe(G.dash);
  });
  it('names what the sum-insured floor left out', () => {
    expect(leftOutLine(test({}))).toBe('1 ' + G.middot + ' 22,000.00');
    expect(leftOutLine(test({ below_floor_count: 0 }))).toBe('none');
    expect(leftOutLine(test({ share: null, empty: false }))).toBe(G.dash);
  });
  it('reads a period verdict from the server flag alone', () => {
    expect(testVerdict(test({ met: true })).word).toBe('Meets 30%');
    expect(testVerdict(test({ met: false })).word).toBe('Does not meet');
    expect(testVerdict(test({ met: null, empty: true })).word).toBe('No health business');
    expect(testVerdict(test({ met: null, empty: false })).word).toBe('Cannot be tested');
  });
});

describe('the note', () => {
  it('is required', () => {
    expect(noteError('')).toBe('Say why this is released.');
    expect(noteError('   \n  ')).toBe('Say why this is released.');
  });
  it('is capped and collapsed', () => {
    expect(cleanNote('  Year so far   confirmed\nwith Ops ')).toBe('Year so far confirmed with Ops');
    expect(noteError('x'.repeat(NOTE_MAX))).toBeNull();
    expect(noteError('x'.repeat(NOTE_MAX + 1))).toContain('longer than 500');
  });
});

describe('the summary strip', () => {
  const base: RenewalHoldsOverview = {
    month: '2026-08', month_label: 'August 2026', fy_label: 'FY 2026-27',
    quarter_label: 'Jul-Sep 2026', year_label: 'Apr-Aug 2026',
    threshold_pct: '30', fresh_floor: '500000.00',
    strip: { partners_with_held: 6, holding_now: 5, released_this_year: 1,
      held_total: '12974.62', meet_with_held: 2, meet_in_all: 8,
      could_release: '8664.57' },
    filters: [], rows: [], can_release: true, role_note: '',
  };
  it('prints the four figures with their captions', () => {
    const t = stripTiles(base);
    expect(t.map((x) => x.label)).toEqual(['PARTNERS WITH HELD MONEY',
      'HELD IN ALL', 'MEET THE 30% NOW', 'COULD BE RELEASED NOW']);
    expect(t[0].value).toBe('6');
    expect(t[0].sub).toContain('5 holding now');
    expect(t[1].value).toContain('12,974.62');
    expect(t[2].sub).toContain('8 meet in all');
    expect(t[3].sub).toBe('net, after GST and TDS');
  });
  it('says none rather than a bare zero when nothing is held', () => {
    const t = stripTiles({ ...base, strip: { partners_with_held: 0,
      holding_now: 0, released_this_year: 0, held_total: '0.00',
      meet_with_held: 0, meet_in_all: 0, could_release: '0.00' } });
    expect(t[0].sub).toBe('none this year');
    expect(t[1].sub).toBe('none held');
    expect(t[3].sub).toBe('nothing to release');
  });
});
