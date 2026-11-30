import { formatDate } from '../lib/format';
import type { Dataset } from '../lib/types';

/** Where the numbers come from: per dataset, its size, fetch time, row limit and SQL. */
export function DataFooter({ datasets }: { datasets: Dataset[] }) {
  return (
    <footer className="data-footer">
      <h2>Data</h2>
      <p>
        This app reads saved query results. It does not connect to the warehouse. To update it, re-run the queries
        below through Paradime and rebuild the app (see README.md).
      </p>
      {datasets.map((dataset) => {
        const facts = [
          `${dataset.rows.length} ${dataset.rows.length === 1 ? 'row' : 'rows'}`,
          `fetched ${dataset.meta.fetched_at ? formatDate(dataset.meta.fetched_at, 'datetime') : 'at an unrecorded time'}`,
          dataset.meta.backend ? `through Paradime (${dataset.meta.backend})` : 'through Paradime',
          dataset.meta.row_limit ? `row limit ${dataset.meta.row_limit}` : '',
          dataset.truncated ? 'TRUNCATED at the row limit' : '',
        ].filter(Boolean);
        return (
          <div className="dataset" key={dataset.name}>
            <h3>{dataset.name}</h3>
            <p className="facts">{facts.join(' · ')}</p>
            <details>
              <summary>SQL</summary>
              <pre>{dataset.sql}</pre>
            </details>
          </div>
        );
      })}
    </footer>
  );
}
