import type { ReactNode } from 'react';
import { missingColumns } from '../lib/data';
import type { ChartConfig, Dataset, Row } from '../lib/types';
import { BarChartView } from './BarChartView';
import { ScatterChartView } from './ScatterChartView';
import { TimeSeriesChart } from './TimeSeriesChart';

interface Props {
  chart: ChartConfig;
  dataset: Dataset;
  /** The dataset's rows after filters. */
  rows: Row[];
  /** Active filters this dataset has no column for. */
  unfiltered: string[];
  wide: boolean;
}

/** The frame every chart shares: finding, unit and range, then the chart or the state that replaces it. */
export function ChartCard({ chart, dataset, rows, unfiltered, wide }: Props) {
  const missing = missingColumns(dataset, [chart.x, chart.y, chart.series, chart.label]);
  let body: ReactNode;
  if (missing.length > 0) {
    body = (
      <p className="state error" role="alert">
        Column not in dataset {dataset.name}: {missing.join(', ')}. Check src/config.ts against data/manifest.json.
      </p>
    );
  } else if (rows.length === 0) {
    body = <p className="state">{dataset.rows.length === 0 ? 'The query returned no rows.' : 'No rows match these filters.'}</p>;
  } else if (chart.type === 'scatter') {
    body = <ScatterChartView chart={chart} dataset={dataset} rows={rows} />;
  } else if (chart.type === 'line') {
    body = <TimeSeriesChart chart={chart} dataset={dataset} rows={rows} />;
  } else {
    body = <BarChartView chart={chart} dataset={dataset} rows={rows} />;
  }
  return (
    <section className={wide ? 'card wide' : 'card'}>
      <h2>{chart.title}</h2>
      <p className="subtitle">{chart.subtitle}</p>
      {dataset.truncated && (
        <p className="flag">Incomplete: the query hit the {dataset.meta.row_limit}-row limit, so some rows are missing.</p>
      )}
      <figure aria-label={`${chart.title}. ${chart.subtitle}`}>{body}</figure>
      {unfiltered.length > 0 && <p className="note">Not affected by the filter on {unfiltered.join(', ')}.</p>}
      {chart.note && <p className="note">{chart.note}</p>}
    </section>
  );
}
