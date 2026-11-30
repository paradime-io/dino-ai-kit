// The shapes of the dataset files written by the kit's dataset.py, and of the
// app configuration in src/config.ts.

export type ColumnType = 'integer' | 'number' | 'boolean' | 'date' | 'datetime' | 'string';

export interface ColumnMeta {
  name: string;
  type: ColumnType;
}

/** One entry of data/manifest.json. */
export interface DatasetMeta {
  sql_file: string;
  csv_file: string;
  rows: number;
  columns: ColumnMeta[];
  fetched_at: string | null;
  row_limit: number | null;
  truncated: boolean;
  backend: string | null;
}

export interface Manifest {
  datasets: Record<string, DatasetMeta>;
}

/** A cell after its column type was applied. Dates stay ISO strings ("2026-03-01"), which sort correctly as text. */
export type Cell = string | number | boolean | null;
export type Row = Record<string, Cell>;

export interface Dataset {
  name: string;
  meta: DatasetMeta;
  rows: Row[];
  sql: string;
  /** True when the manifest says so, or when the row count reached the row limit. */
  truncated: boolean;
}

export type Datasets = Record<string, Dataset>;

/** number, number:1, integer, compact, currency:USD, percent (value is a ratio), percent-whole. */
export type NumberFormat = string;

export type Aggregate = 'sum' | 'avg' | 'min' | 'max' | 'count' | 'last';

export interface KpiConfig {
  label: string;
  /** Defaults to the main dataset. */
  dataset?: string;
  column?: string;
  agg?: Aggregate;
  /** For a ratio, give both parts so it is recomputed from sums under filters. */
  numerator?: string;
  denominator?: string;
  format?: NumberFormat;
  note?: string;
}

export interface ChartConfig {
  type: 'line' | 'bar' | 'hbar' | 'scatter';
  /** The finding this chart shows. */
  title: string;
  /** Unit, grain and time range. */
  subtitle: string;
  dataset?: string;
  x: string;
  y: string;
  series?: string;
  format?: NumberFormat;
  /** Scatter only: format of the x axis. */
  xFormat?: NumberFormat;
  xLabel?: string;
  yLabel?: string;
  /** Scatter only: column naming each point in the tooltip. */
  label?: string;
  /** hbar without a series: how many bars to keep after sorting. Default 15. */
  top?: number;
  /** bar with a series: 'normalize' draws 100% bars. */
  stack?: 'normalize';
  note?: string;
}

export interface TableConfig {
  dataset?: string;
  title?: string;
  columns?: string[];
  formats?: Record<string, NumberFormat>;
  pageSize?: number;
}

export interface AppConfig {
  /** The main finding. */
  title: string;
  summary?: string;
  /** The main dataset: filters are built from its columns. null lays the app out automatically from the first dataset. */
  dataset: string | null;
  dateColumn?: string | null;
  /** Text columns offered as filters. A filter applies to every dataset that has a column of that name. */
  filters?: string[];
  kpis?: KpiConfig[];
  charts?: ChartConfig[];
  /** null for no table. */
  table?: TableConfig | null;
  /** Locale for numbers and dates, for example "en" or "en-GB". */
  locale?: string;
}

export interface FilterState {
  /** Inclusive range over the date column, as ISO strings. */
  period: { column: string; from: string; to: string } | null;
  /** Chosen values per column. A missing or empty list means all. */
  values: Record<string, string[]>;
}
