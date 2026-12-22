import { useMemo } from 'react';
import type { PlotlyLayout, PlotlyTrace } from 'plotly.js-dist-min';
import { PlotlyChart } from '@/components/charts/PlotlyChart';

interface CorrelationHeatmapProps {
  columns: string[];
  matrix: (number | null)[][];
  sampleCounts: number[][];
}

export function CorrelationHeatmap({
  columns,
  matrix,
  sampleCounts,
}: CorrelationHeatmapProps) {
  const traces = useMemo<PlotlyTrace[]>(() => {
    const textLabels = matrix.map((row) =>
      row.map((val) => (val === null ? '—' : val.toFixed(2))),
    );
    const hoverText = matrix.map((row, i) =>
      row.map((val, j) => {
        const n = sampleCounts[i]?.[j] ?? 0;
        const rText = val === null ? 'Insufficient pairs' : val.toFixed(4);
        return `${columns[i]} vs ${columns[j]}<br>r = ${rText}<br>Paired obs: ${n}`;
      }),
    );

    return [
      {
        type: 'heatmap',
        x: columns,
        y: columns,
        z: matrix,
        zmin: -1,
        zmax: 1,
        zmid: 0,
        colorscale: [
          [0, '#b91c1c'],
          [0.25, '#f87171'],
          [0.5, '#f8fafc'],
          [0.75, '#60a5fa'],
          [1, '#1d4ed8'],
        ],
        text: textLabels,
        texttemplate: '%{text}',
        textfont: { size: columns.length > 8 ? 10 : 12 },
        hovertext: hoverText,
        hovertemplate: '%{hovertext}<extra></extra>',
        showscale: true,
        colorbar: {
          title: { text: 'r' },
          thickness: 14,
          len: 0.85,
        },
      },
    ];
  }, [columns, matrix, sampleCounts]);

  const layout = useMemo<PlotlyLayout>(
    () => ({
      margin: { l: 110, r: 40, t: 24, b: 96 },
      xaxis: { tickangle: -30, side: 'bottom', automargin: true },
      yaxis: { autorange: 'reversed', automargin: true },
    }),
    [],
  );

  const height = Math.max(320, Math.min(560, columns.length * 48 + 140));
  return (
    <PlotlyChart
      data={traces}
      layout={layout}
      height={height}
      ariaLabel="Numerical correlation heatmap"
    />
  );
}
