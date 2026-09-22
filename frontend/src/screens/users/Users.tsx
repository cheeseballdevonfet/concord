import { useCallback, useEffect, useRef, useState } from 'react';
import type { PartnerRow, Role, UserRow, UsersResponse } from '../../api/types';
import { ApiError, api } from '../../api/client';
import { G } from '../../lib/glyphs';
import { UserTable } from './UserTable';
import { PermissionMatrix } from './PermissionMatrix';
import { isPrivilegedRole } from './usersGating';
import './users.css';

// Users & Roles screen (spec screen 12, M9 - Admin only). The user directory
// with audited activate/deactivate + role reassignment, plus a read-only
// permissions matrix derived from the real server gates. NOT cycle-scoped -
// master/admin data (like Partners / Audit), so it ignores the top-bar cycle.
// The whole screen is Admin-gated: a non-admin has no nav item + no route (the
// server re-enforces). Every write is confirm-gated and audited; the engine is
// never touched (this administers people, not money rules).

type Pending =
  | { kind: 'active'; user: UserRow; makeActive: boolean }
  | { kind: 'role'; user: UserRow; nextRole: Role; nextLabel: string }
  // PARTNER-PORTAL-1: link / unlink a PARTNER-role login to its Partner.
  | { kind: 'partner'; user: UserRow; partnerId: number | null;
      partnerName: string | null };

