import type { ApprovalChainStep, ApprovalStep } from '../../api/types';
import { G } from '../../lib/glyphs';
import { awaitingLabel } from './gating';

// The 4-step approval chain (Operations check -> Review -> Approve -> Finance
// release) as a selectable stepper. NET-NEW this sprint, built in the frozen
// Meadow tokens from the existing timeline/dot + accent language (no new color,
// one glyph set). The user's actionable steps are emphasised (accent node);
// steps they cannot action are muted and labelled "awaiting <role>". Clicking a
// step selects its queue. Selection state comes from the parent; emphasis +
// owner roles come from the server payload (never a client policy copy).
export function ChainStepper({ chain, selected, onSelect }: {
  chain: ApprovalChainStep[];
  selected: ApprovalStep;
  onSelect: (step: ApprovalStep) => void;
}) {
  return (
    <div className="ap-stepper" role="tablist" aria-label="Approval chain steps">
      {chain.map((c, i) => {
        const isSel = c.step === selected;
        const cls = 'ap-step'
          + (isSel ? ' selected' : '')
          + (c.actionable_by_me ? ' mine' : ' muted');
        return (
          <div className="ap-step-wrap" key={c.step}>
            <button
              type="button"
              role="tab"
              aria-selected={isSel}
              className={cls}
              onClick={() => onSelect(c.step)}
            >
              <span className="ap-step-node" aria-hidden="true">{i + 1}</span>
              <span className="ap-step-text">
                <span className="ap-step-label">{c.step_label}</span>
                <span className="ap-step-meta">
                  {c.actionable_by_me
                    ? 'yours to action'
                    : awaitingLabel(c.roles)}
                </span>
              </span>
              <span className={'ap-step-count' + (c.count === 0 ? ' zero' : '')}>
                {c.count}
              </span>
            </button>
            {i < chain.length - 1 ? (
              <span className="ap-step-arrow" aria-hidden="true">{G.arrow}</span>
            ) : null}
          </div>
        );
      })}
    </div>
  );
}
