// HIER-1: the Team Split types and calls. One client, two scopes: a staff
// user names the partner; a partner login is its own partner and names none.
// The server is the fence either way (core/hier_views.py).
import { downloadNamed, request, uploadForm } from '../../api/client';
import { saveBlob } from '../../lib/download';

export type Scope = { kind: 'staff'; partnerId: number } | { kind: 'portal' };

export type SplitModelValue = 'GENERIC' | 'XLNC';
export type RuleStatus = 'DRAFT' | 'SUBMITTED' | 'APPROVED' | 'REJECTED' | 'SUPERSEDED';
export type SplitStatus = 'ESTIMATED' | 'FINAL' | 'HOLD' | 'CANCELLED' | 'REVERSED';
export type UnfilledTo = 'PARTNER' | 'SELLER';

export interface Choice { value: string; label: string; }

export interface Flags {
  can_manage: boolean;
  can_admin: boolean;
  can_approve: boolean;
  can_run: boolean;
}

export interface Setup {
  split_model: SplitModelValue;
  split_model_label: string;
  default_partner_share_pct: string;
  is_active: boolean;
}

export interface RuleLine { level: number; share_pct: string; }

export interface Overview {
  partner: { id: number; name: string; partner_code: string | null };
  setup: Setup | null;
  models: Choice[];
  unfilled_choices: Choice[];
  products: Choice[];
  insurers: { id: number; name: string }[];
  team_count: number;
  team_levels: number[];
  rules_waiting: number;
  rules_approved: number;
  starting_lines: RuleLine[];
  cycles: string[];
  max_level: number;
  flags: Flags;
}

export interface TeamRow {
  id: number;
  code: string;
  name: string;
  designation: string;
  email: string;
  mobile: string;
  active: boolean;
  level: number | null;
  parent_code: string | null;
  parent_name: string | null;
  since: string | null;
  ended: string | null;
  reports: number;
  has_login: boolean;
}

export interface Placement {
  parent: string | null;
  level: number;
  effective_from: string;
  effective_to: string | null;
}

export type UploadAction = 'NEW' | 'MOVED' | 'BACK' | 'DETAILS' | 'SAME' | '';

export interface UploadRow {
  row_no: number;
  code: string;
  name: string;
  parent_code: string | null;
  level: number | null;
  action: UploadAction;
  errors: string[];
}

export interface UploadResult {
  ok: boolean;
  applied: boolean;
  rows: UploadRow[];
  counts: Record<string, number>;
  not_in_file: number;
  effective_from: string;
  sheet: string;
  columns: string[];
}

export interface Rule {
  id: number;
  partner_id: number;
  partner?: string;
  insurer_id: number | null;
  insurer: string | null;
  product: string | null;
  product_label: string | null;
  scope_label: string;
  effective_from: string;
  version_no: number;
  status: RuleStatus;
  status_label: string;
  unfilled_to: UnfilledTo;
  unfilled_to_label: string;
  note: string;
  created_by: string | null;
  created_by_id: number | null;
  created_at: string;
  submitted_by: string | null;
  submitted_by_id: number | null;
  submitted_at: string | null;
  decided_by: string | null;
  decided_at: string | null;
  decision_note: string;
  lines: RuleLine[];
  total_pct: string;
}

export interface RuleBody {
  effective_from: string;
  lines: RuleLine[];
  unfilled_to: string;
  insurer_id: number | null;
  product: string;
  note: string;
}

export interface MemberLabel { id: number; code: string; name: string; }

export interface SplitLine {
  id: number;
  to: 'PARTNER' | 'MEMBER';
  member: MemberLabel | null;
  level: number;
  share_pct: string;
  amount: string;
  kind: 'SHARE' | 'UNFILLED' | 'ROUNDING' | 'REVERSAL';
  kind_label: string;
  cycle: string;
}

export interface SplitRow {
  id: number;
  policy_no: string;
  product_label: string;
  insurer: string;
  issue_date: string | null;
  net_premium: string | null;
  status: SplitStatus;
  status_label: string;
  hold_code: string | null;
  hold_label: string | null;
  hold_detail: string | null;
  base_amount: string | null;
  seller_code: string | null;
  seller: MemberLabel | null;
  rule: { id: number; version_no: number; effective_from: string; scope: string } | null;
  chain: { level: number; member: MemberLabel | null }[];
  chain_as_of: string | null;
  to_partner: string;
  to_team: string;
  lines: SplitLine[];
}

