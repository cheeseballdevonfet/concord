import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../api/auth';
import { ApiError } from '../api/client';
import { BrandMark } from '../components/BrandMark';
import './login.css';

// Spec screen 1 (Login). No design prototype exists for it, so it is built
// from the Meadow design system (DESIGN_GUIDE tokens/components). States:
// idle, submitting, error (the message explains what to fix).
export function Login() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      await login(username, password);
      navigate('/dashboard', { replace: true });
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : 'Could not sign in. Check your connection and try again.',
      );
      setBusy(false);
    }
  }

  return (
    <div className="concord-app login-page">
      <form className="login-card" onSubmit={onSubmit}>
        <div className="login-brand">
          <BrandMark mode="loop" width={104} />
        </div>
        <h1 className="login-title">Concord</h1>
        <div className="login-sub">Commission &amp; payout workspace</div>

        {error && (
          <div className="login-error" role="alert">
            <span aria-hidden="true">!</span>
            <span>{error}</span>
          </div>
        )}

        <div className="login-field">
          <label htmlFor="login-user">Email or username</label>
          <input
            id="login-user"
            type="text"
            autoComplete="username"
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            required
            autoFocus
          />
        </div>
        <div className="login-field">
          <label htmlFor="login-pass">Password</label>
          <input
            id="login-pass"
            type="password"
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
          />
        </div>

        <button className="login-btn" type="submit" disabled={busy}>
          {busy ? 'Signing in...' : 'Sign in'}
        </button>

        {/* HOSTED-REAL (s67): no credential hint - this page also fronts
            the hosted instance, where real accounts sign in. The synthetic
            seed's demo logins live in seed_dev_data.py for local dev. */}
      </form>
    </div>
  );
}
