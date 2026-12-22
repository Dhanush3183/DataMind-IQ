import { useMemo } from 'react';
import type { PlotlyLayout, PlotlyTrace } from 'plotly.js-dist-min';
import { PlotlyChart } from '@/components/charts/PlotlyChart';
import type { HistogramBin } from '@/types/analysis';

interface DistributionChartProps {
  bins: HistogramBin[];
  columnName: string;
}

export function DistributionChart({ bins, columnName }: DistributionChartProps) {
  const traces = useMemo<PlotlyTrace[]>(
    () => [
      {
        type: 'bar',
        x: bins.map((b) => b.label),
        y: bins.map((b) => b.count),
        marker: { color: '#3b82f6' },
        hovertemplate: `<b>${columnName}</b><br>Range: %{x}<br>Count: %{y}<extra></extra>`,
      },
    ],
    [bins, columnName],
  );

  const layout = useMemo<PlotlyLayout>(
    () => ({
      margin: { l: 48, r: 16, t: 12, b: 72 },
      xaxis: { tickangle: -30, type: 'category' },
      yaxis: { title: { text: 'Frequency' }, gridcolor: '#e2e8f0' },
      bargap: 0.08,
    }),
    [],
  );

  return (
    <PlotlyChart
      data={traces}
      layout={layout}
      height={260}
      ariaLabel={`Distribution histogram for ${columnName}`}
    />
  );
}
