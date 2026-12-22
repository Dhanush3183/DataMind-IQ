import type { ColumnRole, FileType, InferredColumnType, QualityStatus, RecommendationSeverity } from '@/types/dataset';
import { UPLOAD_LIMITS } from '@/utils/constants';

export function formatFileSize(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes < 0) return '—';
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function formatNumber(value: number | null | undefined, maximumFractionDigits = 2): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return '—';
  return new Intl.NumberFormat(undefined, { maximumFractionDigits }).format(value);
}

export function formatPercentage(value: number | null | undefined): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return 'N/A';
  return `${value.toFixed(2)}%`;
}

export function getFileExtension(filename: string): string {
  const dotIndex = filename.lastIndexOf('.');
  if (dotIndex < 0) return '';
  return filename.slice(dotIndex).toLowerCase();
}

export function validateClientFile(file: File): { valid: true; fileType: FileType } | { valid: false; error: string } {
  const ext = getFileExtension(file.name);
  if (ext !== '.csv' && ext !== '.xlsx') {
    return {
      valid: false,
      error: `Unsupported file format "${ext || 'unknown'}". Please select a standard CSV (.csv) or Excel (.xlsx) file.`,
    };
  }

  if (file.size === 0) {
    return {
      valid: false,
      error: 'The selected file is empty. Please choose a file containing data.',
    };
  }

  if (file.size > UPLOAD_LIMITS.maxFileSizeBytes) {
    return {
      valid: false,
      error: `File size (${formatFileSize(file.size)}) exceeds the maximum limit of ${UPLOAD_LIMITS.maxFileSizeMb} MB.`,
    };
  }

  return {
    valid: true,
    fileType: ext === '.xlsx' ? 'xlsx' : 'csv',
  };
}

export const INFERRED_TYPE_LABELS: Record<InferredColumnType, string> = {
  numeric: 'Numeric',
  categorical: 'Categorical',
  datetime: 'Date',
  boolean: 'Boolean',
  text: 'Text',
  identifier: 'Identifier',
  mixed: 'Mixed',
  empty: 'Empty',
};

export const ROLE_LABELS: Record<ColumnRole, string> = {
  date: 'Date',
  measure: 'Measure',
  dimension: 'Dimension',
  identifier: 'Identifier',
  text: 'Text',
  ignore: 'Ignore',
  unknown: 'Unknown',
};

export const ALL_COLUMN_ROLES: readonly ColumnRole[] = [
  'date',
  'measure',
  'dimension',
  'identifier',
  'text',
  'ignore',
  'unknown',
] as const;

export const QUALITY_STATUS_LABELS: Record<QualityStatus, string> = {
  good: 'Good',
  warning: 'Warning',
  needs_review: 'Needs review',
  not_applicable: 'Not applicable',
};

export const SEVERITY_LABELS: Record<RecommendationSeverity, string> = {
  info: 'Info',
  warning: 'Warning',
  needs_review: 'Needs review',
};

export function qualityStatusBadgeVariant(
  status: QualityStatus,
): 'success' | 'warning' | 'danger' | 'default' {
  switch (status) {
    case 'good':
      return 'success';
    case 'warning':
      return 'warning';
    case 'needs_review':
      return 'danger';
    default:
      return 'default';
  }
}
