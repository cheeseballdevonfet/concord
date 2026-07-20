import { describe, expect, it } from 'vitest';
import type {
  ApprovalChainStep, ApprovalOverview, ApprovalStep,
} from '../../api/types';
import {
  awaitingLabel, canActAtStep, isFirstStep, landingStep, priorStepLabel,
} from './gating';

const STEPS: ApprovalStep[] = ['OPERATIONS', 'REVIEW', 'APPROVE', 'RELEASE'];

function step(
  s: ApprovalStep, count: number, mine: boolean, roles: string[],
): ApprovalChainStep {
  return { step: s, step_label: s, count, actionable_by_me: mine, roles };
}

function overview(
  chain: ApprovalChainStep[], my_steps: ApprovalStep[],
): ApprovalOverview {
  return {
    chain,
    me: { role: 'FINANCE', role_label: 'Finance' },
    my_steps,
    total_in_flight: chain.reduce((a, c) => a + c.count, 0),
  };
}

// A finance user: owns APPROVE + RELEASE; OPERATIONS has 2, APPROVE has 1.
const finance = overview(
  [
    step('OPERATIONS', 2, false, ['Operations']),
    step('REVIEW', 0, false, ['Operations']),
    step('APPROVE', 1, true, ['Finance']),
    step('RELEASE', 0, true, ['Finance']),
  ],
  ['APPROVE', 'RELEASE'],
);

describe('canActAtStep (server my_steps is the single source)', () => {
  it('permits only the user\'s own steps', () => {
    expect(canActAtStep(finance, 'APPROVE')).toBe(true);
    expect(canActAtStep(finance, 'RELEASE')).toBe(true);
    expect(canActAtStep(finance, 'OPERATIONS')).toBe(false);
    expect(canActAtStep(finance, 'REVIEW')).toBe(false);
  });

  it('never actions a blank (terminal) step or a null overview', () => {
    expect(canActAtStep(finance, '')).toBe(false);
    expect(canActAtStep(null, 'APPROVE')).toBe(false);
  });
});

describe('isFirstStep (SEND_BACK guard, order from the payload)', () => {
  it('is true only for the first chain step', () => {
    expect(isFirstStep(finance, 'OPERATIONS')).toBe(true);
    expect(isFirstStep(finance, 'REVIEW')).toBe(false);
    expect(isFirstStep(finance, 'RELEASE')).toBe(false);
    expect(isFirstStep(finance, '')).toBe(false);
  });
});

describe('landingStep', () => {
  it('lands on the first actionable step that has work', () => {
    // finance owns APPROVE(1) + RELEASE(0) -> APPROVE (has work).
    expect(landingStep(finance)).toBe('APPROVE');
  });

  it('falls back to the first actionable step when none have work', () => {
    const idle = overview(
      STEPS.map((s) => step(s, 0, s === 'APPROVE' || s === 'RELEASE',
        ['Finance'])),
      ['APPROVE', 'RELEASE'],
    );
    expect(landingStep(idle)).toBe('APPROVE');
  });

  it('falls back to the first chain step for a viewer (no actionable steps)', () => {
    const viewer = overview(
      STEPS.map((s) => step(s, 1, false, ['Operations'])),
      [],
    );
    expect(landingStep(viewer)).toBe('OPERATIONS');
  });
});

describe('awaitingLabel', () => {
  it('names the owning role(s), or a neutral phrase when unknown', () => {
    expect(awaitingLabel(['Operations'])).toBe('awaiting Operations');
    expect(awaitingLabel(['Operations', 'Finance']))
      .toBe('awaiting Operations/Finance');
    expect(awaitingLabel([])).toBe('awaiting another team');
  });
});

// DR-5 [D-3 SEGREGATION]: names the stage before the current one for the
// "you signed <prior stage>" note. The BLOCK verdict itself is the
// server-sent same_actor_blocked flag - never derived client-side.
describe('priorStepLabel', () => {
  it('labels the immediately-prior chain stage (order from the payload)', () => {
    expect(priorStepLabel(finance, 'REVIEW')).toBe('OPERATIONS');
    expect(priorStepLabel(finance, 'APPROVE')).toBe('REVIEW');
    expect(priorStepLabel(finance, 'RELEASE')).toBe('APPROVE');
  });

  it('is empty at the first step / blank step / no overview', () => {
    expect(priorStepLabel(finance, 'OPERATIONS')).toBe('');
    expect(priorStepLabel(finance, '')).toBe('');
    expect(priorStepLabel(null, 'REVIEW')).toBe('');
  });
});
