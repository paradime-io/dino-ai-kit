import { distinctValues } from '../lib/aggregate';
import { dateStyleFor, formatDate } from '../lib/format';
import type { AppConfig, Dataset, FilterState } from '../lib/types';

interface Props {
  config: AppConfig;
  dataset: Dataset;
  filters: FilterState;
  onChange: (next: FilterState) => void;
}

function label(column: string): string {
  const text = column.replace(/_/g, ' ');
  return text.charAt(0).toUpperCase() + text.slice(1);
}

/** The period range and one checkbox group per filter column. They filter rows already loaded; nothing is queried. */
export function Filters({ config, dataset, filters, onChange }: Props) {
  const dateColumn = config.dateColumn ?? null;
  const periods = dateColumn ? distinctValues(dataset.rows, dateColumn).map((v) => v.slice(0, 10)) : [];
  const uniquePeriods = [...new Set(periods)];
  const style = dateStyleFor(uniquePeriods);
  const columns = (config.filters ?? []).filter((column) => dataset.meta.columns.some((c) => c.name === column));
  const active = filters.period !== null || Object.values(filters.values).some((chosen) => chosen.length > 0);

  if (uniquePeriods.length < 2 && columns.length === 0) return null;

  const from = filters.period?.from ?? uniquePeriods[0] ?? '';
  const to = filters.period?.to ?? uniquePeriods[uniquePeriods.length - 1] ?? '';
  const setPeriod = (nextFrom: string, nextTo: string) => {
    if (!dateColumn) return;
    const [low, high] = nextFrom <= nextTo ? [nextFrom, nextTo] : [nextTo, nextFrom];
    const all = low === uniquePeriods[0] && high === uniquePeriods[uniquePeriods.length - 1];
    onChange({ ...filters, period: all ? null : { column: dateColumn, from: low, to: high } });
  };
  const toggle = (column: string, value: string) => {
    const chosen = filters.values[column] ?? [];
    const next = chosen.includes(value) ? chosen.filter((v) => v !== value) : [...chosen, value];
    onChange({ ...filters, values: { ...filters.values, [column]: next } });
  };

  return (
    <form className="filters" aria-label="Filters" onSubmit={(event) => event.preventDefault()}>
      {dateColumn && uniquePeriods.length > 1 && (
        <fieldset>
          <legend>Period</legend>
          <div className="period">
            <label>
              <span>From</span>
              <select value={from} onChange={(event) => setPeriod(event.target.value, to)}>
                {uniquePeriods.map((period) => (
                  <option key={period} value={period}>
                    {formatDate(period, style === 'datetime' ? 'day' : style)}
                  </option>
                ))}
              </select>
            </label>
            <label>
              <span>To</span>
              <select value={to} onChange={(event) => setPeriod(from, event.target.value)}>
                {uniquePeriods.map((period) => (
                  <option key={period} value={period}>
                    {formatDate(period, style === 'datetime' ? 'day' : style)}
                  </option>
                ))}
              </select>
            </label>
          </div>
        </fieldset>
      )}
      {columns.map((column) => {
        const chosen = filters.values[column] ?? [];
        return (
          <fieldset key={column}>
            <legend>
              {label(column)} <span className="hint">{chosen.length === 0 ? 'all' : `${chosen.length} selected`}</span>
            </legend>
            <div className="options">
              {distinctValues(dataset.rows, column).map((value) => (
                <label key={value} className="option">
                  <input type="checkbox" checked={chosen.includes(value)} onChange={() => toggle(column, value)} />
                  <span>{value}</span>
                </label>
              ))}
            </div>
          </fieldset>
        );
      })}
      <button type="button" className="button" disabled={!active} onClick={() => onChange({ period: null, values: {} })}>
        Clear filters
      </button>
    </form>
  );
}