export interface CycleSummary {
  cycle: string;
  records: number;
  priced_records: number;
  not_yet_split: number;
  by_status: { status: SplitStatus; label: string; count: number }[];
  holds: { code: string; label: string; count: number }[];
  commission_split: string;
  to_partner: string;
  to_team: string;
  shared: string;
  less_taken_back: string;
  final_base_changed: number;
  taken_back_policies: number;
  taken_back: string;
}

export interface Buckets { estimated: string; final: string; reversed: string; total: string; }

export interface Statement {
  cycle: string;
  partner_keeps: Buckets;
  members: (Buckets & { member: MemberLabel; level: number | null; policies: number })[];
}

export interface SplitsPayload {
  summary: CycleSummary;
  rows: SplitRow[];
  statement: Statement;
  can_run: boolean;
}

export interface RunCounts {
  estimated: number; final_now: number; final_kept: number; hold: number;
  cancelled: number; reversed: number; reversal_flagged: number;
  not_priced: number; records: number;
}

export interface HistoryRow {
  when: string;
  who: string | null;
  action: string;
  action_label: string;
  entity: string;
  before: Record<string, unknown> | null;
  after: Record<string, unknown> | null;
}

export interface LoginRow {
  member_id: number;
  code: string;
  name: string;
  email: string;
  level: number | null;
  active_member: boolean;
  username: string | null;
  login_active: boolean | null;
  has_password: boolean | null;
  last_login: string | null;
}

export interface FreshLogin { code: string; name: string; username: string; password: string; }

export interface LoginsPayload {
  rows: LoginRow[];
  can_admin?: boolean;
  made?: FreshLogin[];
  skipped?: { code?: string; reason: string }[];
}

export interface IndexPartner {
  partner_id: number;
  partner: string;
  partner_code: string | null;
  split_model: SplitModelValue;
  split_model_label: string;
  is_active: boolean;
  members: number;
  rules_approved: number;
  rules_waiting: number;
}

export interface IndexPayload {
  partners: IndexPartner[];
  other_partners: { id: number; name: string; partner_code: string | null }[];
  waiting: Rule[];
  models: Choice[];
  default_partner_share_pct: string;
  flags: { can_admin: boolean; can_edit: boolean; can_approve: boolean };
}

async function save(path: string): Promise<void> {
  const { blob, filename } = await downloadNamed(path);
  saveBlob(blob, filename ?? 'download.xlsx');
}

/** The paths of one scope. Staff routes carry the partner id; the portal's
 *  carry none (the server reads the login's own partner). */
function paths(scope: Scope) {
  if (scope.kind === 'staff') {
    const base = '/hierarchy/' + scope.partnerId + '/';
    return {
      overview: base, team: base + 'team/', upload: base + 'team/upload/',
      member: (id: number) => base + 'team/' + id + '/',
      rules: base + 'rules/', rule: (id: number) => '/hierarchy/rules/' + id + '/',
      splits: base + 'splits/', history: base + 'history/',
      exportOf: (slug: string) => base + 'export/' + slug + '/',
      template: '/hierarchy/team-template/',
    };
  }
  const base = '/portal/team/';
  return {
    overview: base, team: base + 'members/', upload: base + 'members/upload/',
    member: (id: number) => base + 'members/' + id + '/',
    rules: base + 'rules/', rule: (id: number) => base + 'rules/' + id + '/',
    splits: base + 'splits/', history: base + 'history/',
    exportOf: (slug: string) => base + 'export/' + slug + '/',
    template: base + 'template/',
  };
}

