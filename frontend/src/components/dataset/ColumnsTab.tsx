import { useState } from 'react';
import { Eye, RotateCcw } from 'lucide-react';
import { SectionCard } from '@/components/common/SectionCard';
import { ColumnDetailPanel } from '@/components/dataset/ColumnDetailPanel';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import type { ColumnProfile, ColumnRole } from '@/types/dataset';
import {
  ALL_COLUMN_ROLES,
  formatNumber,
  formatPercentage,
  INFERRED_TYPE_LABELS,
  QUALITY_STATUS_LABELS,
  qualityStatusBadgeVariant,
  ROLE_LABELS,
} from '@/utils/format';

interface ColumnsTabProps {
  columns: ColumnProfile[];
  columnRoleMappings: Record<string, ColumnRole>;
  onChangeRole: (columnName: string, role: ColumnRole) => void;
  onResetRole: (columnName: string) => void;
}

export function ColumnsTab({
  columns,
  columnRoleMappings,
  onChangeRole,
  onResetRole,
}: ColumnsTabProps) {
  const [selectedColumnName, setSelectedColumnName] = useState<string | null>(null);
  const selectedColumn = columns.find((col) => col.name === selectedColumnName) ?? null;

  return (
    <>
      <SectionCard
        title="Column Profiles & Role Mapping"
        description="Inspect inferred data types and optionally override suggested semantic roles in memory for this session."
      >
        <div className="-mx-5 overflow-x-auto sm:-mx-6">
          <table className="w-full min-w-[780px] border-collapse text-left text-sm">
            <thead>
              <tr className="border-y border-slate-200 bg-slate-50 text-xs font-semibold text-slate-600">
                <th className="py-3 pr-3 pl-5 sm:pl-6">Column</th>
                <th className="px-3 py-3">Detected Type</th>
                <th className="px-3 py-3">Role Mapping</th>
                <th className="px-3 py-3 text-right">Missing</th>
                <th className="px-3 py-3 text-right">Unique</th>
                <th className="px-3 py-3">Status</th>
                <th className="py-3 pr-5 pl-3 text-right sm:pr-6">Details</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 bg-white">
              {columns.map((col) => {
                const activeRole = columnRoleMappings[col.name] ?? col.suggested_role;
                const isOverridden = activeRole !== col.suggested_role;

                return (
                  <tr key={col.name} className="transition-colors hover:bg-slate-50/70">
                    <td className="max-w-[220px] py-3 pr-3 pl-5 sm:pl-6">
                      <button
                        type="button"
                        onClick={() => setSelectedColumnName(col.name)}
                        className="truncate text-left font-medium text-slate-900 hover:text-blue-700 cursor-pointer"
                        title={col.name}
                      >
                        {col.name}
                      </button>
                      {(col.is_duplicate_header || col.is_empty_header) && (
                        <p className="mt-0.5 text-[11px] text-amber-700">
                          {col.is_empty_header ? 'Empty header' : 'Duplicate header'}
                        </p>
                      )}
                    </td>
                    <td className="px-3 py-3 whitespace-nowrap">
                      <Badge variant="default">{INFERRED_TYPE_LABELS[col.inferred_type]}</Badge>
                    </td>
                    <td className="px-3 py-3">
                      <div className="flex items-center gap-1.5">
                        <select
                          aria-label={`Role mapping for ${col.name}`}
                          value={activeRole}
                          onChange={(event) =>
                            onChangeRole(col.name, event.target.value as ColumnRole)
                          }
                          className="h-8 rounded-md border border-slate-200 bg-white px-2 text-xs text-slate-800 focus:border-[#28685D] focus:outline-none"
                        >
                          {ALL_COLUMN_ROLES.map((role) => (
                            <option key={role} value={role}>
                              {ROLE_LABELS[role]}
                            </option>
                          ))}
                        </select>
                        {isOverridden && (
                          <button
                            type="button"
                            onClick={() => onResetRole(col.name)}
                            title={`Reset to suggested role (${ROLE_LABELS[col.suggested_role]})`}
                            aria-label={`Reset role for ${col.name}`}
                            className="rounded p-1 text-blue-600 hover:bg-blue-50 cursor-pointer"
                          >
                            <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                          </button>
                        )}
                      </div>
                      <p className="mt-0.5 text-[11px] text-slate-400">
                        {isOverridden
                          ? `Override (suggested: ${ROLE_LABELS[col.suggested_role]})`
                          : 'Suggested'}
                      </p>
                    </td>
                    <td className="px-3 py-3 text-right whitespace-nowrap tabular-nums">
                      <span className="font-medium text-slate-800">
                        {formatNumber(col.missing_count, 0)}
                      </span>
                      <span className="ml-1.5 text-xs text-slate-500">
                        ({formatPercentage(col.missing_percentage)})
                      </span>
                    </td>
                    <td className="px-3 py-3 text-right font-medium whitespace-nowrap text-slate-800 tabular-nums">
                      {formatNumber(col.unique_count, 0)}
                    </td>
                    <td className="px-3 py-3 whitespace-nowrap">
                      <Badge variant={qualityStatusBadgeVariant(col.status)}>
                        {QUALITY_STATUS_LABELS[col.status]}
                      </Badge>
                    </td>
                    <td className="py-3 pr-5 pl-3 text-right whitespace-nowrap sm:pr-6">
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => setSelectedColumnName(col.name)}
                      >
                        <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                        Inspect
                      </Button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </SectionCard>

      <ColumnDetailPanel
        column={selectedColumn}
        activeRole={
          selectedColumn
            ? columnRoleMappings[selectedColumn.name] ?? selectedColumn.suggested_role
            : 'unknown'
        }
        onChangeRole={(role) => {
          if (selectedColumn) onChangeRole(selectedColumn.name, role);
        }}
        onResetRole={() => {
          if (selectedColumn) onResetRole(selectedColumn.name);
        }}
        onClose={() => setSelectedColumnName(null)}
      />
    </>
  );
}
