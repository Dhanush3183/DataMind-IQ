import { useMemo } from 'react';
import type { PlotlyLayout, PlotlyTrace } from 'plotly.js-dist-min';
import { PlotlyChart } from '@/components/charts/PlotlyChart';
import type { CopilotVisualization } from '@/types/copilot';

interface CopilotChartProps {
  visualization: CopilotVisualization;
}

const PALETTE = ['#1d4ed8', '#0f766e', '#d97706', '#6d28d9', '#be123c', '#0369a1'];

export function CopilotChart({ visualization }: CopilotChartProps) {
  const { traces, layout } = useMemo(() => {
    const baseLayout: PlotlyLayout = {
      margin: { l: 56, r: 24, t: 24, b: 48 },
      hovermode: 'closest',
      legend: { orientation: 'h', y: -0.22 },
      xaxis: {
        title: visualization.x_label ? { text: visualization.x_label, font: { size: 11 } } : undefined,
        gridcolor: '#f1f5f9',
        automargin: true,
      },
      yaxis: {
        title: visualization.y_label ? { text: visualization.y_label, font: { size: 11 } } : undefined,
        gridcolor: '#f1f5f9',
        automargin: true,
      },
    };

    if (visualization.chart_type === 'heatmap' && visualization.heatmap) {
      const hm = visualization.heatmap;
      const trace: PlotlyTrace = {
        type: 'heatmap',
        x: hm.x_labels,
        y: hm.y_labels,
        z: hm.z,
        zmin: -1,
        zmax: 1,
        colorscale: [
          [0, '#be123c'],
          [0.5, '#f8fafc'],
          [1, '#1d4ed8'],
        ],
        hovertemplate: '%{x} × %{y}<br>r = %{z:.3f}<extra></extra>',
      };
      return {
        traces: [trace],
        layout: {
          ...baseLayout,
          margin: { l: 96, r: 24, t: 20, b: 84 },
        },
      };
    }

    if (visualization.chart_type === 'donut' && visualization.series[0]) {
      const s = visualization.series[0];
      const trace: PlotlyTrace = {
        type: 'pie',
        labels: s.x.map((item) => String(item ?? 'Unknown')),
        values: s.y.map((item) => Number(item ?? 0)),
        hole: 0.52,
        textinfo: 'percent',
        hovertemplate: '%{label}: %{value:,.2f} (%{percent})<extra></extra>',
        marker: { colors: PALETTE },
      };
      return {
        traces: [trace],
        layout: {
          ...baseLayout,
          margin: { l: 24, r: 24, t: 20, b: 36 },
          xaxis: undefined,
          yaxis: undefined,
        },
      };
    }

    const builtTraces: PlotlyTrace[] = visualization.series.map((s, idx) => {
      const color = PALETTE[idx % PALETTE.length];
      if (visualization.chart_type === 'bar') {
        return {
          type: 'bar',
          name: s.name,
          x: s.x,
          y: s.y,
          marker: { color },
          hovertemplate: '%{x}: %{y:,.2f}<extra>' + s.name + '</extra>',
        };
      }
      if (visualization.chart_type === 'scatter') {
        return {
          type: 'scatter',
          mode: 'markers',
          name: s.name,
          x: s.x,
          y: s.y,
          marker: { color, size: 9, opacity: 0.85 },
          hovertemplate: '%{x}: %{y:,.2f}<extra>' + s.name + '</extra>',
        };
      }
      return {
        type: 'scatter',
        mode: s.mode ?? 'lines+markers',
        name: s.name,
        x: s.x,
        y: s.y,
        fill: visualization.chart_type === 'area' ? 'tozeroy' : undefined,
        line: {
          color,
          width: 2.2,
          dash: s.dashed ? 'dash' : 'solid',
        },
        marker: { color, size: 5 },
        hovertemplate: '%{x}: %{y:,.2f}<extra>' + s.name + '</extra>',
      };
    });

    return { traces: builtTraces, layout: baseLayout };
  }, [visualization]);

  return (
    <div className="mt-3 rounded-xl border border-slate-200 bg-slate-50/50 p-3.5">
      <div className="mb-2">
        <p className="text-xs font-semibold text-slate-800">{visualization.title}</p>
        {visualization.subtitle && (
          <p className="text-[11px] text-slate-500">{visualization.subtitle}</p>
        )}
      </div>
      <div className="rounded-lg border border-slate-100 bg-white p-2">
        <PlotlyChart
          data={traces}
          layout={layout}
          height={290}
          ariaLabel={visualization.title}
        />
      </div>
    </div>
  );
}
