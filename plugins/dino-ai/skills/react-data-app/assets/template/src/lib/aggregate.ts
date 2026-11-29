import type { Cell, Dataset, FilterState, KpiConfig, Row } from './types';

/** Apply each filter to a dataset when the dataset has that column; otherwise leave it alone. */
export function applyFilters(dataset: Dataset, filters: FilterState): Row[] {
  const columns = new Set(dataset.meta.columns.map((c) => c.name));
  let rows = dataset.rows;
  const period = filters.period;
  if (period && columns.has(period.column)) {
    rows = rows.filter((row) => {
      const value = row[period.column];
      return typeof value === 'string' && value.slice(0, 10) >= period.from && value.slice(0, 10) <= period.to;
    });
  }
  for (const [column, chosen] of Object.entries(filters.values)) {
    if (chosen.length === 0 || !columns.has(column)) continue;
    const allowed = new Set(chosen);
    rows = rows.filter((row) => allowed.has(String(row[column])));
  }
  return rows;
}

/** Which of the active filters do not apply to this dataset, for telling the reader. */
export function filtersNotApplied(dataset: Dataset, filters: FilterState): string[] {
  const columns = new Set(dataset.meta.columns.map((c) => c.name));
  const active = Object.entries(filters.values).filter(([, chosen]) => chosen.length > 0).map(([column]) => column);
  return active.filter((column) => !columns.has(column));
}

function numbers(rows: Row[], column: string): number[] {
  return rows.map((row) => row[column]).filter((v): v is number => typeof v === 'number');
}

function sum(values: number[]): number {
  return values.reduce((total, value) => total + value, 0);
}

export function kpiValue(rows: Row[], kpi: KpiConfig): number | null {
  if (rows.length === 0) return null;
  if (kpi.numerator && kpi.denominator) {
    // A ratio is recomputed from its parts, never averaged across rows.
    const denominator = sum(numbers(rows, kpi.denominator));
    return denominator === 0 ? null : sum(numbers(rows, kpi.numerator)) / denominator;
  }
  if (kpi.agg === 'count') return rows.length;
  if (!kpi.column) return null;
  const values = numbers(rows, kpi.column);
  if (values.length === 0) return null;
  switch (kpi.agg ?? 'sum') {
    case 'avg':
      return sum(values) / values.length;
    case 'min':
      return Math.min(...values);
    case 'max':
      return Math.max(...values);
    case 'last':
      return values[values.length - 1]!;
    default:
      return sum(values);
  }
}

export interface Pivot {
  /** One object per x value: { x, [seriesName]: summed y }. */
  points: Array<Record<string, Cell>>;
  /** Series names in order of first appearance. Without a series column, the y column name. */
  series: string[];
}

/**
 * Sum `y` to one point per x value (and series). Correct for additive
 * measures only: a ratio or a distinct count must come from the SQL at the
 * grain it is shown.
 */
export function pivot(rows: Row[], x: string, y: string, series?: string, sortX = false): Pivot {
  const points = new Map<string, Record<string, Cell>>();
  const names: string[] = [];
  for (const row of rows) {
    const key = String(row[x]);
    const name = series ? String(row[series] ?? '(blank)') : y;
    if (!names.includes(name)) names.push(name);
    let point = points.get(key);
    if (!point) {
      point = { x: row[x] ?? null };
      points.set(key, point);
    }
    const value = row[y];
    if (typeof value === 'number') point[name] = ((point[name] as number | undefined) ?? 0) + value;
  }
  const list = [...points.values()];
  if (sortX) {
    list.sort((a, b) => (a.x === b.x ? 0 : a.x === null ? 1 : b.x === null ? -1 : a.x < b.x ? -1 : 1));
  }
  return { points: list, series: names };
}

/** Rescale each point so its series sum to 1, for 100% stacked bars. */
export function normalize(data: Pivot): Pivot {
  const points = data.points.map((point) => {
    const total = sum(data.series.map((name) => (typeof point[name] === 'number' ? (point[name] as number) : 0)));
    const scaled: Record<string, Cell> = { x: point.x ?? null };
    for (const name of data.series) {
      scaled[name] = total ? ((point[name] as number | undefined) ?? 0) / total : null;
    }
    return scaled;
  });
  return { points, series: data.series };
}

/**
 * Series names in the order they first appear in the unfiltered rows. Colours
 * are assigned from this list, so a series keeps its colour when a filter
 * removes the others.
 */
export function seriesOrder(rows: Row[], series: string | undefined, fallback: string[]): string[] {
  if (!series) return fallback;
  const names: string[] = [];
  for (const row of rows) {
    const name = String(row[series] ?? '(blank)');
    if (!names.includes(name)) names.push(name);
  }
  return names;
}

export function distinctValues(rows: Row[], column: string): string[] {
  const seen = new Set<string>();
  for (const row of rows) {
    const value = row[column];
    if (value !== null && value !== undefined) seen.add(String(value));
  }
  return [...seen].sort();
}
