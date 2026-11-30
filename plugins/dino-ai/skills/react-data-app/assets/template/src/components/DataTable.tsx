import { useMemo, useState } from 'react';
import { dateStyleFor, formatDate, formatNumber } from '../lib/format';
import type { Cell, Dataset, Row, TableConfig } from '../lib/types';

interface Props {
  dataset: Dataset;
  rows: Row[];
  table: TableConfig;
}

function compare(a: Cell, b: Cell): number {
  if (a === b) return 0;
  if (a === null || a === undefined) return 1; // blanks last
  if (b === null || b === undefined) return -1;
  if (typeof a === 'number' && typeof b === 'number') return a - b;
  return String(a).localeCompare(String(b), undefined, { numeric: true });
}

/** A sortable, paged table of the filtered rows. Numbers are right-aligned and formatted. */
export function DataTable({ dataset, rows, table }: Props) {
  const columns = dataset.meta.columns.filter((c) => !table.columns || table.columns.includes(c.name));
  const pageSize = table.pageSize ?? 25;
  const [sort, setSort] = useState<{ column: string; descending: boolean } | null>(null);
  const [page, setPage] = useState(0);

  const sorted = useMemo(() => {
    if (!sort) return rows;
    const direction = sort.descending ? -1 : 1;
    return [...rows].sort((a, b) => direction * compare(a[sort.column] ?? null, b[sort.column] ?? null));
  }, [rows, sort]);

  const pages = Math.max(1, Math.ceil(sorted.length / pageSize));
  const current = Math.min(page, pages - 1);
  const visible = sorted.slice(current * pageSize, (current + 1) * pageSize);
  const dateStyles = Object.fromEntries(
    columns.filter((c) => c.type === 'date' || c.type === 'datetime').map((c) => [c.name, dateStyleFor(rows.map((row) => row[c.name]))]),
  );

  const show = (value: Cell | undefined, column: (typeof columns)[number]): string => {
    if (value === null || value === undefined) return '–';
    if (column.type === 'integer' || column.type === 'number') return formatNumber(value, table.formats?.[column.name] ?? column.type);
    if (column.type === 'date' || column.type === 'datetime') return formatDate(value, dateStyles[column.name] ?? 'day');
    if (column.type === 'boolean') return value ? 'Yes' : 'No';
    return String(value);
  };

  if (rows.length === 0) {
    return <p className="state">{dataset.rows.length === 0 ? 'The query returned no rows.' : 'No rows match these filters.'}</p>;
  }
  return (
    <>
      <div className="table-scroll" tabIndex={0}>
        <table>
          <thead>
            <tr>
              {columns.map((column) => {
                const numeric = column.type === 'integer' || column.type === 'number';
                const active = sort?.column === column.name;
                return (
                  <th key={column.name} scope="col" className={numeric ? 'num' : undefined} aria-sort={active ? (sort.descending ? 'descending' : 'ascending') : 'none'}>
                    <button
                      type="button"
                      onClick={() => {
                        setSort(active ? { column: column.name, descending: !sort.descending } : { column: column.name, descending: numeric });
                        setPage(0);
                      }}
                    >
                      {column.name}
                      <span aria-hidden="true">{active ? (sort.descending ? ' ▼' : ' ▲') : ''}</span>
                    </button>
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody>
            {visible.map((row, index) => (
              <tr key={current * pageSize + index}>
                {columns.map((column) => (
                  <td key={column.name} className={column.type === 'integer' || column.type === 'number' ? 'num' : undefined}>
                    {show(row[column.name], column)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="pager">
        <span>
          Rows {current * pageSize + 1} to {Math.min(sorted.length, (current + 1) * pageSize)} of {sorted.length}
        </span>
        {pages > 1 && (
          <span>
            <button type="button" className="button" disabled={current === 0} onClick={() => setPage(current - 1)}>
              Previous
            </button>{' '}
            <button type="button" className="button" disabled={current >= pages - 1} onClick={() => setPage(current + 1)}>
              Next
            </button>
          </span>
        )}
      </div>
    </>
  );
}
