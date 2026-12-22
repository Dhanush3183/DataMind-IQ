import { useMemo } from 'react';
import type { PlotlyLayout, PlotlyTrace } from 'plotly.js-dist-min';
import { PlotlyChart } from '@/components/charts/PlotlyChart';
import { SectionCard } from '@/components/common/SectionCard';
import { Badge } from '@/components/ui/badge';
import type { GroupedForecastsPayload } from '@/types/forecast';
import { formatNumber } from '@/utils/format';

interface GroupedForecastSectionProps {
  grouped: GroupedForecastsPayload;
  targetLabel: string;
}

export function GroupedForecastSection({ grouped, targetLabel }: GroupedForecastSectionProps) {
  const eligible = grouped.groups.filter((g) => g.eligible);

  const traces = useMemo<PlotlyTrace[]>(() => {
    const sorted = [...eligible].sort(
      (a, b) => (a.forecast_aggregate ?? 0) - (b.forecast_aggregate ?? 0),
    );
    return [
      {
        type: 'bar',
        orientation: 'h',
        x: sorted.map((g) => g.forecast_aggregate ?? 0),
        y: sorted.map((g) => g.group),
        marker: { color: '#2563eb' },
        hovertemplate: `<b>%{y}</b><br>Forecast total ${targetLabel}: %{x:,.2f}<extra></extra>`,
      },
    ];
  }, [eligible, targetLabel]);

  const layout = useMemo<PlotlyLayout>(
    () => ({
      margin: { l: 120, r: 24, t: 16, b: 44 },
      xaxis: { title: { text: `Forecast Total (${targetLabel})` }, gridcolor: '#e2e8f0' },
      yaxis: { type: 'category', automargin: true },
    }),
    [targetLabel],
  );

  return (
    <div className="space-y-6">
      <SectionCard
        title={`Grouped Forecasts by ${grouped.group_by}`}
        description={grouped.selection_note ?? undefined}
      >
        {eligible.length > 0 && (
          <PlotlyChart
            data={traces}
            layout={layout}
            height={Math.max(240, eligible.length * 42 + 70)}
            ariaLabel={`Grouped forecast totals by ${grouped.group_by}`}
          />
        )}

        <div className="-mx-5 mt-4 overflow-x-auto sm:-mx-6">
          <table className="w-full min-w-[740px] border-collapse text-left text-sm">
            <thead>
              <tr className="border-y border-slate-200 bg-slate-50 text-xs font-semibold text-slate-600">
                <th className="py-2.5 pr-3 pl-5 sm:pl-6">Group</th>
                <th className="px-3 py-2.5 text-right">History Periods</th>
                <th className="px-3 py-2.5 text-right">Historical Total</th>
                <th className="px-3 py-2.5 text-right">Forecast Total</th>
                <th className="px-3 py-2.5">Trend</th>
                <th className="px-3 py-2.5">Selected Model</th>
                <th className="px-3 py-2.5 text-right">WAPE</th>
                <th className="py-2.5 pr-5 pl-3 sm:pr-6">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 bg-white">
              {grouped.groups.map((g) => (
                <tr key={g.group} className="hover:bg-slate-50/70">
                  <td className="py-2.5 pr-3 pl-5 font-medium text-slate-900 sm:pl-6">
                    {g.group}
                    {g.reason && (
                      <p className="mt-0.5 text-[11px] font-normal text-slate-500">{g.reason}</p>
                    )}
                  </td>
                  <td className="px-3 py-2.5 text-right font-mono text-xs text-slate-600">
                    {g.historical_observations}
                  </td>
                  <td className="px-3 py-2.5 text-right font-mono text-xs text-slate-700">
                    {formatNumber(g.historical_aggregate, 2)}
                  </td>
                  <td className="px-3 py-2.5 text-right font-mono text-xs font-semibold text-slate-900">
                    {formatNumber(g.forecast_aggregate, 2)}
                  </td>
                  <td className="px-3 py-2.5 text-xs text-slate-700 capitalize">
                    {g.trend_direction}
                  </td>
                  <td className="px-3 py-2.5 text-xs text-slate-600">
                    {g.selected_model_name ?? '—'}
                  </td>
                  <td className="px-3 py-2.5 text-right font-mono text-xs text-slate-700">
                    {g.validation_wape !== null ? `${g.validation_wape.toFixed(1)}%` : '—'}
                  </td>
                  <td className="py-2.5 pr-5 pl-3 sm:pr-6">
                    <Badge variant={g.eligible ? 'success' : 'default'}>
                      {g.eligible ? 'Forecasted' : 'Skipped'}
                    </Badge>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </SectionCard>
    </div>
  );
}
