import { useMemo } from 'react';
import type { PlotlyLayout, PlotlyTrace } from 'plotly.js-dist-min';
import { PlotlyChart } from '@/components/charts/PlotlyChart';
import type { ColumnAnomalyResult } from '@/types/analysis';

interface AnomalyChartProps {
  result: ColumnAnomalyResult;
}

export function AnomalyChart({ result }: AnomalyChartProps) {
  const traces = useMemo<PlotlyTrace[]>(() => {
    const list: PlotlyTrace[] = [
      {
        type: 'box',
        name: result.column,
        y: result.sampled_values,
        boxpoints: 'outliers',
        jitter: 0.35,
        pointpos: -1.6,
        marker: { color: '#2563eb', size: 5, opacity: 0.7 },
        line: { color: '#1e3a8a', width: 2 },
        fillcolor: '#dbeafe',
        hovertemplate: `${result.column}: %{y:,.2f}<extra></extra>`,
      },
    ];

    const outliers = [...result.outlier_values_high, ...result.outlier_values_low];
    if (outliers.length > 0) {
      list.push({
        type: 'scatter',
        mode: 'markers',
        name: 'Flagged outliers',
        x: outliers.map(() => result.column),
        y: outliers,
        marker: { color: '#e11d48', size: 8, symbol: 'diamond', opacity: 0.9 },
        hovertemplate: `Outlier (${result.method.toUpperCase()}): %{y:,.2f}<extra></extra>`,
      });
    }

    return list;
  }, [result]);

  const layout = useMemo<PlotlyLayout>(() => {
    const shapes: Record<string, unknown>[] = [];
    if (result.upper_bound !== null) {
      shapes.push({
        type: 'line',
        xref: 'paper',
        x0: 0,
        x1: 1,
        y0: result.upper_bound,
        y1: result.upper_bound,
        line: { color: '#e11d48', width: 1.5, dash: 'dash' },
      });
    }
    if (result.lower_bound !== null) {
      shapes.push({
        type: 'line',
        xref: 'paper',
        x0: 0,
        x1: 1,
        y0: result.lower_bound,
        y1: result.lower_bound,
        line: { color: '#f59e0b', width: 1.5, dash: 'dash' },
      });
    }

    return {
      margin: { l: 64, r: 24, t: 28, b: 44 },
      yaxis: {
        title: { text: result.column },
        gridcolor: '#e2e8f0',
        zerolinecolor: '#cbd5e1',
      },
      shapes,
      legend: { orientation: 'h', y: 1.12, x: 0 },
    };
  }, [result.column, result.lower_bound, result.upper_bound]);

  return (
    <PlotlyChart
      data={traces}
      layout={layout}
      height={340}
      ariaLabel={`Outlier distribution chart for ${result.column}`}
    />
  );
}
