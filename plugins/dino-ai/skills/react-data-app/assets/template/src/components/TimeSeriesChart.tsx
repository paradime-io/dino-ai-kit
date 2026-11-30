import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { pivot, seriesOrder } from '../lib/aggregate';
import { columnType } from '../lib/data';
import { dateStyleFor, formatAxis, formatDate, formatNumber } from '../lib/format';
import { seriesColours } from '../lib/palette';
import type { ChartConfig, Dataset, Row } from '../lib/types';
import { ChartTooltip } from './ChartTooltip';

/** One line per series over an ordered x. Lines are named at their right-hand end, so there is no legend. */
export function TimeSeriesChart({ chart, dataset, rows }: { chart: ChartConfig; dataset: Dataset; rows: Row[] }) {
  const type = columnType(dataset, chart.x);
  const temporal = type === 'date' || type === 'datetime';
  const data = pivot(rows, chart.x, chart.y, chart.series, true);
  const colours = seriesColours(seriesOrder(dataset.rows, chart.series, data.series));
  const style = dateStyleFor(data.points.map((point) => point.x));
  const formatX = (value: unknown) => (temporal ? formatDate(value, style) : String(value ?? ''));
  const labelled = Boolean(chart.series);
  const longest = Math.max(0, ...data.series.map((name) => name.length));
  const lastIndex = data.points.length - 1;

  return (
    <ResponsiveContainer width="100%" height={300}>
      <LineChart data={data.points} margin={{ top: 8, right: labelled ? 16 + longest * 7 : 16, bottom: 0, left: 0 }}>
        <CartesianGrid vertical={false} />
        <XAxis dataKey="x" tickFormatter={formatX} tickLine={false} minTickGap={24} label={chart.xLabel ? { value: chart.xLabel, position: 'insideBottom', offset: -2 } : undefined} />
        <YAxis tickFormatter={(value) => formatAxis(value, chart.format)} tickLine={false} axisLine={false} width={56} tickCount={5} />
        <Tooltip
          content={<ChartTooltip formatLabel={formatX} formatValue={(value) => formatNumber(value, chart.format)} />}
          cursor={{ strokeDasharray: '3 3' }}
        />
        {data.series.map((name) => (
          <Line
            key={name}
            type="linear"
            dataKey={name}
            name={chart.series ? name : (chart.yLabel ?? name)}
            stroke={colours[name]}
            strokeWidth={2}
            dot={data.points.length <= 24 ? { r: 2.5, fill: colours[name] } : false}
            activeDot={{ r: 4 }}
            isAnimationActive={false}
            label={
              labelled
                ? (props: { x?: number | string; y?: number | string; index?: number }) =>
                    props.index === lastIndex ? (
                      <text x={Number(props.x) + 8} y={Number(props.y)} dy={4} className="end-label">
                        {name}
                      </text>
                    ) : (
                      <g />
                    )
                : false
            }
          />
        ))}
      </LineChart>
    </ResponsiveContainer>
  );
}
