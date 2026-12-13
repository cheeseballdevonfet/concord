// GRID-API-1: the pure logic of the Grid API screen - what the form sends,
// which inputs a product shows, and the example call. No React, no fetch.
import type { QuoteAnswer, QuoteRequest } from './gridApiClient';

export type Product = 'HEALTH' | 'MOTOR' | 'LIFE' | 'SME' | 'TRAVEL';

export interface QuoteForm {
  partner_code: string;
  product: string;
  insurer: string;
  business_type: string;
  net_premium: string;
  policy_date: string;
  plan_name: string;
  segment: string;
  sum_insured: string;
  insured_age: string;
  vehicle_type: string;
  policy_type: string;
  od_premium: string;
  passengers: string;
  premium_paying_term: string;
  policy_term_years: string;
  premium_gst: string;
}

export const EMPTY_FORM: QuoteForm = {
  partner_code: '', product: 'HEALTH', insurer: '', business_type: 'FRESH',
  net_premium: '', policy_date: '', plan_name: '', segment: '',
  sum_insured: '', insured_age: '', vehicle_type: '', policy_type: '',
  od_premium: '', passengers: '', premium_paying_term: '',
  policy_term_years: '', premium_gst: '',
};

/** The extra inputs each product shows. The server accepts every field for
 *  every product; this only keeps the form short. */
export const PRODUCT_INPUTS: Record<string, Array<keyof QuoteForm>> = {
  HEALTH: ['sum_insured', 'plan_name', 'insured_age', 'policy_term_years', 'segment'],
  MOTOR: ['vehicle_type', 'policy_type', 'od_premium', 'passengers'],
  LIFE: ['plan_name', 'premium_paying_term'],
  SME: ['plan_name', 'policy_type', 'premium_gst'],
  TRAVEL: [],
};

const ALWAYS: Array<keyof QuoteForm> = [
  'partner_code', 'product', 'insurer', 'business_type', 'net_premium',
  'policy_date',
];

const WHOLE_NUMBERS: Array<keyof QuoteForm> = [
  'insured_age', 'passengers', 'premium_paying_term', 'policy_term_years',
];

/** The JSON body for the form: only the inputs the product shows, blanks
 *  left out, whole numbers sent as numbers. Money stays text so no digit
 *  is lost on the way. */
export function buildRequest(form: QuoteForm): QuoteRequest {
  const names = ALWAYS.concat(PRODUCT_INPUTS[form.product] ?? []);
  const out: QuoteRequest = {};
  for (const name of names) {
    const value = form[name].trim();
    if (value === '') continue;
    out[name] = WHOLE_NUMBERS.includes(name) && /^\d+$/.test(value)
      ? Number(value) : value;
  }
  return out;
}

/** The response as the Beyond server sees it: the staff-only provenance is
 *  left out unless the key has detail turned on. */
export function publicAnswer(answer: QuoteAnswer): QuoteAnswer {
  const rest: QuoteAnswer = { ...answer };
  delete rest.detail;
  return rest;
}

/** The curl line for a request. The key is a placeholder - a real key is
 *  shown once, on the Keys tab, and never put here. */
export function curlFor(origin: string, body: QuoteRequest): string {
  return [
    'curl -X POST ' + origin + '/api/quote/estimate/ \\',
    '  -H "X-API-Key: YOUR_KEY" \\',
    '  -H "Content-Type: application/json" \\',
    "  -d '" + JSON.stringify(body) + "'",
  ].join('\n');
}

export interface Sample { label: string; form: Partial<QuoteForm>; }

export const SAMPLES: Sample[] = [
  {
    label: 'Health, fresh, 10 lakh',
    form: {
      product: 'HEALTH', insurer: 'Niva Bupa Health Insurance Company Limited',
      business_type: 'FRESH', net_premium: '19316.21', sum_insured: '1000000',
    },
  },
  {
    label: 'Health renewal',
    form: {
      product: 'HEALTH', insurer: 'Care Health Insurance Ltd',
      business_type: 'RENEWAL', net_premium: '11813', sum_insured: '800000',
    },
  },
  {
    label: 'Car, comprehensive',
    form: {
      product: 'MOTOR', insurer: 'Go Digit General Insurance Limited',
      business_type: 'FRESH', net_premium: '14250', vehicle_type: 'PVT_4W',
      policy_type: 'COMPREHENSIVE', od_premium: '9800',
    },
  },
  {
    label: 'Two-wheeler, TP',
    form: {
      product: 'MOTOR', insurer: 'Zuno General Insurance Ltd',
      business_type: 'FRESH', net_premium: '714', vehicle_type: 'PVT_2W',
      policy_type: 'TP',
    },
  },
  {
    label: 'Car, OD premium missing',
    form: {
      product: 'MOTOR', insurer: 'ICICI Lombard General Insurance Company Limited',
      business_type: 'FRESH', net_premium: '14250', vehicle_type: 'PVT_4W',
      policy_type: 'COMPREHENSIVE',
    },
  },
  {
    label: 'Unknown insurer name',
    form: {
      product: 'HEALTH', insurer: 'Some New Insurer Ltd',
      business_type: 'FRESH', net_premium: '10000', sum_insured: '500000',
    },
  },
];

export function applySample(current: QuoteForm, sample: Sample): QuoteForm {
  return { ...EMPTY_FORM, partner_code: current.partner_code,
    policy_date: current.policy_date, ...sample.form };
}

export const FIELD_LABELS: Record<keyof QuoteForm, string> = {
  partner_code: 'Partner code',
  product: 'Product',
  insurer: 'Insurer',
  business_type: 'Business type',
  net_premium: 'Net premium',
  policy_date: 'Policy date',
  plan_name: 'Plan name',
  segment: 'Segment',
  sum_insured: 'Sum insured',
  insured_age: "Insured's age",
  vehicle_type: 'Vehicle type',
  policy_type: 'Policy type',
  od_premium: 'OD premium',
  passengers: 'Passengers',
  premium_paying_term: 'Premium paying term',
  policy_term_years: 'Policy term (years)',
  premium_gst: 'GST on premium',
};

/** yyyy-mm-dd for a local date, `days` before today. */
export function isoDay(today: Date, daysBack = 0): string {
  const d = new Date(today.getFullYear(), today.getMonth(), today.getDate() - daysBack);
  const mm = String(d.getMonth() + 1).padStart(2, '0');
  const dd = String(d.getDate()).padStart(2, '0');
  return d.getFullYear() + '-' + mm + '-' + dd;
}

/** One short line for a lead row's estimate cell. */
export function leadOutcome(answer: QuoteAnswer | null): {
  tone: 'ok' | 'hold' | 'none'; text: string;
} {
  if (answer === null) return { tone: 'none', text: 'No plan picked yet' };
  if (answer.status === 'OK') {
    return { tone: 'ok', text: (answer.rate_pct ?? '') + '%' };
  }
  if (answer.status === 'INVALID') {
    const fields = Object.keys(answer.errors ?? {}).join(', ');
    return { tone: 'hold', text: 'Unreadable: ' + fields };
  }
  return { tone: 'hold', text: answer.reason ?? 'Not available' };
}
