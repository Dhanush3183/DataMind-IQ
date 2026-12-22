import { TrendingDown, TrendingUp } from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import { Card } from '@/components/ui/card';
import type { KPICardItem } from '@/types/analysis';
import { formatNumber } from '@/utils/format';

interface KPISectionProps {
  kpis: KPICardItem[];
  currency: string | null;
}

function formatKpiValue(item: KPICardItem, currency: string | null): string {
  if (item.value === null || item.value === undefined) return 'N/A';
  if (typeof item.value === 'string') return item.value;

  if (item.format_hint === 'percentage') {
    return `${item.value.toFixed(2)}%`;
  }

  if (item.format_hint === 'currency' && (item.unit || currency)) {
    const code = item.unit || currency || '';
    try {
      return new Intl.NumberFormat(undefined, {
        style: 'currency',
        currency: code,
        maximumFractionDigits: 2,
      }).format(item.value);
    } catch {
      return `${code} ${formatNumber(item.value, 2)}`;
    }
  }

  return formatNumber(item.value, 2);
}

export function KPISection({ kpis, currency }: KPISectionProps) {
  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
      {kpis.map((item) => {
        const hasDelta = item.comparison_change_pct !== null;
        const deltaPositive = (item.comparison_change_pct ?? 0) > 0;
        const deltaNegative = (item.comparison_change_pct ?? 0) < 0;

        return (
          <Card key={item.id} className="card-interactive flex flex-col justify-between p-4 sm:p-5">
            <div>
              <div className="flex items-start justify-between gap-2">
                <p className="text-xs font-medium text-[#666F69]">{item.name}</p>
                {item.category === 'sales' && (
                  <Badge variant="analytics" className="px-2 py-0 text-[10px]">
                    Sales
                  </Badge>
                )}
              </div>

              <p
                className={`mt-2 font-bold tracking-tight text-[#26332F] tabular-nums ${
                  item.format_hint === 'date_range' ? 'text-sm sm:text-base' : 'text-xl sm:text-2xl'
                }`}
              >
                {formatKpiValue(item, currency)}
              </p>

              {hasDelta && (
                <div className="mt-1.5 flex flex-wrap items-center gap-1.5 text-xs">
                  <span
                    className={`inline-flex items-center gap-1 font-medium ${
                      deltaPositive
                        ? 'text-emerald-700'
                        : deltaNegative
                          ? 'text-rose-700'
                          : 'text-slate-600'
                    }`}
                  >
                    {deltaPositive && <TrendingUp className="h-3.5 w-3.5" aria-hidden="true" />}
                    {deltaNegative && <TrendingDown className="h-3.5 w-3.5" aria-hidden="true" />}
                    {deltaPositive ? '+' : ''}
                    {item.comparison_change_pct?.toFixed(2)}%
                  </span>
                  {item.comparison_label && (
                    <span className="text-slate-500">{item.comparison_label}</span>
                  )}
                  {item.comparison_is_partial && (
                    <Badge variant="warning" className="px-1.5 py-0 text-[10px]">
                      Partial period
                    </Badge>
                  )}
                </div>
              )}
            </div>

            <div className="mt-3 border-t border-slate-100 pt-2.5">
              <p className="text-[11px] leading-relaxed text-slate-500">{item.explanation}</p>
              {item.data_coverage && (
                <p className="mt-1 font-mono text-[10px] text-slate-400">{item.data_coverage}</p>
              )}
            </div>
          </Card>
        );
      })}
    </div>
  );
}
