import { CartesianGrid, Legend, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis } from 'recharts';
import { seriesOrder } from '../lib/aggregate';
import { formatAxis, formatNumber } from '../lib/format';
import { seriesColours } from '../lib/palette';
import type { ChartConfig, Dataset, Row } from '../lib/types';

interface Point {
  x: number;
  y: number;
  label: string;
}

/** One point per row. Both axes are titled, because a scatter cannot be read without them. */
export function ScatterChartView({ chart, dataset, rows }: { chart: ChartConfig; dataset: Dataset; rows: Row[] }) {
  const groups = new Map<string, Point[]>();
  for (const row of rows) {
    const x = row[chart.x];
    const y = row[chart.y];
    if (typeof x !== 'number' || typeof y !== 'number') continue;
    const name = chart.series ? String(row[chart.series] ?? '(blank)') : '';
    const label = chart.label ? String(row[chart.label] ?? '') : '';
    if (!groups.has(name)) groups.set(name, []);
    groups.get(name)!.push({ x, y, label });
  }
  const names = [...groups.keys()];
  const colours = seriesColours(seriesOrder(dataset.rows, chart.series, names));
  const xFormat = chart.xFormat;
  const xTitle = chart.xLabel ?? chart.x;
  const yTitle = chart.yLabel ?? chart.y;

  return (
    <ResponsiveContainer width="100%" height={320}>
      <ScatterChart margin={{ top: 8, right: 16, bottom: 20, left: 8 }}>
        <CartesianGrid />
        <XAxis type="number" dataKey="x" name={xTitle} tickFormatter={(value) => formatAxis(value, xFormat)} tickLine={false} domain={['auto', 'auto']} label={{ value: xTitle, position: 'insideBottom', offset: -12 }} />
        <YAxis type="number" dataKey="y" name={yTitle} tickFormatter={(value) => formatAxis(value, chart.format)} tickLine={false} axisLine={false} width={56} domain={['auto', 'auto']} label={{ value: yTitle, angle: -90, position: 'insideLeft', offset: 4 }} />
        <Tooltip
          cursor={{ strokeDasharray: '3 3' }}
          content={({ active, payload }) => {
            const point = active && payload && payload[0] ? (payload[0].payload as Point) : null;
            if (!point) return null;
            return (
              <div className="tooltip">
                {point.label && <p className="tooltip-title">{point.label}</p>}
                <p className="tooltip-row">
                  <span>{xTitle}</span>
                  <strong>{formatNumber(point.x, xFormat)}</strong>
                </p>
                <p className="tooltip-row">
                  <span>{yTitle}</span>
                  <strong>{formatNumber(point.y, chart.format)}</strong>
                </p>
              </div>
            );
          }}
        />
        {names.length > 1 && <Legend verticalAlign="top" align="left" iconType="circle" iconSize={9} height={30} itemSorter={null} />}
        {names.map((name) => (
          <Scatter key={name} name={name} data={groups.get(name)} fill={colours[name]} fillOpacity={0.7} isAnimationActive={false} />
        ))}
      </ScatterChart>
    </ResponsiveContainer>
  );
}
