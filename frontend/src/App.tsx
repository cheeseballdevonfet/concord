import { Navigate, Route, Routes } from 'react-router-dom';
import { useAuth } from './api/auth';
import { BrandMark } from './components/BrandMark';
import { AppShell } from './shell/AppShell';
import { Login } from './screens/Login';
import { Placeholder } from './screens/Placeholder';
import { Dashboard } from './screens/dashboard/Dashboard';
import { RateGrids } from './screens/rate-grids/RateGrids';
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
import { Notifications } from './screens/notifications/Notifications';
import { Reports } from './screens/reports/Reports';
import { Invoices } from './screens/invoices/Invoices';
import { NAV_ITEMS } from './shell/nav';

function FullscreenNote({ text, mark }: { text: string; mark?: boolean }) {
  return (
    <div
      className="concord-app"
      style={{
        minHeight: '100vh', display: 'flex', flexDirection: 'column',
        alignItems: 'center', justifyContent: 'center', gap: 18,
        color: 'var(--sub)', background: 'var(--bg)', fontSize: 13,
      }}
    >
      {mark && <BrandMark mode="loop" width={132} />}
      {text}
    </div>
  );
}

export function App() {
  const { state } = useAuth();

  if (state.status === 'loading') {
    return <FullscreenNote text="Loading Concord..." mark />;
  }

  // Unauthenticated: only Login; everything else routes to it.
  if (state.status !== 'authed') {
    return (
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="*" element={<Navigate to="/login" replace />} />
      </Routes>
    );
  }

  // Authenticated: the persistent shell wraps every route. Dashboard, Rate
  // Grids, Master Payout, Approvals, Reconciliation and Audit Log are built; the
  // other spec'd routes render an honest placeholder. Dashboard is the landing
  // screen (spec screen 2). Audit Log is role-gated (Admin/Finance) - a denied
  // role has no /audit route (it falls through to the dashboard redirect) and no
  // nav item; the server (audit.can_view) re-enforces regardless.
  const canViewAudit = state.user.role === 'ADMIN' || state.user.role === 'FINANCE';
  // Users & Roles is Admin-only (spec screen 12) - a denied role has no /users
  // route (it falls through to the dashboard redirect) and no nav item; the
  // server (users.can_admin_users) re-enforces regardless.
  const canAdminUsers = state.user.role === 'ADMIN';
  return (
    <Routes>
      <Route path="/login" element={<Navigate to="/dashboard" replace />} />
      <Route element={<AppShell />}>
        <Route index element={<Navigate to="/dashboard" replace />} />
        <Route path="/dashboard" element={<Dashboard />} />
        <Route path="/closure" element={<Closure />} />
        <Route path="/rate-grids" element={<RateGrids />} />
        <Route path="/mis-mappings" element={<MisMappings />} />
        <Route path="/vendor-sync" element={<VendorSync />} />
        <Route path="/partners" element={<Partners />} />
        <Route path="/calc-config" element={<CalcConfig />} />
        <Route path="/payout" element={<MasterPayout />} />
        <Route path="/approvals" element={<Approvals />} />
        <Route path="/reconcile" element={<Reconcile />} />
        <Route path="/reports" element={<Reports />} />
        <Route path="/invoices" element={<Invoices />} />
        <Route path="/notifications" element={<Notifications />} />
        {canViewAudit ? (
          <Route path="/audit" element={<AuditLog />} />
        ) : null}
        {canAdminUsers ? (
          <Route path="/users" element={<Users />} />
        ) : null}
        {NAV_ITEMS.filter((n) => !n.built).map((n) => (
          <Route key={n.route} path={n.route} element={<Placeholder />} />
        ))}
        <Route path="*" element={<Navigate to="/dashboard" replace />} />
      </Route>
    </Routes>
  );
}
