import { useMemo } from 'react';
import type { PlotlyLayout, PlotlyTrace } from 'plotly.js-dist-min';
import { PlotlyChart } from '@/components/charts/PlotlyChart';
import type { ForecastPayload, HistoricalSeriesPoint } from '@/types/forecast';

interface ForecastChartProps {
  history: HistoricalSeriesPoint[];
  forecast: ForecastPayload;
  targetLabel: string;
}

export function ForecastChart({ history, forecast, targetLabel }: ForecastChartProps) {
  const traces = useMemo<PlotlyTrace[]>(() => {
    const histX = history.map((p) => p.timestamp);
    const histY = history.map((p) => p.value);
    const lastHistX = histX[histX.length - 1];
    const lastHistY = histY[histY.length - 1];

    const futX = forecast.timestamps;
    const futY = forecast.predictions;

    const list: PlotlyTrace[] = [
      {
        type: 'scatter',
        mode: 'lines+markers',
        name: 'Historical Actuals',
        x: histX,
        y: histY,
        line: { color: '#26332F', width: 2.2 },
        marker: {
          size: history.map((p) => (p.is_imputed ? 6 : 4)),
          color: history.map((p) => (p.is_imputed ? '#D97706' : '#26332F')),
        },
        hovertemplate: `<b>%{x}</b><br>Actual ${targetLabel}: %{y:,.2f}<extra></extra>`,
      },
    ];

    if (forecast.interval_type === 'empirical_prediction_band') {
      const has95 = forecast.lower_95.every((v) => v !== null) && forecast.upper_95.every((v) => v !== null);
      const has80 = forecast.lower_80.every((v) => v !== null) && forecast.upper_80.every((v) => v !== null);

      if (has95) {
        list.push({
          type: 'scatter',
          mode: 'lines',
          name: '95% Empirical Band',
          x: [...futX, ...[...futX].reverse()],
          y: [...(forecast.upper_95 as number[]), ...[...(forecast.lower_95 as number[])].reverse()],
          fill: 'toself',
          fillcolor: 'rgba(79, 70, 165, 0.09)',
          line: { width: 0 },
          hoverinfo: 'skip',
        });
      }

      if (has80) {
        list.push({
          type: 'scatter',
          mode: 'lines',
          name: '80% Empirical Band',
          x: [...futX, ...[...futX].reverse()],
          y: [...(forecast.upper_80 as number[]), ...[...(forecast.lower_80 as number[])].reverse()],
          fill: 'toself',
          fillcolor: 'rgba(79, 70, 165, 0.18)',
          line: { width: 0 },
          hoverinfo: 'skip',
        });
      }
    }

    list.push({
      type: 'scatter',
      mode: 'lines+markers',
      name: 'Forecast',
      x: lastHistX !== undefined ? [lastHistX, ...futX] : futX,
      y: lastHistY !== undefined ? [lastHistY, ...futY] : futY,
      line: { color: '#4F46A5', width: 2.5, dash: 'dash' },
      marker: { size: 6, color: '#4F46A5', line: { color: '#FFFFFF', width: 1.5 } },
      hovertemplate: `<b>%{x}</b><br>Predicted ${targetLabel}: %{y:,.2f}<extra></extra>`,
    });

    return list;
  }, [history, forecast, targetLabel]);

  const layout = useMemo<PlotlyLayout>(() => {
    const boundary = history[history.length - 1]?.timestamp;
    const shapes: Record<string, unknown>[] = boundary
      ? [
          {
            type: 'line',
            xref: 'x',
            yref: 'paper',
            x0: boundary,
            x1: boundary,
            y0: 0,
            y1: 1,
            line: { color: '#64748b', width: 1.5, dash: 'dot' },
          },
        ]
      : [];

    const annotations: Record<string, unknown>[] = boundary
      ? [
          {
            xref: 'x',
            yref: 'paper',
            x: boundary,
            y: 1.03,
            text: 'Forecast start →',
            showarrow: false,
            font: { size: 11, color: '#475569' },
            xanchor: 'left',
          },
        ]
      : [];

    return {
      hovermode: 'x unified',
      xaxis: {
        title: { text: 'Period' },
        type: 'category',
        nticks: history.length + forecast.timestamps.length > 16 ? 12 : undefined,
        gridcolor: '#F2EFE8',
        tickangle: history.length + forecast.timestamps.length > 18 ? -30 : 0,
      },
      yaxis: {
        title: { text: targetLabel },
        gridcolor: '#E9E5DC',
        zerolinecolor: '#D8D2C5',
      },
      shapes,
      annotations,
      legend: { orientation: 'h', y: 1.15, x: 0 },
      margin: {
        l: 64,
        r: 24,
        t: 44,
        b: history.length + forecast.timestamps.length > 18 ? 72 : 48,
      },
    };
  }, [history, forecast.timestamps.length, targetLabel]);

  return (
    <PlotlyChart
      data={traces}
      layout={layout}
      height={390}
      ariaLabel={`Historical actuals versus forecast for ${targetLabel}`}
    />
  );
}
