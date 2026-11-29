import { kpiValue } from '../lib/aggregate';
import { formatNumber } from '../lib/format';
import type { KpiConfig, Row } from '../lib/types';

export function KpiTile({ kpi, rows, truncated }: { kpi: KpiConfig; rows: Row[]; truncated: boolean }) {
  const value = kpiValue(rows, kpi);
  return (
    <div className="kpi">
      <p className="kpi-label">{kpi.label}</p>
      <p className="kpi-value">{value === null ? 'No data' : formatNumber(value, kpi.format)}</p>
      {kpi.note && <p className="kpi-note">{kpi.note}</p>}
      {truncated && <p className="kpi-note">Based on a truncated result.</p>}
    </div>
  );
}
