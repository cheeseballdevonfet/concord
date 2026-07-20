import type { ApprovalOverview, ApprovalStep } from '../../api/types';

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

/** True when `step` is the FIRST chain step (SEND_BACK is refused there -
 *  nothing precedes it; the server returns 400). Order comes from the server
 *  payload, not a hardcoded chain. */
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
