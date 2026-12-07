import { describe, expect, it } from 'vitest';
import {
  EXPORT_TITLE, exportFailure, masterExportFilename,
} from './exportLogic';

describe('masterExportFilename', () => {
  it('names the month', () => {
    expect(masterExportFilename('2026-10'))
      .toBe('concord-master-payout-2026-10.xlsx');
  });
});

describe('EXPORT_TITLE', () => {
  it('says the file is the whole month, not the filtered rows', () => {
    expect(EXPORT_TITLE).toContain('whole Master Payout sheet');
    expect(EXPORT_TITLE).toContain('whatever the filters show');
  });
});

describe('exportFailure', () => {
  it('keeps the server\'s words', () => {
    expect(exportFailure('Not allowed.')).toBe('Not allowed.');
  });

  it('falls back to a plain line', () => {
    expect(exportFailure(null))
      .toBe('Could not export the Master Payout sheet. Try again.');
    expect(exportFailure('  ')).toBe(
      'Could not export the Master Payout sheet. Try again.');
  });
});
