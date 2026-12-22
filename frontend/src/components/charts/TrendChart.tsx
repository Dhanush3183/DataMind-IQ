import { useMemo } from 'react';
import type { PlotlyLayout, PlotlyTrace } from 'plotly.js-dist-min';
import { PlotlyChart } from '@/components/charts/PlotlyChart';
import type { TrendPoint } from '@/types/analysis';

interface TrendChartProps {
  data: TrendPoint[];
  metricLabel: string;
}

export function TrendChart({ data, metricLabel }: TrendChartProps) {
  const traces = useMemo<PlotlyTrace[]>(() => {
    const x = data.map((p) => p.period);
    const y = data.map((p) => (p.is_missing_period ? null : p.value));
    const counts = data.map((p) => p.count);

    const anomalyPoints = data.filter((p) => p.is_anomaly && p.value !== null);

    const list: PlotlyTrace[] = [
      {
        type: 'scatter',
        mode: 'lines+markers',
        name: metricLabel,
        x,
        y,
        connectgaps: false,
        customdata: counts,
        line: { color: '#2C629C', width: 2.5 },
        marker: {
          size: data.map((p) => (p.is_partial_period ? 8 : 6)),
          color: data.map((p) => (p.is_partial_period ? '#C48221' : '#2C629C')),
          line: { color: '#FFFFFF', width: 1.5 },
        },
        hovertemplate:
          '<b>%{x}</b><br>' +
          `${metricLabel}: %{y:,.2f}<br>` +
          'Records: %{customdata}<extra></extra>',
      },
    ];

    if (anomalyPoints.length > 0) {
      list.push({
        type: 'scatter',
        mode: 'markers',
        name: 'Unusual period (IQR)',
        x: anomalyPoints.map((p) => p.period),
        y: anomalyPoints.map((p) => p.value),
        marker: {
          color: '#B4433E',
          size: 10,
          symbol: 'diamond',
          line: { color: '#FFFFFF', width: 1.5 },
        },
        hovertemplate: '<b>%{x}</b><br>Historical anomaly: %{y:,.2f}<extra></extra>',
      });
    }

    return list;
  }, [data, metricLabel]);

  const layout = useMemo<PlotlyLayout>(
    () => ({
      hovermode: 'x unified',
      xaxis: {
        title: { text: 'Historical Period' },
        gridcolor: '#F2EFE8',
        tickangle: data.length > 14 ? -35 : 0,
        type: 'category',
      },
      yaxis: {
        title: { text: metricLabel },
        gridcolor: '#E9E5DC',
        zerolinecolor: '#D8D2C5',
      },
      legend: { orientation: 'h', y: 1.12, x: 0 },
      margin: { l: 64, r: 24, t: 36, b: data.length > 14 ? 72 : 48 },
    }),
    [data.length, metricLabel],
  );

  return (
    <PlotlyChart
      data={traces}
      layout={layout}
      height={360}
      ariaLabel={`Historical trend chart for ${metricLabel}`}
    />
  );
}
