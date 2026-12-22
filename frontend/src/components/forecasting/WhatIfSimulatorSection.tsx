import { useState } from 'react';
import { Info, Loader2, Play } from 'lucide-react';
import { ScenarioChart } from '@/components/charts/ScenarioChart';
import { SectionCard } from '@/components/common/SectionCard';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import type { ScenarioConfig, SimulationRunResponse } from '@/types/forecast';
import { formatNumber } from '@/utils/format';

interface WhatIfSimulatorSectionProps {
  scenarioConfig: ScenarioConfig;
  simulationResults: SimulationRunResponse | null;
  hasSeparatePriceQty: boolean;
  isSimulating: boolean;
  errorMessage: string | null;
  onRunSimulation: (config: ScenarioConfig) => void;
}

export function WhatIfSimulatorSection({
  scenarioConfig,
  simulationResults,
  hasSeparatePriceQty,
  isSimulating,
  errorMessage,
  onRunSimulation,
}: WhatIfSimulatorSectionProps) {
  const [adjPct, setAdjPct] = useState(scenarioConfig.adjustment_percentage);
  const [usePriceQty, setUsePriceQty] = useState(false);
  const [pricePct, setPricePct] = useState(scenarioConfig.price_adjustment_percentage ?? 0);

  const handleRun = () => {
    onRunSimulation({
      adjustment_percentage: adjPct,
      price_adjustment_percentage: usePriceQty && hasSeparatePriceQty ? pricePct : null,
      optimistic_pct: 20,
      conservative_pct: -15,
    });
  };

  return (
    <SectionCard
      title="What-if Business Simulator"
      description="Apply transparent arithmetic scenario assumptions to the baseline forecast (not a causal prediction)."
    >
      <div className="space-y-5">
        <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
          <div>
            <div className="flex items-center justify-between text-xs">
              <label htmlFor="scn-demand-slider" className="font-medium text-slate-700">
                Target / Demand Adjustment
              </label>
              <span className="font-mono font-semibold text-blue-700">
                {adjPct > 0 ? '+' : ''}
                {adjPct}%
              </span>
            </div>
            <input
              id="scn-demand-slider"
              type="range"
              min={-50}
              max={100}
              step={5}
              value={adjPct}
              onChange={(e) => setAdjPct(Number(e.target.value))}
              className="mt-2 w-full accent-blue-700"
            />
            <div className="mt-1 flex justify-between font-mono text-[10px] text-slate-400">
              <span>-50%</span>
              <span>0%</span>
              <span>+100%</span>
            </div>
          </div>

          {hasSeparatePriceQty && (
            <div>
              <label className="inline-flex cursor-pointer items-center gap-2 text-xs font-medium text-slate-700">
                <input
                  type="checkbox"
                  checked={usePriceQty}
                  onChange={(e) => setUsePriceQty(e.target.checked)}
                  className="h-4 w-4 rounded accent-blue-700"
                />
                Enable Price × Quantity revenue scenario
              </label>
              {usePriceQty && (
                <div className="mt-2">
                  <div className="flex items-center justify-between text-xs">
                    <label htmlFor="scn-price-slider" className="text-slate-600">
                      Unit Price Adjustment
                    </label>
                    <span className="font-mono font-semibold text-blue-700">
                      {pricePct > 0 ? '+' : ''}
                      {pricePct}%
                    </span>
                  </div>
                  <input
                    id="scn-price-slider"
                    type="range"
                    min={-50}
                    max={100}
                    step={5}
                    value={pricePct}
                    onChange={(e) => setPricePct(Number(e.target.value))}
                    className="mt-1.5 w-full accent-blue-700"
                  />
                </div>
              )}
            </div>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <Button onClick={handleRun} disabled={isSimulating}>
            {isSimulating ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                Simulating...
              </>
            ) : (
              <>
                <Play className="h-4 w-4" aria-hidden="true" />
                Run Scenario
              </>
            )}
          </Button>
          <span className="text-xs text-slate-500">
            Compares Baseline, Optimistic (+20%), Conservative (-15%), and Custom scenario.
          </span>
        </div>

        {errorMessage && (
          <p className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
            {errorMessage}
          </p>
        )}

        {simulationResults && simulationResults.status === 'success' && (
          <div className="space-y-4 border-t border-slate-100 pt-5">
            <div className="flex flex-wrap items-center gap-2 text-xs text-slate-600">
              <Badge variant="brand">
                {simulationResults.mode === 'price_quantity'
                  ? 'Price × Quantity Mode'
                  : 'Direct Target Multiplier'}
              </Badge>
              {simulationResults.price_quantity_note && (
                <span>{simulationResults.price_quantity_note}</span>
              )}
            </div>

            <ScenarioChart
              timestamps={simulationResults.timestamps}
              scenarios={simulationResults.scenarios}
            />

            <div className="-mx-5 overflow-x-auto sm:-mx-6">
              <table className="w-full min-w-[540px] border-collapse text-left text-sm">
                <thead>
                  <tr className="border-y border-slate-200 bg-slate-50 text-xs font-semibold text-slate-600">
                    <th className="py-2.5 pr-3 pl-5 sm:pl-6">Scenario</th>
                    <th className="px-3 py-2.5 text-right">Adjustment</th>
                    <th className="px-3 py-2.5 text-right">Projected Total</th>
                    <th className="py-2.5 pr-5 pl-3 text-right sm:pr-6">Difference vs Baseline</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 bg-white">
                  {simulationResults.scenarios.map((s) => (
                    <tr key={s.name} className={s.name === 'custom' ? 'bg-blue-50/40' : ''}>
                      <td className="py-2.5 pr-3 pl-5 font-medium text-slate-900 sm:pl-6">
                        {s.label}
                      </td>
                      <td className="px-3 py-2.5 text-right font-mono text-xs text-slate-600">
                        {s.adjustment_percentage > 0 ? '+' : ''}
                        {s.adjustment_percentage}%
                        {s.price_adjustment_percentage !== null
                          ? ` / ${s.price_adjustment_percentage > 0 ? '+' : ''}${s.price_adjustment_percentage}% price`
                          : ''}
                      </td>
                      <td className="px-3 py-2.5 text-right font-mono text-xs font-semibold text-slate-900">
                        {formatNumber(s.total, 2)}
                      </td>
                      <td className="py-2.5 pr-5 pl-3 text-right font-mono text-xs text-slate-700 sm:pr-6">
                        {s.difference_from_baseline !== null
                          ? `${s.difference_from_baseline > 0 ? '+' : ''}${formatNumber(s.difference_from_baseline, 2)}`
                          : '—'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="flex items-start gap-2 rounded-lg border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-[11px] text-slate-600">
              <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-slate-400" aria-hidden="true" />
              <span>{simulationResults.caveat}</span>
            </div>
          </div>
        )}
      </div>
    </SectionCard>
  );
}
