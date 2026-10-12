import { describe, expect, it } from 'vitest';
import type {
  ApprovalChainStep, ApprovalOverview, ApprovalStep,
} from '../../api/types';
import {
  awaitingLabel, canActAtStep, isFirstStep, isRateOnlyEdit, landingStep,
  priorStepLabel,
  queueCountLine, stepMetaLabel,
} from './gating';

const STEPS: ApprovalStep[] = ['OPERATIONS', 'REVIEW', 'APPROVE', 'RELEASE'];

function step(
  s: ApprovalStep, count: number, mine: boolean, roles: string[],
  blocked = 0,
): ApprovalChainStep {
  return {
    step: s, step_label: s, count, blocked_for_me: blocked,
    actionable_by_me: mine, roles,
  };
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

describe('isFirstStep (first-step send back withdraws to calculation; order from the payload)', () => {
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

// GAP-DR5a: the header copy WORDS the server's count/blocked_for_me numbers -
// it never decides who is blocked (that stays prior_step_approval server-side).
const MIDDOT = '\u00b7';  // middle dot (G.middot)
const MDASH = '\u2014';   // em dash (G.dash)

describe('queueCountLine (GAP-DR5a identity-aware header copy)', () => {
  it('keeps the plain copy for a non-actionable step / missing entry', () => {
    expect(queueCountLine(step('OPERATIONS', 2, false, ['Operations']), ''))
      .toEqual({ text: '2 awaiting this step', warn: false });
    expect(queueCountLine(undefined, ''))
      .toEqual({ text: '0 awaiting this step', warn: false });
  });

  it('keeps "awaiting your action" when nothing is blocked (incl. empty)', () => {
    expect(queueCountLine(step('APPROVE', 3, true, ['Finance']), 'Review'))
      .toEqual({ text: '3 awaiting your action', warn: false });
    expect(queueCountLine(step('APPROVE', 0, true, ['Finance']), 'Review'))
      .toEqual({ text: '0 awaiting your action', warn: false });
  });

  it('names a partial block, singular and plural, without the warn tone', () => {
    expect(queueCountLine(step('APPROVE', 3, true, ['Finance'], 1), 'Review'))
      .toEqual({
        text: `3 awaiting your action ${MIDDOT} 1 needs a different approver`,
        warn: false,
      });
    expect(queueCountLine(step('APPROVE', 3, true, ['Finance'], 2), 'Review')
      .text).toContain('2 need a different approver');
  });

  it('turns WARN + names the prior stage when EVERY record is blocked', () => {
    expect(queueCountLine(step('REVIEW', 2, true, ['Operations'], 2),
      'Operations check'))
      .toEqual({
        text: `2 awaiting ${MIDDOT} all need a different approver `
          + `${MDASH} you signed Operations check`,
        warn: true,
      });
  });

  it('all-blocked without a prior label has no dangling clause', () => {
    expect(queueCountLine(step('REVIEW', 2, true, ['Operations'], 2), ''))
      .toEqual({
        text: `2 awaiting ${MIDDOT} all need a different approver`,
        warn: true,
      });
  });
});

describe('stepMetaLabel (GAP-DR5a stepper meta)', () => {
  it('non-actionable steps keep the awaiting-<role> label', () => {
    expect(stepMetaLabel(step('OPERATIONS', 2, false, ['Operations'])))
      .toBe('awaiting Operations');
  });

  it('actionable: plain / partial / all-blocked wordings', () => {
    expect(stepMetaLabel(step('APPROVE', 3, true, ['Finance'])))
      .toBe('yours to action');
    expect(stepMetaLabel(step('APPROVE', 3, true, ['Finance'], 1)))
      .toBe(`yours to action ${MIDDOT} 1 blocked`);
    expect(stepMetaLabel(step('APPROVE', 3, true, ['Finance'], 3)))
      .toBe('needs a different approver');
  });

  it('an empty actionable queue stays "yours to action"', () => {
    expect(stepMetaLabel(step('RELEASE', 0, true, ['Finance'])))
      .toBe('yours to action');
  });
});

describe('RATE-EDIT-1: a rate changed on its own', () => {
  it('is a rate-only edit, with or without a note', () => {
    expect(isRateOnlyEdit(['rate_used'])).toBe(true);
    expect(isRateOnlyEdit(['rate_used', 'hold_reason'])).toBe(true);
  });
  it('is not one when any other figure is typed, or the rate is untouched', () => {
    expect(isRateOnlyEdit(['rate_used', 'net_payable'])).toBe(false);
    expect(isRateOnlyEdit(['net_payable'])).toBe(false);
    expect(isRateOnlyEdit(['hold_reason'])).toBe(false);
    expect(isRateOnlyEdit([])).toBe(false);
  });
});
