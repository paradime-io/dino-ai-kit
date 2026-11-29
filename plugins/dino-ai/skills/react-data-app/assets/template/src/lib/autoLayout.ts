import { distinctValues } from './aggregate';
import type { AppConfig, ChartConfig, Datasets } from './types';

/** A starting layout derived from the first dataset's column types. */
export function autoLayout(datasets: Datasets): AppConfig {
  const dataset = Object.values(datasets)[0]!;
  const columns = dataset.meta.columns;
  const dates = columns.filter((c) => c.type === 'date' || c.type === 'datetime').map((c) => c.name);
  const measures = columns.filter((c) => c.type === 'integer' || c.type === 'number').map((c) => c.name);
  const categories = columns
    .filter((c) => c.type === 'string')
    .map((c) => ({ name: c.name, count: distinctValues(dataset.rows, c.name).length }))
    .filter((c) => c.count > 1 && c.count <= 30);
  const charts: ChartConfig[] = [];
  const measure = measures[0];
  if (measure && dates[0]) {
    charts.push({
      type: 'line',
      title: `${measure} over time`,
      subtitle: `Sum of ${measure} by ${dates[0]}`,
      x: dates[0],
      y: measure,
      series: categories.find((c) => c.count <= 5)?.name,
    });
  }
  if (measure && categories[0]) {
    charts.push({
      type: 'hbar',
      title: `${measure} by ${categories[0].name}`,
      subtitle: `Sum of ${measure}`,
      x: categories[0].name,
      y: measure,
    });
  }
  return {
    title: `Dataset: ${dataset.name}`,
    summary: 'Automatic layout. Edit src/config.ts to say what this data shows.',
    dataset: dataset.name,
    dateColumn: dates[0] ?? null,
    filters: categories.slice(0, 3).map((c) => c.name),
    kpis: measures.slice(0, 3).map((m) => ({ label: `Total ${m}`, column: m, agg: 'sum' as const })),
    charts,
    table: {},
  };
}
