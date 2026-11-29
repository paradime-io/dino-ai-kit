import { parseCsv } from './csv';
import type { Cell, ColumnType, Dataset, DatasetMeta, Datasets, Manifest, Row } from './types';

// The app reads static files that were copied into public/ at build time.
// It never calls Paradime or a warehouse, and it needs no credentials.
const base = import.meta.env.BASE_URL;

const COLUMN_TYPES: ColumnType[] = ['integer', 'number', 'boolean', 'date', 'datetime', 'string'];

async function fetchText(path: string): Promise<string> {
  const response = await fetch(base + path, { cache: 'no-cache' });
  if (!response.ok) throw new Error(`Could not load ${path} (HTTP ${response.status}).`);
  return response.text();
}

/** Only plain relative paths from the manifest are fetched. */
function safePath(path: unknown, fallback: string): string {
  const value = typeof path === 'string' ? path : fallback;
  return /^[\w-]+(\/[\w.-]+)+$/.test(value) && !value.includes('..') ? value : fallback;
}

function parseMeta(name: string, raw: unknown): DatasetMeta {
  const entry = (raw ?? {}) as Record<string, unknown>;
  const columns = Array.isArray(entry.columns) ? entry.columns : [];
  return {
    sql_file: safePath(entry.sql_file, `queries/${name}.sql`),
    csv_file: safePath(entry.csv_file, `data/${name}.csv`),
    rows: typeof entry.rows === 'number' ? entry.rows : 0,
    columns: columns.map((column) => {
      const c = (column ?? {}) as Record<string, unknown>;
      const type = COLUMN_TYPES.includes(c.type as ColumnType) ? (c.type as ColumnType) : 'string';
      return { name: String(c.name ?? ''), type };
    }),
    fetched_at: typeof entry.fetched_at === 'string' ? entry.fetched_at : null,
    row_limit: typeof entry.row_limit === 'number' ? entry.row_limit : null,
    truncated: entry.truncated === true,
    backend: typeof entry.backend === 'string' ? entry.backend : null,
  };
}

export async function loadManifest(): Promise<Manifest> {
  const raw: unknown = JSON.parse(await fetchText('data/manifest.json'));
  const entries = (raw as { datasets?: Record<string, unknown> } | null)?.datasets ?? {};
  const datasets: Record<string, DatasetMeta> = {};
  for (const [name, entry] of Object.entries(entries)) datasets[name] = parseMeta(name, entry);
  return { datasets };
}

/** Apply a manifest column type to one CSV cell. Anything that does not fit becomes null. */
export function coerce(raw: string | undefined, type: ColumnType): Cell {
  if (raw === undefined) return null;
  const text = raw.trim();
  if (text === '' || text.toLowerCase() === 'null') return null;
  switch (type) {
    case 'integer':
    case 'number': {
      const value = Number(text);
      return Number.isFinite(value) ? value : null;
    }
    case 'boolean': {
      const lower = text.toLowerCase();
      if (['true', 't', '1', 'yes'].includes(lower)) return true;
      if (['false', 'f', '0', 'no'].includes(lower)) return false;
      return null;
    }
    case 'date':
      return /^\d{4}-\d{2}-\d{2}/.test(text) ? text.slice(0, 10) : null;
    case 'datetime':
      return /^\d{4}-\d{2}-\d{2}/.test(text) ? text.replace(' ', 'T') : null;
    default:
      return raw;
  }
}

export async function loadDataset(name: string, meta: DatasetMeta): Promise<Dataset> {
  const [csvText, sql] = await Promise.all([
    fetchText(meta.csv_file),
    fetchText(meta.sql_file).catch(() => 'SQL not recorded.'),
  ]);
  const [header = [], ...records] = parseCsv(csvText);
  const types = new Map(meta.columns.map((column) => [column.name, column.type]));
  const rows: Row[] = records.map((record) => {
    const row: Row = {};
    header.forEach((column, index) => {
      row[column] = coerce(record[index], types.get(column) ?? 'string');
    });
    return row;
  });
  // A CSV column the manifest does not describe is still shown, as text.
  const columns = header.map((column) => ({ name: column, type: types.get(column) ?? ('string' as ColumnType) }));
  const truncated = meta.truncated || (meta.row_limit !== null && meta.row_limit > 0 && rows.length >= meta.row_limit);
  return { name, meta: { ...meta, columns, rows: rows.length }, rows, sql: sql.trim(), truncated };
}

export async function loadAll(): Promise<Datasets> {
  const manifest = await loadManifest();
  const loaded = await Promise.all(
    Object.entries(manifest.datasets).map(([name, meta]) => loadDataset(name, meta)),
  );
  return Object.fromEntries(loaded.map((dataset) => [dataset.name, dataset]));
}

export function columnType(dataset: Dataset, column: string): ColumnType | undefined {
  return dataset.meta.columns.find((c) => c.name === column)?.type;
}

/** Column names from `columns` that the dataset does not have. */
export function missingColumns(dataset: Dataset, columns: Array<string | undefined>): string[] {
  const known = new Set(dataset.meta.columns.map((c) => c.name));
  return columns.filter((c): c is string => Boolean(c) && !known.has(c as string));
}
