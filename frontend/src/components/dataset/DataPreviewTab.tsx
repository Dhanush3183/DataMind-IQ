import { ChevronLeft, ChevronRight, Info, Loader2 } from 'lucide-react';
import { ErrorState } from '@/components/common/ErrorState';
import { SectionCard } from '@/components/common/SectionCard';
import { Button } from '@/components/ui/button';
import type { DatasetPreview, JsonScalar } from '@/types/dataset';
import { formatNumber } from '@/utils/format';

interface DataPreviewTabProps {
  preview: DatasetPreview;
  isLoading: boolean;
  errorMessage: string | null;
  onFetchPage: (offset: number, limit?: number) => Promise<boolean>;
}

function renderCell(value: JsonScalar) {
  if (value === null) {
    return (
      <span className="inline-flex rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[11px] text-slate-400 italic">
        null
      </span>
    );
  }

  if (typeof value === 'boolean') {
    return (
      <span className="inline-flex rounded border border-slate-200 bg-slate-50 px-1.5 py-0.5 font-mono text-[11px] text-slate-700">
        {value ? 'true' : 'false'}
      </span>
    );
  }

  if (typeof value === 'number') {
    return <span className="font-mono text-xs text-slate-900 tabular-nums">{value}</span>;
  }

  if (value === '') {
    return (
      <span className="inline-flex rounded border border-dashed border-slate-200 px-1.5 py-0.5 text-[11px] text-slate-400 italic">
        empty
      </span>
    );
  }

  if (value.trim() === '') {
    return (
      <span
        className="inline-flex rounded border border-amber-200 bg-amber-50 px-1.5 py-0.5 text-[11px] text-amber-700 italic"
        title={`Whitespace-only value (${value.length} char)`}
      >
        spaces
      </span>
    );
  }

  return (
    <span className="block max-w-[260px] truncate text-xs text-slate-800" title={value}>
      {value}
    </span>
  );
}

export function DataPreviewTab({
  preview,
  isLoading,
  errorMessage,
  onFetchPage,
}: DataPreviewTabProps) {
  const { columns, rows, offset, limit, total_rows: totalRows, has_more: hasMore } = preview;
  const startRow = totalRows === 0 ? 0 : offset + 1;
  const endRow = Math.min(offset + rows.length, totalRows);
  const canGoPrev = offset > 0 && !isLoading;
  const canGoNext = hasMore && !isLoading;

  return (
    <SectionCard
      title="Data Preview"
      description="Actual records parsed from the active file without modifying source values. Up to 100 rows per page."
      headerAction={
        <div className="flex items-center gap-2 text-xs text-slate-500">
          <label htmlFor="preview-page-size" className="hidden sm:inline">
            Rows per page
          </label>
          <select
            id="preview-page-size"
            value={limit}
            disabled={isLoading}
            onChange={(event) => void onFetchPage(0, Number(event.target.value))}
            className="h-8 rounded-md border border-slate-200 bg-white px-2 text-xs text-slate-800 focus:border-[#28685D] focus:outline-none disabled:opacity-50"
          >
            <option value={25}>25</option>
            <option value={50}>50</option>
            <option value={100}>100</option>
          </select>
        </div>
      }
    >
      {errorMessage && (
        <div className="mb-4">
          <ErrorState
            title="Could not load preview page"
            description={errorMessage}
            action={
              <Button variant="secondary" size="sm" onClick={() => void onFetchPage(offset, limit)}>
                Retry page
              </Button>
            }
          />
        </div>
      )}

      {totalRows === 0 ? (
        <div className="rounded-lg border border-dashed border-slate-200 bg-slate-50 px-6 py-10 text-center text-sm text-slate-500">
          This dataset contains headers only (0 data rows).
        </div>
      ) : (
        <>
          <div className="relative -mx-5 overflow-hidden sm:-mx-6">
            {isLoading && (
              <div
                role="status"
                aria-live="polite"
                className="absolute inset-0 z-20 flex items-center justify-center bg-white/75 backdrop-blur-[1px]"
              >
                <div className="flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-4 py-2 text-xs font-medium text-slate-700 shadow-card">
                  <Loader2 className="h-4 w-4 animate-spin text-blue-600" aria-hidden="true" />
                  Loading rows...
                </div>
              </div>
            )}

            <div className="max-h-[540px] overflow-auto border-y border-slate-200">
              <table className="w-full border-collapse text-left">
                <thead className="sticky top-0 z-10 bg-slate-100 text-xs font-semibold text-slate-700">
                  <tr>
                    <th className="sticky left-0 z-20 w-14 border-r border-b border-slate-200 bg-slate-100 px-3 py-2.5 text-right font-mono text-[11px] text-slate-500">
                      #
                    </th>
                    {columns.map((colName) => (
                      <th
                        key={colName}
                        className="border-r border-b border-slate-200 px-3 py-2.5 whitespace-nowrap last:border-r-0"
                        title={colName}
                      >
                        {colName}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 bg-white">
                  {rows.map((row) => (
                    <tr key={row.row_number} className="hover:bg-blue-50/30">
                      <td className="sticky left-0 z-10 border-r border-slate-200 bg-slate-50 px-3 py-2 text-right font-mono text-[11px] text-slate-400 tabular-nums">
                        {row.row_number}
                      </td>
                      {row.values.map((cell, cellIdx) => (
                        <td
                          key={`${row.row_number}-${cellIdx}`}
                          className="border-r border-slate-100 px-3 py-2 whitespace-nowrap last:border-r-0"
                        >
                          {renderCell(cell)}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="mt-4 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <p className="text-xs text-slate-600">
              Showing <span className="font-semibold text-slate-900">{formatNumber(startRow, 0)}</span>
              –<span className="font-semibold text-slate-900">{formatNumber(endRow, 0)}</span> of{' '}
              <span className="font-semibold text-slate-900">{formatNumber(totalRows, 0)}</span>{' '}
              rows
            </p>

            <div className="flex items-center gap-2">
              <Button
                variant="secondary"
                size="sm"
                disabled={!canGoPrev}
                onClick={() => void onFetchPage(Math.max(0, offset - limit), limit)}
              >
                <ChevronLeft className="h-3.5 w-3.5" aria-hidden="true" />
                Previous
              </Button>
              <Button
                variant="secondary"
                size="sm"
                disabled={!canGoNext}
                onClick={() => void onFetchPage(offset + limit, limit)}
              >
                Next
                <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
              </Button>
            </div>
          </div>

          <p className="mt-3 flex items-start gap-1.5 text-[11px] text-slate-500">
            <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-slate-400" aria-hidden="true" />
            <span>
              Stateless pagination: each page request re-sends the active file from browser memory
              to FastAPI so no dataset is ever retained on the server.
            </span>
          </p>
        </>
      )}
    </SectionCard>
  );
}
