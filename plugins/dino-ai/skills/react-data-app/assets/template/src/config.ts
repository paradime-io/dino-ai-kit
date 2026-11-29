import type { AppConfig } from './lib/types';

// What the app shows. Edit this object; the components read it.
//
// With `dataset: null` the app lays itself out from the first dataset in the
// manifest, which is enough to check that the data loads and the build works.
// Replace it with the real layout before handing the app over: a title that
// states the finding, the unit and time range in every subtitle, a format on
// every measure. Example:
//
//   export const app: AppConfig = {
//     title: 'Revenue grew 18% over the last 12 months, led by EMEA',
//     summary: 'Net revenue reached $4.2M in the 12 months to October 2026.',
//     dataset: 'revenue_by_month_region',
//     dateColumn: 'month',
//     filters: ['region'],
//     kpis: [
//       { label: 'Net revenue (USD)', column: 'revenue', agg: 'sum', format: 'currency:USD' },
//       { label: 'Revenue per order (USD)', numerator: 'revenue', denominator: 'orders', format: 'currency:USD' },
//     ],
//     charts: [
//       { type: 'line', title: 'EMEA has closed most of the gap to the Americas',
//         subtitle: 'Net revenue, USD per month, January 2025 to October 2026',
//         x: 'month', y: 'revenue', series: 'region', format: 'currency:USD' },
//       { type: 'hbar', dataset: 'top_customers', title: 'Two customers bring in a third of top-10 revenue',
//         subtitle: 'Net revenue, USD, top 10 customers', x: 'customer', y: 'revenue', format: 'currency:USD' },
//     ],
//     table: { formats: { revenue: 'currency:USD' } },
//   };
export const app: AppConfig = {
  title: 'Replace with the main finding',
  dataset: null,
};
