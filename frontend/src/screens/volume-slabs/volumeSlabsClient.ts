// VOLUME-GRIDS-1: the Volume Slabs types and calls. The server measures the
// month, names each slab and words every reason (core/volume_slabs.py); this
// client only carries it.
import { request } from '../../api/client';

export type ConditionStatus = 'MET' | 'NOT_MET' | 'UNKNOWN' | 'LEFT_OUT';

export interface Condition {
  code: string;
  label: string;
  status: ConditionStatus;
  detail: string;
  actual_pct: string | null;
  needed_pct: string | null;
}

export interface SlabLine {
  product: string;
  insurer: string;
  fresh: string;
  fresh_low: string;
  fresh_high: string;
  other: string;
  policies: number;
  unsure_policies: number;
  earned: string | null;
  earned_label: string | null;
  earned_reason: string;
  paid: string | null;
  paid_label: string | null;
  paid_reason: string;
}

export interface PartnerMonth {
  partner_id: number;
  partner_name: string;
  partner_code: string | null;
  slab_code: string | null;
  on_volume_grid: boolean;
  total_book: string;
  by_product: Record<string, string>;
  conditions: Condition[];
  lines: SlabLine[];
  lines_held: number;
}

export interface SettingVersion {
  id: number;
  value: string;
  effective_month: string;
  is_current: boolean;
  note: string;
  created_at: string | null;
}

export interface Setting {
  key: string;
  name: string;
  label: string;
  unit: 'rupees' | 'percent';
  value: string | null;
  versions: SettingVersion[];
}

export interface VolumeMonth {
  cycle_month: string;
  config_reason: string;
  settings: Setting[];
  slabs: { code: string; label: string }[];
  partners: PartnerMonth[];
  can_edit: boolean;
  volume_only: boolean;
}

function query(month: string, everyone: boolean): string {
  return '?month=' + encodeURIComponent(month) + (everyone ? '&all=1' : '');
}

export const volumeSlabs = {
  month: (month: string, everyone: boolean) =>
    request<VolumeMonth>('/volume-slabs/' + query(month, everyone)),
  setValue: (month: string, everyone: boolean, body: {
    key: string; value: string; effective_month: string; note: string;
  }) => request<VolumeMonth>('/volume-slabs/settings/' + query(month, everyone),
    { method: 'POST', body }),
};
