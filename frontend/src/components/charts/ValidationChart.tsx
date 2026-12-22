import { useMemo } from 'react';
import type { PlotlyLayout, PlotlyTrace } from 'plotly.js-dist-min';
import { PlotlyChart } from '@/components/charts/PlotlyChart';
import type { ValidationFoldPoint } from '@/types/forecast';

interface ValidationChartProps {
  points: ValidationFoldPoint[];
}

export function ValidationChart({ points }: ValidationChartProps) {
  const traces = useMemo<PlotlyTrace[]>(
    () => [
      {
        type: 'scatter',
        mode: 'lines+markers',
        name: 'Actual',
        x: points.map((p) => p.timestamp),
        y: points.map((p) => p.actual),
        line: { color: '#0f172a', width: 2 },
        marker: { size: 5, color: '#0f172a' },
      },
      {
        type: 'scatter',
        mode: 'lines+markers',
        name: 'Backtest Prediction',
        x: points.map((p) => p.timestamp),
        y: points.map((p) => p.predicted),
        line: { color: '#2563eb', width: 2, dash: 'dash' },
        marker: { size: 5, color: '#2563eb' },
      },
    ],
    [points],
  );

  const layout = useMemo<PlotlyLayout>(
    () => ({
      hovermode: 'x unified',
      xaxis: { type: 'category', tickangle: points.length > 14 ? -35 : 0 },
      yaxis: { title: { text: 'Value' }, gridcolor: '#e2e8f0' },
      legend: { orientation: 'h', y: 1.12, x: 0 },
      margin: { l: 60, r: 20, t: 32, b: points.length > 14 ? 70 : 44 },
    }),
    [points.length],
  );

  return <PlotlyChart data={traces} layout={layout} height={300} ariaLabel="Validation actual vs predicted chart" />;
}
