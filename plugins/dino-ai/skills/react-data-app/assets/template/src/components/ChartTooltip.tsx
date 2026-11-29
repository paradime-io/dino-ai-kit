interface Entry {
  name?: string | number;
  value?: unknown;
  color?: string;
}

interface Props {
  active?: boolean;
  label?: unknown;
  payload?: readonly Entry[];
  formatLabel: (label: unknown) => string;
  formatValue: (value: unknown) => string;
}

/** Tooltip drawn with the app's own styles so it follows the light and dark themes. */
export function ChartTooltip({ active, label, payload, formatLabel, formatValue }: Props) {
  if (!active || !payload || payload.length === 0) return null;
  return (
    <div className="tooltip">
      <p className="tooltip-title">{formatLabel(label)}</p>
      {payload.map((entry, index) => (
        <p key={index} className="tooltip-row">
          <span className="swatch" style={{ background: entry.color }} />
          <span>{String(entry.name ?? '')}</span>
          <strong>{formatValue(entry.value)}</strong>
        </p>
      ))}
    </div>
  );
}
