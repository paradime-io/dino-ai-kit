import { Bar, BarChart, CartesianGrid, LabelList, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { normalize, pivot, seriesOrder } from '../lib/aggregate';
import { columnType } from '../lib/data';
import { dateStyleFor, formatAxis, formatDate, formatNumber } from '../lib/format';
import { PALETTE, seriesColours } from '../lib/palette';
import type { ChartConfig, Dataset, Row } from '../lib/types';
import { ChartTooltip } from './ChartTooltip';

/**
 * Vertical bars (`bar`: short time series, histograms binned in SQL, stacked
 * shares) and horizontal bars (`hbar`: rankings). A single series carries its
 * values on the bars; several series are stacked and get a legend.
 */
export function BarChartView({ chart, dataset, rows }: { chart: ChartConfig; dataset: Dataset; rows: Row[] }) {
  const horizontal = chart.type === 'hbar';
  const type = columnType(dataset, chart.x);
  const temporal = type === 'date' || type === 'datetime';
  const ordered = temporal || type === 'integer' || type === 'number';
  let data = pivot(rows, chart.x, chart.y, chart.series, ordered && !horizontal);
  const single = !chart.series;
  const format = chart.stack === 'normalize' ? 'percent' : chart.format;

  if (horizontal && single) {
    const key = data.series[0]!;
    const sorted = [...data.points].sort((a, b) => Number(b[key] ?? 0) - Number(a[key] ?? 0));
    data = { ...data, points: sorted.slice(0, chart.top ?? 15) };
  }
  if (chart.stack === 'normalize') data = normalize(data);

  const colours = seriesColours(seriesOrder(dataset.rows, chart.series, data.series));
  const style = dateStyleFor(data.points.map((point) => point.x));
  const formatX = (value: unknown) => (temporal ? formatDate(value, style) : String(value ?? ''));
  const showValues = single && data.points.length <= 15;
  const longestValue = showValues
    ? Math.max(0, ...data.points.map((point) => formatNumber(point[data.series[0]!], format).length))
    : 0;
  const longestCategory = Math.max(0, ...data.points.map((point) => formatX(point.x).length));
  const tooltip = (
    <Tooltip
      content={<ChartTooltip formatLabel={formatX} formatValue={(value) => formatNumber(value, format)} />}
      cursor={{ fillOpacity: 0.08 }}
    />
  );
  const bars = data.series.map((name) => (
    <Bar
      key={name}
      dataKey={name}
      name={chart.series ? name : (chart.yLabel ?? name)}
      fill={single ? PALETTE[0] : colours[name]}
      stackId={single ? undefined : 'stack'}
      maxBarSize={44}
      isAnimationActive={false}
    >
      {showValues && (
        <LabelList
          dataKey={name}
          position={horizontal ? 'right' : 'top'}
          formatter={(value: unknown) => formatNumber(value, format)}
          className="bar-label"
        />
      )}
    </Bar>
  ));

  if (horizontal) {
    return (
      <ResponsiveContainer width="100%" height={Math.max(140, data.points.length * 30 + 40)}>
        <BarChart data={data.points} layout="vertical" margin={{ top: 4, right: 12 + longestValue * 7, bottom: 0, left: 0 }}>
          <XAxis type="number" hide={showValues} tickFormatter={(value) => formatAxis(value, format)} tickLine={false} axisLine={false} />
          <YAxis
            type="category"
            dataKey="x"
            width={Math.min(220, 16 + longestCategory * 6.5)}
            tickFormatter={(value) => {
              const text = formatX(value);
              return text.length > 30 ? `${text.slice(0, 29)}…` : text;
            }}
            tickLine={false}
            interval={0}
          />
          {tooltip}
          {!single && <Legend verticalAlign="top" align="left" iconType="circle" iconSize={9} height={30} itemSorter={null} />}
          {bars}
        </BarChart>
      </ResponsiveContainer>
    );
  }
  return (
    <ResponsiveContainer width="100%" height={300}>
      <BarChart data={data.points} margin={{ top: showValues ? 20 : 8, right: 8, bottom: chart.xLabel ? 16 : 0, left: 0 }}>
        <CartesianGrid vertical={false} />
        <XAxis dataKey="x" tickFormatter={formatX} tickLine={false} minTickGap={16} label={chart.xLabel ? { value: chart.xLabel, position: 'insideBottom', offset: -10 } : undefined} />
        <YAxis
          hide={showValues}
          tickFormatter={(value) => formatAxis(value, format)}
          tickLine={false}
          axisLine={false}
          width={56}
          tickCount={5}
          domain={chart.stack === 'normalize' ? [0, 1] : undefined}
        />
        {tooltip}
        {!single && <Legend verticalAlign="top" align="left" iconType="circle" iconSize={9} height={30} itemSorter={null} />}
        {bars}
      </BarChart>
    </ResponsiveContainer>
  );
}