export function Users() {
  const [data, setData] = useState<UsersResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState<Pending | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<number | null>(null);
  const reqToken = useRef(0);
  const confirmBtn = useRef<HTMLButtonElement>(null);
  // The control that opened the dialog - focus returns here on close (a11y:
  // an aria-modal must not strand keyboard focus at the top of the page).
  const triggerRef = useRef<HTMLElement | null>(null);

  const closeDialog = useCallback(() => {
    setPending(null); setSubmitError(null);
    const el = triggerRef.current;
    if (el && typeof el.focus === 'function') el.focus();
  }, []);

  const load = useCallback(() => {
    const token = ++reqToken.current;
    api.getUsers()
      .then((d) => { if (token === reqToken.current) { setData(d); setError(null); } })
      .catch((e) => {
        if (token !== reqToken.current) return;
        setError(e instanceof ApiError ? e.message
          : 'Failed to load the user directory.');
      });
  }, []);

  useEffect(() => { load(); }, [load]);

  // Focus the confirm button on open; ESC closes; Tab is trapped inside the
  // dialog (a11y: an aria-modal must keep focus within it, not leak to the
  // still-rendered background).
  useEffect(() => {
    if (!pending) return undefined;
    confirmBtn.current?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && !submitting) { closeDialog(); return; }
      if (e.key !== 'Tab') return;
      const modal = document.querySelector('.ur-modal');
      if (!modal) return;
      const f = modal.querySelectorAll<HTMLElement>(
        'button:not([disabled]), [href], input, select, textarea, [tabindex]:not([tabindex="-1"])');
      if (f.length === 0) return;
      const first = f[0];
      const last = f[f.length - 1];
      if (e.shiftKey && document.activeElement === first) {
        e.preventDefault(); last.focus();
      } else if (!e.shiftKey && document.activeElement === last) {
        e.preventDefault(); first.focus();
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [pending, submitting, closeDialog]);

  const requestActive = useCallback((user: UserRow, makeActive: boolean) => {
    triggerRef.current = document.activeElement as HTMLElement;
    setSubmitError(null);
    setPending({ kind: 'active', user, makeActive });
  }, []);

  const requestRole = useCallback((user: UserRow, nextRole: Role) => {
    triggerRef.current = document.activeElement as HTMLElement;
    const label = data?.matrix.roles.find((r) => r.value === nextRole)?.label ?? nextRole;
    setSubmitError(null);
    setPending({ kind: 'role', user, nextRole, nextLabel: label });
  }, [data]);

  // PARTNER-PORTAL-1: the partner directory feeds the link picker (loaded
  // once; this screen is Admin-only, so the partners read is available).
  const [partners, setPartners] = useState<PartnerRow[] | null>(null);
  useEffect(() => {
    api.getPartners().then((p) => setPartners(p)).catch(() => setPartners([]));
  }, []);

  const requestPartner = useCallback(
    (user: UserRow, partnerId: number | null, partnerName: string | null) => {
      triggerRef.current = document.activeElement as HTMLElement;
      setSubmitError(null);
      setPending({ kind: 'partner', user, partnerId, partnerName });
    }, []);

  async function confirm() {
    if (!pending || submitting) return;
    setSubmitting(true); setSubmitError(null); setBusyId(pending.user.id);
    try {
      const refreshed = pending.kind === 'active'
        ? await api.setUserActive(pending.user.id, pending.makeActive)
        : pending.kind === 'partner'
          ? await api.setUserPartner(pending.user.id, pending.partnerId)
          : await api.setUserRole(pending.user.id, pending.nextRole);
      setData(refreshed); closeDialog();
    } catch (e) {
      setSubmitError(e instanceof ApiError ? e.message
        : 'Could not apply the change. Try again.');
    } finally { setSubmitting(false); setBusyId(null); }
  }

  if (error) {
    return (
      <div className="ur-screen">
        <Head />
        <div className="state state-error" role="alert">
          <div className="state-title">Could not load Users &amp; Roles</div>
          <div className="state-text">{error}</div>
        </div>
      </div>
    );
  }
  if (!data) {
    return (
      <div className="ur-screen">
        <Head />
        <div className="state" aria-busy="true">
          <div className="state-title">Loading the user directory...</div>
        </div>
      </div>
    );
  }

  const activeCount = data.users.filter((u) => u.is_active).length;

  return (
    <div className="ur-screen">
      <Head />

      <div className="ur-banner">
        <span className="ur-banner-glyph" aria-hidden="true">{G.doubleBar}</span>
        <div>
          <div className="ur-banner-title">Admin only {G.middot} every change is audited</div>
          <div className="ur-banner-text">
            Changing a role grants or revokes real authority - who can approve,
            release payouts, and edit the money rules. Deactivating a user ends
            their session immediately. Each action is confirmed and written to
            the audit log (who, when, before {G.arrow} after).
          </div>
        </div>
      </div>

      <div className="ur-section">
        <div className="ur-section-head">
          <div className="ur-section-title">
            Users {G.middot} {data.users.length} total, {activeCount} active
          </div>
          <div className="ur-section-note">
            Reassign a role inline, or activate / deactivate a login. You cannot
            change your own account, and the last active admin is protected.
          </div>
        </div>
        <UserTable
          rows={data.users}
          roleOptions={data.matrix.roles}
          partnerOptions={partners ?? []}
          busyId={busyId}
          onRequestActive={requestActive}
          onRequestRole={requestRole}
          onRequestPartner={requestPartner}
        />
      </div>

      <PermissionMatrix matrix={data.matrix} />

      {pending ? (
        <ConfirmDialog
          pending={pending}
          submitting={submitting}
          error={submitError}
          confirmRef={confirmBtn}
          onCancel={() => { if (!submitting) closeDialog(); }}
          onConfirm={confirm}
        />
      ) : null}
    </div>
  );
}

function Head() {
  return (
    <div className="ur-head">
      <div className="ur-head-title">Users &amp; Roles</div>
      <div className="ur-head-sub">
        Platform accounts, role assignments, and the permissions each role holds
      </div>
    </div>
  );
}

function ConfirmDialog({
  pending, submitting, error, confirmRef, onCancel, onConfirm,
}: {
  pending: Pending;
  submitting: boolean;
  error: string | null;
  confirmRef: React.RefObject<HTMLButtonElement>;
  onCancel: () => void;
  onConfirm: () => void;
}) {
  const { user } = pending;
  const isRole = pending.kind === 'role';
  const isPartner = pending.kind === 'partner';
  const deactivating = pending.kind === 'active' && !pending.makeActive;
  const escalating = isRole && isPrivilegedRole(pending.nextRole);

  const title = isPartner
    ? (pending.partnerId === null
      ? `Unlink ${user.name} from their partner?`
      : `Link ${user.name} to ${pending.partnerName}?`)
    : isRole
      ? `Change ${user.name}'s role?`
      : deactivating ? `Deactivate ${user.name}?` : `Reactivate ${user.name}?`;
  const confirmLabel = isPartner
    ? (pending.partnerId === null ? 'Unlink partner' : 'Link partner')
    : isRole
      ? 'Apply role change'
      : deactivating ? 'Deactivate user' : 'Reactivate user';

  return (
    <div className="ur-modal-backdrop" role="presentation" onClick={onCancel}>
      <div className="ur-modal" role="dialog" aria-modal="true" aria-label={title}
        onClick={(e) => e.stopPropagation()}>
        <div className="ur-modal-title">{title}</div>

        <div className={'ur-modal-warn' + (deactivating || escalating ? ' loud' : '')}>
          <span className="ur-modal-warn-glyph" aria-hidden="true">{G.doubleBar}</span>
          <div className="ur-modal-warn-text">
            {isPartner ? (
              pending.partnerId === null ? (
                <>The login stays a Partner role but can reach nothing until
                  linked again. Recorded in the audit log.</>
              ) : (
                <><strong>This login will see that partner&apos;s statements,
                  payouts and adjustments on the portal. </strong>
                  It stays refused on every internal screen. Recorded in the
                  audit log.</>
              )
            ) : isRole ? (
              <>
                {escalating ? (
                  <strong>This grants money-moving / compliance authority
                    (approvals, releases, config). </strong>
                ) : null}
                The change takes effect immediately and is recorded in the audit
                log.
              </>
            ) : deactivating ? (
              <>They will be signed out immediately and cannot log in until
                reactivated. Recorded in the audit log.</>
            ) : (
              <>They will be able to sign in again with their permissions.
                Recorded in the audit log.</>
            )}
          </div>
        </div>

        {isPartner ? (
          <div className="ur-diff">
            <div className="ur-diff-box">
              <div className="ur-diff-lab">from</div>
              <div className="ur-diff-val before">
                {user.partner_name ?? 'not linked'}
              </div>
            </div>
            <span className="ur-diff-arrow" aria-hidden="true">{G.arrow}</span>
            <div className="ur-diff-box">
              <div className="ur-diff-lab">to</div>
              <div className="ur-diff-val">
                {pending.partnerName ?? 'not linked'}
              </div>
            </div>
          </div>
        ) : isRole ? (
          <div className="ur-diff">
            <div className="ur-diff-box">
              <div className="ur-diff-lab">from</div>
              <div className="ur-diff-val before">{user.role_label}</div>
            </div>
            <span className="ur-diff-arrow" aria-hidden="true">{G.arrow}</span>
            <div className="ur-diff-box">
              <div className="ur-diff-lab">to</div>
              <div className="ur-diff-val">{pending.nextLabel}</div>
            </div>
          </div>
        ) : (
          <div className="ur-diff">
            <div className="ur-diff-box">
              <div className="ur-diff-lab">status</div>
              <div className="ur-diff-val before">{user.is_active ? 'Active' : 'Inactive'}</div>
            </div>
            <span className="ur-diff-arrow" aria-hidden="true">{G.arrow}</span>
            <div className="ur-diff-box">
              <div className="ur-diff-lab">status</div>
              <div className="ur-diff-val">{pending.makeActive ? 'Active' : 'Inactive'}</div>
            </div>
          </div>
        )}

        {error ? (
          <div className="ur-modal-error" role="alert">
            <span aria-hidden="true">{G.triangle}</span> {error}
          </div>
        ) : null}

        <div className="ur-modal-actions">
          <button type="button" className="btn btn-secondary ur-btn-sm"
            onClick={onCancel} disabled={submitting}>
            Cancel
          </button>
          <button ref={confirmRef} type="button"
            className={'btn ur-btn-sm ' + (deactivating ? 'btn-secondary ur-btn-danger' : 'btn-primary')}
            onClick={onConfirm} disabled={submitting}>
            {submitting ? 'Applying...' : confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
}
