import { useMemo } from 'react';
import type { PlotlyLayout, PlotlyTrace } from 'plotly.js-dist-min';
import { PlotlyChart } from '@/components/charts/PlotlyChart';
import type { CategoryRankingRow } from '@/types/analysis';

interface CategoryBarChartProps {
  rows: CategoryRankingRow[];
  metricLabel: string;
  orientation?: 'h' | 'v';
  variant?: 'bar' | 'donut';
}

const DONUT_COLORS = [
  '#28685D',
  '#2C629C',
  '#4F46A5',
  '#744180',
  '#C25E3A',
  '#C48221',
  '#666F69',
  '#9AA29C',
];

export function CategoryBarChart({
  rows,
  metricLabel,
  orientation = 'h',
  variant = 'bar',
}: CategoryBarChartProps) {
  const traces = useMemo<PlotlyTrace[]>(() => {
    if (variant === 'donut') {
      return [
        {
          type: 'pie',
          labels: rows.map((r) => r.label),
          values: rows.map((r) => Math.max(0, r.metric_value)),
          hole: 0.56,
          marker: { colors: DONUT_COLORS },
          textinfo: 'percent',
          hovertemplate: `<b>%{label}</b><br>${metricLabel}: %{value:,.2f} (%{percent})<extra></extra>`,
        },
      ];
    }

    const ordered = orientation === 'h' ? [...rows].reverse() : rows;
    return [
      {
        type: 'bar',
        orientation,
        x: ordered.map((r) => (orientation === 'h' ? r.metric_value : r.label)),
        y: ordered.map((r) => (orientation === 'h' ? r.label : r.metric_value)),
        marker: {
          color: ordered.map((r) =>
            r.label.startsWith('Other (') ? '#9AA29C' : '#2C629C',
          ),
        },
        hovertemplate:
          orientation === 'h'
            ? `<b>%{y}</b><br>${metricLabel}: %{x:,.2f}<extra></extra>`
            : `<b>%{x}</b><br>${metricLabel}: %{y:,.2f}<extra></extra>`,
      },
    ];
  }, [rows, metricLabel, orientation, variant]);

  const layout = useMemo<PlotlyLayout>(() => {
    if (variant === 'donut') {
      return {
        margin: { l: 16, r: 16, t: 20, b: 20 },
        showlegend: true,
        legend: { orientation: 'h', y: -0.08, x: 0 },
      };
    }

    const longestLabel = Math.max(8, ...rows.map((r) => Math.min(24, r.label.length)));
    return {
      margin:
        orientation === 'h'
          ? { l: Math.min(180, longestLabel * 7 + 20), r: 24, t: 16, b: 44 }
          : { l: 64, r: 24, t: 16, b: 64 },
      xaxis:
        orientation === 'h'
          ? { title: { text: metricLabel }, gridcolor: '#E9E5DC', zerolinecolor: '#D8D2C5' }
          : { type: 'category', tickangle: rows.length > 6 ? -30 : 0 },
      yaxis:
        orientation === 'h'
          ? { type: 'category', automargin: true }
          : { title: { text: metricLabel }, gridcolor: '#E9E5DC', zerolinecolor: '#D8D2C5' },
      bargap: 0.28,
    };
  }, [rows, metricLabel, orientation, variant]);

  const height = variant === 'donut' ? 320 : Math.max(280, rows.length * 34 + 60);
  return (
    <PlotlyChart
      data={traces}
      layout={layout}
      height={Math.min(520, height)}
      ariaLabel={`Category chart for ${metricLabel}`}
    />
  );
}
