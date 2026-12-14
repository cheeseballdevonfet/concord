import type { ReactNode } from 'react';
import { Navigate, Route, Routes } from 'react-router-dom';
import { useAuth } from './api/auth';
import { BrandSplash } from './components/BrandSplash';
import { useTimedSplash } from './lib/useTimedSplash';
import { AppShell } from './shell/AppShell';
import { Login } from './screens/Login';
import { Placeholder } from './screens/Placeholder';
import { Dashboard } from './screens/dashboard/Dashboard';
import { RateGrids } from './screens/rate-grids/RateGrids';
import { GridLoads } from './screens/grid-loads/GridLoads';
import { MasterPayout } from './screens/master-payout/MasterPayout';
import { Approvals } from './screens/approvals/Approvals';
import { Reconcile } from './screens/reconcile/Reconcile';
import { AuditLog } from './screens/audit/AuditLog';
import { Closure } from './screens/closure/Closure';
import { Partners } from './screens/partners/Partners';
import { CalcConfig } from './screens/calc-config/CalcConfig';
import { Users } from './screens/users/Users';
import { MisMappings } from './screens/mis-mappings/MisMappings';
import { VendorSync } from './screens/vendor-sync/VendorSync';
import { GridApi } from './screens/grid-api/GridApi';
import { Notifications } from './screens/notifications/Notifications';
import { Reports } from './screens/reports/Reports';
import { Invoices } from './screens/invoices/Invoices';
import { RenewalHolds } from './screens/renewal-holds/RenewalHolds';
import { Ledger } from './screens/ledger/Ledger';
import { Adjustments } from './screens/adjustments/Adjustments';
import { PortalShell } from './screens/portal/PortalShell';
import { PortalOverview } from './screens/portal/Overview';
import { PortalAdjustments } from './screens/portal/PortalAdjustments';
import { PortalTeam } from './screens/portal/PortalTeam';
import { MemberShell } from './screens/member/MemberShell';
import { MemberStatement } from './screens/member/MemberStatement';
import { TeamSplit } from './screens/team-split/TeamSplit';
import { VolumeSlabs } from './screens/volume-slabs/VolumeSlabs';
import { NAV_ITEMS } from './shell/nav';

// How long each brand moment holds before fading (ms). The boot hold waits out
// a slow Render cold start too (see useTimedSplash); the welcome plays over the
// dashboard mounting behind it, so the greeting lands on a ready screen.
const BOOT_HOLD_MS = 2200;
const WELCOME_HOLD_MS = 2400;

/** First name for the greeting, falling back to the username. */
function greetName(name: string, username: string): string {
  const first = name.trim().split(/\s+/)[0];
  return first || username;
}

export function App() {
  const { state, justLoggedIn, clearJustLoggedIn } = useAuth();

  // Boot splash: shown from first paint; leaves once auth has resolved AND the
  // minimum hold has elapsed. Welcome splash: shown on an explicit login, over
  // the freshly-mounted (loading) dashboard, then fades to reveal it.
  const boot = useTimedSplash(true, state.status !== 'loading', BOOT_HOLD_MS);
  const welcome = useTimedSplash(justLoggedIn, true, WELCOME_HOLD_MS, clearJustLoggedIn);

  // Underneath the overlays: nothing until auth resolves (the boot splash
  // covers), then Login or the shell routes. Audit Log is role-gated
  // (Admin/Finance) and Users & Roles is Admin-only - a denied role has no
  // route (falls through to the dashboard redirect) and no nav item; the
  // server re-enforces regardless. Dashboard is the landing screen.
  let content: ReactNode = null;
  if (state.status === 'anon') {
    content = (
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="*" element={<Navigate to="/login" replace />} />
      </Routes>
    );
  } else if (state.status === 'authed' && state.user.role === 'PARTNER') {
    // PARTNER-PORTAL-1: a partner login gets the portal and nothing else.
    // The SPA mirrors what the server already enforces (InternalSurface
    // refuses a portal account on every internal endpoint).
    content = (
      <Routes>
        <Route element={<PortalShell />}>
          <Route path="/portal" element={<PortalOverview />} />
          <Route path="/portal/adjustments" element={<PortalAdjustments />} />
          <Route path="/portal/team" element={<PortalTeam />} />
        </Route>
        <Route path="*" element={<Navigate to="/portal" replace />} />
      </Routes>
    );
  } else if (state.status === 'authed' && state.user.role === 'MEMBER') {
    // HIER-1: a team member's login gets its own two pages and nothing
    // else (the server's MemberSurface is the fence; this mirrors it).
    content = (
      <Routes>
        <Route element={<MemberShell />}>
          <Route path="/me" element={<MemberStatement scope="own" />} />
          <Route path="/me/team" element={<MemberStatement scope="team" />} />
        </Route>
        <Route path="*" element={<Navigate to="/me" replace />} />
      </Routes>
    );
  } else if (state.status === 'authed') {
    const canViewAudit = state.user.role === 'ADMIN' || state.user.role === 'FINANCE';
    const canAdminUsers = state.user.role === 'ADMIN';
    content = (
      <Routes>
        <Route path="/login" element={<Navigate to="/dashboard" replace />} />
        <Route element={<AppShell />}>
          <Route index element={<Navigate to="/dashboard" replace />} />
          <Route path="/dashboard" element={<Dashboard />} />
          <Route path="/closure" element={<Closure />} />
          <Route path="/rate-grids" element={<RateGrids />} />
          <Route path="/grid-loads" element={<GridLoads />} />
          <Route path="/mis-mappings" element={<MisMappings />} />
          <Route path="/vendor-sync" element={<VendorSync />} />
          <Route path="/grid-api" element={<GridApi />} />
          <Route path="/team-split" element={<TeamSplit />} />
          <Route path="/volume-slabs" element={<VolumeSlabs />} />
          <Route path="/partners" element={<Partners />} />
          <Route path="/calc-config" element={<CalcConfig />} />
          <Route path="/payout" element={<MasterPayout />} />
          <Route path="/approvals" element={<Approvals />} />
          <Route path="/reconcile" element={<Reconcile />} />
          <Route path="/reports" element={<Reports />} />
          <Route path="/invoices" element={<Invoices />} />
          <Route path="/renewal-holds" element={<RenewalHolds />} />
          <Route path="/ledger" element={<Ledger />} />
          <Route path="/adjustments" element={<Adjustments />} />
          <Route path="/notifications" element={<Notifications />} />
          {canViewAudit ? <Route path="/audit" element={<AuditLog />} /> : null}
          {canAdminUsers ? <Route path="/users" element={<Users />} /> : null}
          {NAV_ITEMS.filter((n) => !n.built).map((n) => (
            <Route key={n.route} path={n.route} element={<Placeholder />} />
          ))}
          <Route path="*" element={<Navigate to="/dashboard" replace />} />
        </Route>
      </Routes>
    );
  }

  return (
    <>
      {content}
      {welcome.visible && state.status === 'authed' && (
        <BrandSplash
          leaving={welcome.leaving}
          live
          title={`Welcome back, ${greetName(state.user.name, state.user.username)}`}
          subtitle="Opening your workspace"
        />
      )}
      {boot.visible && <BrandSplash leaving={boot.leaving} />}
    </>
  );
}
