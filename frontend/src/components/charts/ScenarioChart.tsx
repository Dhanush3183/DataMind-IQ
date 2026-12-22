import { useMemo } from 'react';
import type { PlotlyLayout, PlotlyTrace } from 'plotly.js-dist-min';
import { PlotlyChart } from '@/components/charts/PlotlyChart';
import type { ScenarioSeries } from '@/types/forecast';

interface ScenarioChartProps {
  timestamps: string[];
  scenarios: ScenarioSeries[];
}

const SCENARIO_COLORS: Record<ScenarioSeries['name'], { color: string; dash?: string }> = {
  baseline: { color: '#26332F' },
  optimistic: { color: '#2A7456', dash: 'dot' },
  conservative: { color: '#C48221', dash: 'dot' },
  custom: { color: '#4F46A5', dash: 'dash' },
};

export function ScenarioChart({ timestamps, scenarios }: ScenarioChartProps) {
  const traces = useMemo<PlotlyTrace[]>(
    () =>
      scenarios.map((s) => ({
        type: 'scatter',
        mode: 'lines+markers',
        name: s.label,
        x: timestamps,
        y: s.values,
        line: {
          color: SCENARIO_COLORS[s.name].color,
          width: s.name === 'custom' || s.name === 'baseline' ? 2.5 : 1.75,
          dash: SCENARIO_COLORS[s.name].dash,
        },
        marker: { size: 5 },
      })),
    [timestamps, scenarios],
  );

  const layout = useMemo<PlotlyLayout>(
    () => ({
      hovermode: 'x unified',
      xaxis: { type: 'category', tickangle: timestamps.length > 12 ? -35 : 0 },
      yaxis: { title: { text: 'Projected Value' }, gridcolor: '#E9E5DC' },
      legend: { orientation: 'h', y: 1.15, x: 0 },
      margin: { l: 64, r: 24, t: 36, b: timestamps.length > 12 ? 68 : 44 },
    }),
    [timestamps.length],
  );

  return <PlotlyChart data={traces} layout={layout} height={340} ariaLabel="What-if scenario comparison chart" />;
}