export function teamClient(scope: Scope) {
  const p = paths(scope);
  return {
    overview: () => request<Overview>(p.overview),
    team: () => request<{ rows: TeamRow[]; on: string }>(p.team),
    addMember: (body: Record<string, unknown>) =>
      request<{ rows: TeamRow[] }>(p.team, { method: 'POST', body }),
    memberHistory: (id: number) =>
      request<{ history: Placement[] }>(p.member(id)),
    memberAction: (id: number, body: Record<string, unknown>) =>
      request<{ rows: TeamRow[] }>(p.member(id), { method: 'POST', body }),
    upload: (file: File, effectiveFrom: string, apply: boolean) => {
      const form = new FormData();
      form.append('file', file);
      form.append('effective_from', effectiveFrom);
      if (apply) form.append('apply', '1');
      return uploadForm<UploadResult>(p.upload, form);
    },
    rules: () => request<{ rules: Rule[] }>(p.rules),
    createRule: (body: RuleBody) => request<Rule>(p.rules, { method: 'POST', body }),
    ruleAction: (id: number, body: Record<string, unknown>) =>
      request<Rule & { discarded?: boolean }>(p.rule(id), { method: 'POST', body }),
    splits: (cycle: string, status: string) =>
      request<SplitsPayload>(p.splits + '?cycle=' + cycle.slice(0, 7)
        + (status ? '&status=' + status : '')),
    history: () => request<{ rows: HistoryRow[] }>(p.history),
    download: (slug: 'splits' | 'statement' | 'team' | 'changes', cycle?: string) =>
      save(p.exportOf(slug) + (cycle ? '?cycle=' + cycle.slice(0, 7) : '')),
    template: () => save(p.template),
  };
}

export type TeamClient = ReturnType<typeof teamClient>;

/** Staff-only calls: the index, the model, approvals, the run, the logins. */
export const staffTeam = {
  index: () => request<IndexPayload>('/hierarchy/'),
  setModel: (partnerId: number, body: Record<string, unknown>) =>
    request<Overview>('/hierarchy/' + partnerId + '/model/', { method: 'POST', body }),
  decide: (ruleId: number, approve: boolean, note: string) =>
    request<Rule>('/hierarchy/rules/' + ruleId + '/decide/',
      { method: 'POST', body: { approve, note } }),
  run: (partnerId: number, cycle: string, rereadTeam: boolean) =>
    request<{ counts: RunCounts; summary: CycleSummary }>(
      '/hierarchy/' + partnerId + '/splits/run/',
      { method: 'POST', body: { cycle: cycle.slice(0, 7), reread_team: rereadTeam } }),
  logins: (partnerId: number) =>
    request<LoginsPayload>('/hierarchy/' + partnerId + '/logins/'),
  loginAction: (partnerId: number, body: Record<string, unknown>) =>
    request<LoginsPayload>('/hierarchy/' + partnerId + '/logins/', { method: 'POST', body }),
};

// ---- the member's own surface ---------------------------------------------

export interface MemberTotals extends Buckets { policies: number; }

export interface MemberOverview {
  member: {
    code: string; name: string; designation: string;
    level: number | null; active: boolean; reports_to: string | null;
  };
  partner: string;
  own_totals: MemberTotals;
  team_totals: MemberTotals;
  cycles: string[];
  team: { code: string; name: string; level: number; parent_code: string }[];
}

export interface MemberLine {
  cycle: string;
  policy_no: string;
  product_label: string;
  insurer: string;
  issue_date: string | null;
  net_premium: string | null;
  member: MemberLabel;
  member_level: number;
  share_pct: string;
  amount: string;
  state: 'ESTIMATED' | 'FINAL' | 'REVERSAL';
  state_label: string;
  kind_label: string;
}

export interface MemberStatementPayload {
  rows: MemberLine[];
  totals: MemberTotals;
  cycles: string[];
}

function memberQuery(scope: 'own' | 'team', cycle: string): string {
  return '?scope=' + scope + (cycle ? '&cycle=' + cycle.slice(0, 7) : '');
}

export const memberApi = {
  overview: () => request<MemberOverview>('/member/'),
  statement: (scope: 'own' | 'team', cycle: string) =>
    request<MemberStatementPayload>('/member/statement/' + memberQuery(scope, cycle)),
  download: (scope: 'own' | 'team', cycle: string) =>
    save('/member/statement/export/' + memberQuery(scope, cycle)),
};
