import { describe, expect, it } from 'vitest';
import { matchesQuery } from './rowSearch';

describe('matchesQuery (SEARCH-1)', () => {
  it('a blank or whitespace query matches everything', () => {
    expect(matchesQuery('', ['x'])).toBe(true);
    expect(matchesQuery('   ', [])).toBe(true);
  });

  it('matches case-insensitively over any field', () => {
    expect(matchesQuery('icici', ['POL-1', 'Acme', 'ICICI Lombard'])).toBe(true);
    expect(matchesQuery('POL-1', ['pol-12', null])).toBe(true);
    expect(matchesQuery('zzz', ['POL-1', 'Acme'])).toBe(false);
  });

  it('never matches a null/undefined field and accepts numbers', () => {
    expect(matchesQuery('null', [null, undefined])).toBe(false);
    expect(matchesQuery('42', [42])).toBe(true);
  });
});
