import type { NumberFormat } from './types';

let locale = 'en';

export function setLocale(value: string | undefined): void {
  locale = value || 'en';
}

const BLANK = '–';

function options(format: NumberFormat | undefined, compact: boolean): { intl: Intl.NumberFormatOptions; scale: number } {
  const [kind, arg] = (format ?? 'number').split(':');
  let intl: Intl.NumberFormatOptions = { maximumFractionDigits: 2 };
  let scale = 1;
  if (kind === 'integer') intl = { maximumFractionDigits: 0 };
  else if (kind === 'number' && arg !== undefined) intl = { minimumFractionDigits: Number(arg), maximumFractionDigits: Number(arg) };
  else if (kind === 'compact') intl = { notation: 'compact', maximumFractionDigits: 1 };
  else if (kind === 'currency') intl = { style: 'currency', currency: arg || 'USD', maximumFractionDigits: 0 };
  else if (kind === 'percent') intl = { style: 'percent', maximumFractionDigits: 1 };
  else if (kind === 'percent-whole') {
    intl = { style: 'percent', maximumFractionDigits: 1 };
    scale = 0.01;
  }
  if (compact && intl.style !== 'percent') intl = { ...intl, notation: 'compact', maximumFractionDigits: 1, minimumFractionDigits: undefined };
  return { intl, scale };
}

/** Full precision for tiles, tooltips, tables and labels. */
export function formatNumber(value: unknown, format?: NumberFormat): string {
  if (typeof value !== 'number' || !Number.isFinite(value)) return BLANK;
  const { intl, scale } = options(format, false);
  try {
    return new Intl.NumberFormat(locale, intl).format(value * scale);
  } catch {
    return new Intl.NumberFormat(locale).format(value);
  }
}

/** Abbreviated for axis ticks: $150K. */
export function formatAxis(value: unknown, format?: NumberFormat): string {
  if (typeof value !== 'number' || !Number.isFinite(value)) return '';
  const { intl, scale } = options(format, true);
  try {
    return new Intl.NumberFormat(locale, intl).format(value * scale);
  } catch {
    return String(value);
  }
}

// Dates are read and shown in UTC so a day never shifts with the viewer's time zone.
function toDate(value: string): Date | null {
  const m = /^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2})(?::(\d{2}))?)?/.exec(value);
  if (!m) return null;
  return new Date(Date.UTC(+m[1]!, +m[2]! - 1, +m[3]!, +(m[4] ?? 0), +(m[5] ?? 0), +(m[6] ?? 0)));
}

export type DateStyle = 'month' | 'day' | 'datetime';

export function formatDate(value: unknown, style: DateStyle): string {
  if (typeof value !== 'string' || value === '') return BLANK;
  const date = toDate(value);
  if (!date) return value;
  const intl: Intl.DateTimeFormatOptions =
    style === 'month'
      ? { month: 'short', year: 'numeric', timeZone: 'UTC' }
      : style === 'day'
        ? { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' }
        : { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit', hour12: false, timeZone: 'UTC' };
  const text = new Intl.DateTimeFormat(locale, intl).format(date);
  return style === 'datetime' ? `${text} UTC` : text;
}

/** Month labels when every date is the first of a month, day labels otherwise. */
export function dateStyleFor(values: unknown[]): DateStyle {
  const dates = values.filter((v): v is string => typeof v === 'string');
  if (dates.some((v) => v.length > 10)) return 'datetime';
  return dates.length > 0 && dates.every((v) => v.slice(8, 10) === '01') ? 'month' : 'day';
}
