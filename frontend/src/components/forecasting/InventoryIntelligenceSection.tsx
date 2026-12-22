import { useState } from 'react';
import { Boxes, Info, Loader2, Play } from 'lucide-react';
import { SectionCard } from '@/components/common/SectionCard';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import type { InventoryConfig, InventoryRunResponse } from '@/types/forecast';
import { formatNumber } from '@/utils/format';

interface InventoryIntelligenceSectionProps {
  stockColumnDetected: string | null;
  eligibleGroups: string[];
  inventoryResults: InventoryRunResponse | null;
  isChecking: boolean;
  errorMessage: string | null;
  onRunInventory: (config: InventoryConfig) => void;
}

export function InventoryIntelligenceSection({
  stockColumnDetected,
  eligibleGroups,
  inventoryResults,
  isChecking,
  errorMessage,
  onRunInventory,
}: InventoryIntelligenceSectionProps) {
  const [selectedItem, setSelectedItem] = useState<string>('Overall Series');
  const [currentStock, setCurrentStock] = useState<string>('');
  const [leadTime, setLeadTime] = useState<string>('3');
  const [safetyStock, setSafetyStock] = useState<string>('0');
  const [reservedStock, setReservedStock] = useState<string>('0');

  const activeTarget =
    selectedItem !== 'Overall Series' && eligibleGroups.includes(selectedItem)
      ? selectedItem
      : 'Overall Series';

  const handleCalculate = () => {
    const lt = Number(leadTime);
    const ss = Math.max(0, Number(safetyStock) || 0);
    const rs = Math.max(0, Number(reservedStock) || 0);
    const hasManualStock = currentStock.trim() !== '' && Number(currentStock) >= 0;

    onRunInventory({
      stock_column: stockColumnDetected,
      default_lead_time_periods: lt > 0 ? lt : 3,
      safety_stock: ss,
      safety_stock_is_user_assumption: true,
      reserved_stock: rs,
      product_assumptions: hasManualStock
        ? [
            {
              group: activeTarget,
              current_stock: Number(currentStock),
              lead_time_periods: lt > 0 ? lt : 3,
              safety_stock: ss,
              reserved_stock: rs,
            },
          ]
        : [],
    });
  };

  const statusBadge = (status: string) => {
    if (status === 'sufficient') return <Badge variant="success">Sufficient</Badge>;
    if (status === 'below_reorder_point') return <Badge variant="warning">Below reorder point</Badge>;
    if (status === 'below_lead_time_demand') return <Badge variant="danger">Below lead-time demand</Badge>;
    return <Badge variant="default">Unavailable</Badge>;
  };

  return (
    <SectionCard
      title="Inventory Intelligence"
      description="Reorder Point = Expected Lead-Time Demand + Safety Stock. Sales data alone cannot establish stockouts."
    >
      <div className="space-y-4">
        {eligibleGroups.length > 0 && (
          <div className="max-w-xs">
            <label htmlFor="inv-target" className="text-xs font-medium text-slate-700">
              Item / Group for Manual Assumptions
            </label>
            <select
              id="inv-target"
              value={activeTarget}
              onChange={(e) => setSelectedItem(e.target.value)}
              className="mt-1.5 h-9 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-sm text-slate-900"
            >
              <option value="Overall Series">Overall Series (aggregate)</option>
              {eligibleGroups.map((g) => (
                <option key={g} value={g}>
                  {g}
                </option>
              ))}
            </select>
          </div>
        )}

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <label htmlFor="inv-stock" className="text-xs font-medium text-slate-700">
              Current Stock {stockColumnDetected ? `(or use '${stockColumnDetected}')` : '(required)'}
            </label>
            <input
              id="inv-stock"
              type="number"
              min={0}
              value={currentStock}
              placeholder={stockColumnDetected ? 'From column' : 'e.g. 250'}
              onChange={(e) => setCurrentStock(e.target.value)}
              className="mt-1.5 h-9 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-sm text-slate-900"
            />
          </div>
          <div>
            <label htmlFor="inv-lt" className="text-xs font-medium text-slate-700">
              Lead Time (forecast periods)
            </label>
            <input
              id="inv-lt"
              type="number"
              min={0.5}
              step={0.5}
              value={leadTime}
              onChange={(e) => setLeadTime(e.target.value)}
              className="mt-1.5 h-9 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-sm text-slate-900"
            />
          </div>
          <div>
            <label htmlFor="inv-ss" className="text-xs font-medium text-slate-700">
              Safety Stock Assumption
            </label>
            <input
              id="inv-ss"
              type="number"
              min={0}
              value={safetyStock}
              onChange={(e) => setSafetyStock(e.target.value)}
              className="mt-1.5 h-9 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-sm text-slate-900"
            />
          </div>
          <div>
            <label htmlFor="inv-res" className="text-xs font-medium text-slate-700">
              Reserved Stock
            </label>
            <input
              id="inv-res"
              type="number"
              min={0}
              value={reservedStock}
              onChange={(e) => setReservedStock(e.target.value)}
              className="mt-1.5 h-9 w-full rounded-lg border border-slate-300 bg-white px-2.5 text-sm text-slate-900"
            />
          </div>
        </div>

        <Button onClick={handleCalculate} disabled={isChecking}>
          {isChecking ? (
            <>
              <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
              Calculating...
            </>
          ) : (
            <>
              <Play className="h-4 w-4" aria-hidden="true" />
              Calculate Inventory Guidance
            </>
          )}
        </Button>

        {errorMessage && (
          <p className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
            {errorMessage}
          </p>
        )}

        {inventoryResults && inventoryResults.status === 'unavailable' && (
          <div className="flex items-start gap-2.5 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-900">
            <Boxes className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" aria-hidden="true" />
            <span>{inventoryResults.reason}</span>
          </div>
        )}

        {inventoryResults && inventoryResults.status === 'success' && (
          <div className="space-y-3 border-t border-slate-100 pt-4">
            <div className="-mx-5 overflow-x-auto sm:-mx-6">
              <table className="w-full min-w-[740px] border-collapse text-left text-sm">
                <thead>
                  <tr className="border-y border-slate-200 bg-slate-50 text-xs font-semibold text-slate-600">
                    <th className="py-2.5 pr-3 pl-5 sm:pl-6">Item</th>
                    <th className="px-3 py-2.5 text-right">Available</th>
                    <th className="px-3 py-2.5 text-right">Lead-Time Demand</th>
                    <th className="px-3 py-2.5 text-right">Coverage (periods)</th>
                    <th className="px-3 py-2.5 text-right">Reorder Point</th>
                    <th className="px-3 py-2.5 text-right">Suggested Qty</th>
                    <th className="py-2.5 pr-5 pl-3 sm:pr-6">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 bg-white">
                  {inventoryResults.items.map((item) => (
                    <tr key={item.group}>
                      <td className="py-2.5 pr-3 pl-5 font-medium text-slate-900 sm:pl-6">
                        {item.group}
                        {item.notes.length > 0 && (
                          <p className="mt-0.5 text-[11px] font-normal text-slate-500">
                            {item.notes[0]}
                          </p>
                        )}
                      </td>
                      <td className="px-3 py-2.5 text-right font-mono text-xs text-slate-800">
                        {formatNumber(item.available_stock, 2)}
                      </td>
                      <td className="px-3 py-2.5 text-right font-mono text-xs text-slate-800">
                        {formatNumber(item.lead_time_demand, 2)}
                      </td>
                      <td className="px-3 py-2.5 text-right font-mono text-xs text-slate-700">
                        {formatNumber(item.stock_coverage_periods, 2)}
                      </td>
                      <td className="px-3 py-2.5 text-right font-mono text-xs font-semibold text-slate-900">
                        {formatNumber(item.reorder_point, 2)}
                      </td>
                      <td className="px-3 py-2.5 text-right font-mono text-xs text-blue-700">
                        {formatNumber(item.suggested_replenishment_qty, 2)}
                      </td>
                      <td className="py-2.5 pr-5 pl-3 sm:pr-6">{statusBadge(item.status)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <p className="flex items-start gap-2 text-[11px] text-slate-500">
              <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-slate-400" aria-hidden="true" />
              <span>{inventoryResults.assumptions.join(' ')}</span>
            </p>
          </div>
        )}
      </div>
    </SectionCard>
  );
}
