import { useEffect, useMemo, useState } from 'react';
import { ChartCard } from './components/ChartCard';
import { DataFooter } from './components/DataFooter';
import { DataTable } from './components/DataTable';
import { Filters } from './components/Filters';
import { KpiTile } from './components/KpiTile';
import { app as configured } from './config';
import { applyFilters, filtersNotApplied } from './lib/aggregate';
import { autoLayout } from './lib/autoLayout';
import { loadAll } from './lib/data';
import { formatDate, setLocale } from './lib/format';
import type { Datasets, FilterState } from './lib/types';

type Load = { status: 'loading' } | { status: 'error'; message: string } | { status: 'ready'; datasets: Datasets };

const NO_FILTERS: FilterState = { period: null, values: {} };

export function App() {
  const [load, setLoad] = useState<Load>({ status: 'loading' });
  const [filters, setFilters] = useState<FilterState>(NO_FILTERS);

  useEffect(() => {
    let cancelled = false;
    loadAll()
      .then((datasets) => !cancelled && setLoad({ status: 'ready', datasets }))
      .catch((error: unknown) => !cancelled && setLoad({ status: 'error', message: error instanceof Error ? error.message : String(error) }));
    return () => {
      cancelled = true;
    };
  }, []);

  const datasets = load.status === 'ready' ? load.datasets : null;
  const config = useMemo(() => {
    if (!datasets || Object.keys(datasets).length === 0) return null;
    return configured.dataset ? configured : autoLayout(datasets);
  }, [datasets]);

  useEffect(() => {
    if (config) document.title = config.title;
  }, [config]);

  if (load.status === 'loading') {
    return (
      <main>
        <p className="state" role="status">Loading data…</p>
      </main>
    );
  }
  if (load.status === 'error') {
    return (
      <main>
        <h1>The data could not be loaded</h1>
        <p className="banner" role="alert">{load.message}</p>
        <p>Run <code>npm run sync-data</code> after fetching the datasets, then reload. See README.md.</p>
      </main>
    );
  }
  if (!config || !datasets) {
    return (
      <main>
        <h1>No data yet</h1>
        <p className="state">
          data/manifest.json lists no datasets. Fetch the datasets through Paradime (see README.md, “Refresh the
          data”), then run the app again.
        </p>
      </main>
    );
  }

  setLocale(config.locale);
  const mainName = config.dataset!;
  const kpis = (config.kpis ?? []).slice(0, 4);
  const charts = config.charts ?? [];
  const table = config.table === undefined ? {} : config.table;
  const used = [...new Set([mainName, ...kpis.map((k) => k.dataset ?? mainName), ...charts.map((c) => c.dataset ?? mainName), ...(table ? [table.dataset ?? mainName] : [])])];
  const unknown = used.filter((name) => !datasets[name]);
  if (unknown.length > 0) {
    return (
      <main>
        <h1>{config.title}</h1>
        <p className="banner" role="alert">
          Not in data/manifest.json: {unknown.join(', ')}. Known datasets: {Object.keys(datasets).join(', ')}.
        </p>
      </main>
    );
  }

  const filtered = Object.fromEntries(used.map((name) => [name, applyFilters(datasets[name]!, filters)]));
  const fetchedTimes = used.map((name) => datasets[name]!.meta.fetched_at).filter((t): t is string => Boolean(t)).sort();
  const truncated = used.filter((name) => datasets[name]!.truncated);
  const tableDataset = table ? datasets[table.dataset ?? mainName]! : null;

  return (
    <main>
      <header>
        <h1>{config.title}</h1>
        {config.summary && <p className="summary">{config.summary}</p>}
        <p className="stamp">
          {fetchedTimes[0] ? `Data as of ${formatDate(fetchedTimes[0], 'datetime')}.` : 'Fetch time not recorded.'} Snapshot
          fetched through Paradime; not live.
        </p>
      </header>

      {truncated.length > 0 && (
        <p className="banner" role="status">
          Incomplete data: {truncated.join(', ')} reached the row limit, so totals and rankings built on{' '}
          {truncated.length === 1 ? 'it' : 'them'} may be wrong. Aggregate further in the SQL and fetch again.
        </p>
      )}

      <div className="layout">
        <Filters config={config} dataset={datasets[mainName]!} filters={filters} onChange={setFilters} />
        <div className="content">
          {kpis.length > 0 && (
            <section className="kpis" aria-label="Key figures">
              {kpis.map((kpi, index) => {
                const name = kpi.dataset ?? mainName;
                return <KpiTile key={index} kpi={kpi} rows={filtered[name]!} truncated={datasets[name]!.truncated} />;
              })}
            </section>
          )}
          <div className="grid">
            {charts.map((chart, index) => {
              const name = chart.dataset ?? mainName;
              return (
                <ChartCard
                  key={index}
                  chart={chart}
                  dataset={datasets[name]!}
                  rows={filtered[name]!}
                  unfiltered={filtersNotApplied(datasets[name]!, filters)}
                  wide={index === 0}
                />
              );
            })}
            {table && tableDataset && (
              <section className="card wide">
                <h2>{table.title ?? 'Rows'}</h2>
                <DataTable dataset={tableDataset} rows={filtered[tableDataset.name]!} table={table} />
              </section>
            )}
          </div>
        </div>
      </div>

      <DataFooter datasets={used.map((name) => datasets[name]!)} />
    </main>
  );
}
