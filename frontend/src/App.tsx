import { Navigate, Route, Routes } from 'react-router-dom';
import { useAuth } from './api/auth';
import { AppShell } from './shell/AppShell';
import { Login } from './screens/Login';
import { Placeholder } from './screens/Placeholder';
import { Dashboard } from './screens/dashboard/Dashboard';
import { RateGrids } from './screens/rate-grids/RateGrids';
import { MasterPayout } from './screens/master-payout/MasterPayout';
import { Approvals } from './screens/approvals/Approvals';
import { Reconcile } from './screens/reconcile/Reconcile';
import { NAV_ITEMS } from './shell/nav';

function FullscreenNote({ text }: { text: string }) {
  return (
    <div
      className="concord-app"
      style={{
        minHeight: '100vh', display: 'grid', placeItems: 'center',
        color: 'var(--sub)', background: 'var(--bg)', fontSize: 13,
      }}
    >
      {text}
    </div>
  );
}

export function App() {
  const { state } = useAuth();

  if (state.status === 'loading') {
    return <FullscreenNote text="Loading Concord..." />;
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
  // Grids, Master Payout, Approvals and Reconciliation are built; the other
  // spec'd routes render an honest placeholder. Dashboard is the landing screen
  // (spec screen 2).
  return (
    <Routes>
      <Route path="/login" element={<Navigate to="/dashboard" replace />} />
      <Route element={<AppShell />}>
        <Route index element={<Navigate to="/dashboard" replace />} />
        <Route path="/dashboard" element={<Dashboard />} />
        <Route path="/rate-grids" element={<RateGrids />} />
        <Route path="/payout" element={<MasterPayout />} />
        <Route path="/approvals" element={<Approvals />} />
        <Route path="/reconcile" element={<Reconcile />} />
        {NAV_ITEMS.filter((n) => !n.built).map((n) => (
          <Route key={n.route} path={n.route} element={<Placeholder />} />
        ))}
        <Route path="*" element={<Navigate to="/dashboard" replace />} />
      </Route>
    </Routes>
  );
}
