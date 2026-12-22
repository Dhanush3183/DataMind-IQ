import {
  AlertTriangle,
  CheckCircle2,
  Columns3,
  Copy,
  FileSpreadsheet,
  Info,
  Rows3,
  ShieldCheck,
} from 'lucide-react';
import { SectionCard } from '@/components/common/SectionCard';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import type { ColumnRole, DatasetProfileResponse } from '@/types/dataset';
import {
  formatFileSize,
  formatNumber,
  formatPercentage,
  QUALITY_STATUS_LABELS,
  qualityStatusBadgeVariant,
  ROLE_LABELS,
} from '@/utils/format';

interface AnalysisOverviewTabProps {
  profile: DatasetProfileResponse;
  columnRoleMappings: Record<string, ColumnRole>;
  onSelectTab: (tab: 'columns' | 'preview' | 'quality') => void;
}

export function AnalysisOverviewTab({
  profile,
  columnRoleMappings,
  onSelectTab,
}: AnalysisOverviewTabProps) {
  const { dataset, overview, quality, columns } = profile;

  const metricCards = [
    {
      label: 'Total Rows',
      value: formatNumber(dataset.row_count, 0),
      hint: 'Data records parsed (excluding header)',
      icon: Rows3,
    },
    {
      label: 'Total Columns',
      value: formatNumber(dataset.column_count, 0),
      hint: 'Preserved including empty or duplicate headers',
      icon: Columns3,
    },
    {
      label: 'Missing Cells',
      value: formatNumber(overview.missing_cells, 0),
      hint:
        overview.total_cells > 0
          ? `Of ${formatNumber(overview.total_cells, 0)} total cells (null, empty, whitespace)`
          : 'No data cells available',
      icon: AlertTriangle,
    },
    {
      label: 'Duplicate Rows',
      value: formatNumber(overview.duplicate_row_count, 0),
      hint:
        overview.duplicate_row_percentage !== null
          ? `${formatPercentage(overview.duplicate_row_percentage)} exact matches (keep first)`
          : 'Not applicable to empty dataset',
      icon: Copy,
    },
    {
      label: 'Data Completeness',
      value:
        overview.completeness_percentage !== null
          ? formatPercentage(overview.completeness_percentage)
          : 'Unavailable',
      hint: 'non_missing_cells ÷ total_cells × 100',
      icon: CheckCircle2,
      status: quality.completeness_status,
    },
  ];

  // Count active column roles (reflects manual in-memory overrides).
  const roleCounts = new Map<ColumnRole, number>();
  for (const col of columns) {
    const activeRole = columnRoleMappings[col.name] ?? col.suggested_role;
    roleCounts.set(activeRole, (roleCounts.get(activeRole) ?? 0) + 1);
  }

  const warningCount = quality.warnings.length;
  const recommendationCount = quality.recommendations.length;

  return (
    <div className="space-y-6">
      {/* KPI cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
        {metricCards.map((card) => {
          const Icon = card.icon;
          return (
            <Card key={card.label} className="p-4 sm:p-5">
              <div className="flex items-start justify-between gap-2">
                <p className="text-xs font-medium text-slate-500">{card.label}</p>
                <Icon className="h-4 w-4 shrink-0 text-slate-400" aria-hidden="true" />
              </div>
              <p className="mt-2 text-2xl font-semibold tracking-tight text-slate-900">
                {card.value}
              </p>
              <div className="mt-1.5 flex items-center gap-2">
                {card.status && (
                  <Badge variant={qualityStatusBadgeVariant(card.status)}>
                    {QUALITY_STATUS_LABELS[card.status]}
                  </Badge>
                )}
              </div>
              <p className="mt-1.5 text-[11px] leading-relaxed text-slate-500">{card.hint}</p>
            </Card>
          );
        })}
      </div>

      {/* Dataset metadata & processing summary */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <SectionCard
          title="Dataset Metadata"
          description="Actual file metadata extracted during in-memory ingestion."
          className="lg:col-span-2"
        >
          <dl className="grid grid-cols-1 gap-4 text-sm sm:grid-cols-2">
            <div className="rounded-lg border border-slate-100 bg-slate-50/70 p-3.5">
              <dt className="text-xs text-slate-500">File Name</dt>
              <dd className="mt-1 flex items-center gap-2 truncate font-medium text-slate-900">
                <FileSpreadsheet className="h-4 w-4 shrink-0 text-blue-600" aria-hidden="true" />
                <span className="truncate">{dataset.filename}</span>
              </dd>
            </div>
            <div className="rounded-lg border border-slate-100 bg-slate-50/70 p-3.5">
              <dt className="text-xs text-slate-500">Format &amp; Size</dt>
              <dd className="mt-1 font-medium text-slate-900">
                {dataset.file_type.toUpperCase()} · {formatFileSize(dataset.file_size_bytes)}
              </dd>
            </div>
            {dataset.selected_sheet && (
              <div className="rounded-lg border border-slate-100 bg-slate-50/70 p-3.5">
                <dt className="text-xs text-slate-500">Selected Worksheet</dt>
                <dd className="mt-1 font-medium text-slate-900">{dataset.selected_sheet}</dd>
              </div>
            )}
            {dataset.encoding && (
              <div className="rounded-lg border border-slate-100 bg-slate-50/70 p-3.5">
                <dt className="text-xs text-slate-500">Detected Encoding &amp; Delimiter</dt>
                <dd className="mt-1 font-mono text-xs text-slate-800">
                  {dataset.encoding} ·{' '}
                  {dataset.delimiter === '\t'
                    ? 'tab (\\t)'
                    : dataset.delimiter === ';'
                      ? 'semicolon (;)'
                      : 'comma (,)'}
                </dd>
              </div>
            )}
          </dl>

          {dataset.notes.length > 0 && (
            <ul className="mt-4 space-y-2 border-t border-slate-100 pt-4 text-xs text-slate-600">
              {dataset.notes.map((note) => (
                <li key={note} className="flex items-start gap-2">
                  <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-blue-600" aria-hidden="true" />
                  <span>{note}</span>
                </li>
              ))}
            </ul>
          )}
        </SectionCard>

        <SectionCard
          title="Quick Diagnostics"
          description="Summary of detected roles and data-quality flags."
        >
          <div className="space-y-4">
            <div className="flex flex-wrap gap-2">
              {Array.from(roleCounts.entries()).map(([role, count]) => (
                <Badge key={role} variant="default">
                  {ROLE_LABELS[role]}: {count}
                </Badge>
              ))}
            </div>

            <div className="space-y-2 border-t border-slate-100 pt-4 text-sm">
              <div className="flex items-center justify-between">
                <span className="text-slate-600">Quality warnings</span>
                <Badge variant={warningCount > 0 ? 'warning' : 'success'}>{warningCount}</Badge>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-slate-600">Review recommendations</span>
                <Badge variant={recommendationCount > 0 ? 'brand' : 'default'}>
                  {recommendationCount}
                </Badge>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-slate-600">Empty rows / columns</span>
                <span className="font-mono text-xs text-slate-800">
                  {quality.empty_row_count} / {quality.empty_column_count}
                </span>
              </div>
            </div>

            <div className="flex flex-col gap-2 pt-2">
              <Button variant="secondary" size="sm" onClick={() => onSelectTab('columns')}>
                Inspect columns &amp; roles
              </Button>
              <Button variant="secondary" size="sm" onClick={() => onSelectTab('quality')}>
                <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
                Open data quality report
              </Button>
              <Button variant="ghost" size="sm" onClick={() => onSelectTab('preview')}>
                Browse data preview
              </Button>
            </div>
          </div>
        </SectionCard>
      </div>
    </div>
  );
}
