import type {
  ApprovalChainStep, ApprovalOverview, ApprovalStep,
} from '../../api/types';
import { G } from '../../lib/glyphs';

// Pure, server-sourced gating helpers for the Approvals screen. The action
// gate reads the server's my_steps (the single source - STEP_ROLE_POLICY),
// NEVER a client-side copy of the policy; the server re-enforces every decision.

/** True if the current user may act at `step` (per overview.my_steps). A blank
 *  step (a terminal record no longer in the chain) is never actionable. */
export function canActAtStep(
  overview: ApprovalOverview | null,
  step: ApprovalStep | '',
): boolean {
  if (!overview || !step) return false;
  return overview.my_steps.includes(step);
}

/** True when `step` is the FIRST chain step. SEND_BACK there WITHDRAWS the
 *  record to the calculation run (s102 follow-on 3: current_step cleared, the
 *  next run recomputes it) - the button stays live and says so. Order comes
 *  from the server payload, not a hardcoded chain. */
export function isFirstStep(
  overview: ApprovalOverview | null,
  step: ApprovalStep | '',
): boolean {
  if (!overview || !step || overview.chain.length === 0) return false;
  return overview.chain[0].step === step;
}

/** The step the screen lands on: the user's first actionable step that HAS
 *  work, else their first actionable step, else the first chain step (so a
 *  viewer / admin-with-nothing still lands somewhere sensible). */
export function landingStep(overview: ApprovalOverview): ApprovalStep {
  const mine = overview.chain.filter((c) => c.actionable_by_me);
  const withWork = mine.find((c) => c.count > 0);
  if (withWork) return withWork.step;
  if (mine.length > 0) return mine[0].step;
  return overview.chain[0].step;
}

/** "awaiting Operations" / "awaiting Finance" from the step's server-supplied
 *  owner roles (never a client policy copy). Empty roles -> a neutral phrase. */
export function awaitingLabel(roles: string[]): string {
  if (roles.length === 0) return 'awaiting another team';
  return 'awaiting ' + roles.join('/');
}

/** DR-5 [D-3 SEGREGATION]: the label of the stage IMMEDIATELY BEFORE `step`
 *  ('' at the first step / unknown step). Order comes from the server chain
 *  payload - the blocked-note wording uses it ("you signed <prior stage>").
 *  The BLOCK verdict itself is the server-sent same_actor_blocked flag on the
 *  queue row; this helper only names the stage, it never decides. */
export function priorStepLabel(
  overview: ApprovalOverview | null,
  step: ApprovalStep | '',
): string {
  if (!overview || !step) return '';
  const i = overview.chain.findIndex((c) => c.step === step);
  return i > 0 ? overview.chain[i - 1].step_label : '';
}

/** GAP-DR5a: the queue-header count line, identity-aware. The numbers are the
 *  SERVER's (count / blocked_for_me from the overview payload - never derived
 *  client-side); this only words them. `warn` turns true when EVERY record at
 *  an actionable step is same-actor-blocked - the "yours to action" headline
 *  would otherwise overstate what this user can sign. Blocked records still
 *  await this user's send back / reject / edit, so they stay in the count. */
export function queueCountLine(
  entry: ApprovalChainStep | undefined,
  priorLabel: string,
): { text: string; warn: boolean } {
  if (!entry) return { text: '0 awaiting this step', warn: false };
  if (!entry.actionable_by_me) {
    return { text: `${entry.count} awaiting this step`, warn: false };
  }
  const blocked = entry.blocked_for_me;
  if (entry.count === 0 || blocked <= 0) {
    return { text: `${entry.count} awaiting your action`, warn: false };
  }
  if (blocked >= entry.count) {
    return {
      text: `${entry.count} awaiting ${G.middot} all need a different `
        + `approver${priorLabel ? ` ${G.dash} you signed ${priorLabel}` : ''}`,
      warn: true,
    };
  }
  return {
    text: `${entry.count} awaiting your action ${G.middot} ${blocked} `
      + `need${blocked === 1 ? 's' : ''} a different approver`,
    warn: false,
  };
}

/** GAP-DR5a: the stepper's per-step meta line. Non-actionable steps keep the
 *  awaiting-<role> label; an actionable step names how much of it is
 *  same-actor-blocked (all server numbers, worded here only). */
export function stepMetaLabel(entry: ApprovalChainStep): string {
  if (!entry.actionable_by_me) return awaitingLabel(entry.roles);
  const blocked = entry.blocked_for_me;
  if (entry.count > 0 && blocked >= entry.count) {
    return 'needs a different approver';
  }
  if (blocked > 0) {
    return `yours to action ${G.middot} ${blocked} blocked`;
  }
  return 'yours to action';
}

/** RATE-EDIT-1: true when the rate is the ONLY money figure a reviewer
 *  changed (a note beside it does not count). The server then works out the
 *  other five figures from the formula (approvals._apply_edit) - this only
 *  decides whether the panel says so; it computes nothing. */
export function isRateOnlyEdit(changedKeys: string[]): boolean {
  const money = changedKeys.filter((k) => k !== 'hold_reason');
  return money.length === 1 && money[0] === 'rate_used';
}
