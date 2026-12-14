import { useAuth } from '../../api/auth';
import { TeamWorkspace } from '../team-split/TeamWorkspace';

// HIER-1: the partner's own team split - the same workspace staff use, on
// the portal's own routes. The partner is the login's; the page names none.
export function PortalTeam() {
  const { state } = useAuth();
  const meId = state.status === 'authed' ? state.user.id : null;
  return (
    <div>
      <div className="pp-head">
        <div className="pp-head-title">My team</div>
        <div className="pp-head-sub">
          Who is on your team and how your commission is shared down it. BeyondSure pays you in
          full; this is the working for what you pay your people.
        </div>
      </div>
      <TeamWorkspace scope={{ kind: 'portal' }} meId={meId} />
    </div>
  );
}
