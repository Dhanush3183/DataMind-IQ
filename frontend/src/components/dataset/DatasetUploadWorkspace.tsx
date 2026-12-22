import { useCallback, useRef, useState, type ChangeEvent, type DragEvent } from 'react';
import {
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  FileSpreadsheet,
  Loader2,
  RefreshCw,
  Table2,
  Trash2,
  UploadCloud,
} from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { ConfirmDialog } from '@/components/common/ConfirmDialog';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { useSession } from '@/hooks/useSession';
import { cn } from '@/utils/cn';
import { UPLOAD_LIMITS } from '@/utils/constants';
import { formatFileSize, formatNumber, formatPercentage } from '@/utils/format';

export function DatasetUploadWorkspace() {
  const navigate = useNavigate();
  const {
    session,
    selectFile,
    removeSelectedFile,
    submitForProfiling,
    replaceActiveDataset,
  } = useSession();

  const fileInputRef = useRef<HTMLInputElement>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [chosenSheet, setChosenSheet] = useState('');
  const [replaceDialogOpen, setReplaceDialogOpen] = useState(false);

  const openFilePicker = useCallback(() => {
    if (session.isProfiling) return;
    if (fileInputRef.current) {
      fileInputRef.current.value = '';
      fileInputRef.current.click();
    }
  }, [session.isProfiling]);

  const handlePickedFile = useCallback(
    (file: File | undefined) => {
      if (!file) return;
      setChosenSheet('');
      selectFile(file);
    },
    [selectFile],
  );

  const handleFileChange = (event: ChangeEvent<HTMLInputElement>) => {
    handlePickedFile(event.target.files?.[0]);
  };

  const handleDragOver = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    event.stopPropagation();
    if (!session.isProfiling && !isDragging) {
      setIsDragging(true);
    }
  };

  const handleDragLeave = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    event.stopPropagation();
    if (!event.currentTarget.contains(event.relatedTarget as Node | null)) {
      setIsDragging(false);
    }
  };

  const handleDrop = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    event.stopPropagation();
    setIsDragging(false);
    if (session.isProfiling) return;
    const droppedFile = event.dataTransfer.files?.[0];
    handlePickedFile(droppedFile);
  };

  const handleAnalyzeClick = async () => {
    await submitForProfiling({
      onSuccess: () => {
        navigate('/analysis');
      },
    });
  };

  const handleSheetSubmit = async () => {
    if (!chosenSheet) return;
    await submitForProfiling({
      sheetName: chosenSheet,
      onSuccess: () => {
        navigate('/analysis');
      },
    });
  };

  const handleConfirmReplace = () => {
    setReplaceDialogOpen(false);
    setChosenSheet('');
    replaceActiveDataset();
  };

  const hiddenInput = (
    <input
      ref={fileInputRef}
      type="file"
      accept=".csv,.xlsx"
      onChange={handleFileChange}
      aria-label="Choose CSV or Excel file"
      className="sr-only"
    />
  );

  // State F — Profile ready summary
  if (session.uploadStatus === 'ready' && session.datasetProfile) {
    const { dataset, overview } = session.datasetProfile;
    return (
      <>
        {hiddenInput}
      <div
        role="status"
        aria-live="polite"
        className="rounded-2xl border border-[#C4DDD5] bg-white p-6 shadow-card sm:p-8"
      >
        <div className="flex flex-col gap-5 lg:flex-row lg:items-center lg:justify-between">
          <div className="flex items-start gap-4">
            <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl border border-[#C6E2D3] bg-[#EAF5EF] text-[#2A7456]">
              <CheckCircle2 className="h-6 w-6" aria-hidden="true" />
            </div>
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge variant="success">Dataset ready</Badge>
                  <Badge variant="default">{dataset.file_type.toUpperCase()}</Badge>
                  {dataset.selected_sheet && (
                    <Badge variant="brand">Sheet: {dataset.selected_sheet}</Badge>
                  )}
                </div>
                <h2
                  id="dataset-workspace-heading"
                  className="mt-2 truncate text-lg font-semibold tracking-tight text-slate-900"
                >
                  {dataset.filename}
                </h2>
                <p className="mt-1 text-sm text-slate-600">
                  {formatNumber(dataset.row_count, 0)} rows · {formatNumber(dataset.column_count, 0)}{' '}
                  columns · Completeness {formatPercentage(overview.completeness_percentage)} ·{' '}
                  {formatFileSize(dataset.file_size_bytes)}
                </p>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2.5">
              <Button variant="secondary" onClick={() => setReplaceDialogOpen(true)}>
                Upload another file
              </Button>
              <Button variant="analytics" onClick={() => navigate('/analysis')}>
                Open Data Analysis
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Button>
            </div>
          </div>
        </div>

        <ConfirmDialog
          open={replaceDialogOpen}
          title="Replace active dataset?"
          description="Uploading a different file clears the current dataset, profile, preview, and any manual column-role mappings in memory."
          confirmLabel="Replace dataset"
          onCancel={() => setReplaceDialogOpen(false)}
          onConfirm={handleConfirmReplace}
        />
      </>
    );
  }

  // State D — Excel worksheet selection required
  if (session.uploadStatus === 'sheet_selection_required') {
    return (
      <>
        {hiddenInput}
        <div className="rounded-2xl border border-[#C4DDD5] bg-white p-6 shadow-card sm:p-8">
          <div className="flex items-start gap-3.5">
            <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border border-[#C4DDD5] bg-[#E8F3EF] text-[#28685D]">
              <Table2 className="h-5 w-5" aria-hidden="true" />
            </div>
            <div className="min-w-0 flex-1">
              <Badge variant="brand">Worksheet selection required</Badge>
              <h2
                id="dataset-workspace-heading"
                className="mt-2 text-lg font-semibold tracking-tight text-slate-900"
              >
                Choose a worksheet from {session.filename}
              </h2>
              <p className="mt-1 text-sm text-slate-600">
                This Excel workbook contains {session.availableSheets.length} usable worksheets.
                Select which sheet you want to profile. Formulas are not recalculated; cached cell
                values are used.
              </p>

              <fieldset className="mt-5">
                <legend className="sr-only">Available worksheets</legend>
                <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
                  {session.availableSheets.map((sheet) => {
                    const selected = chosenSheet === sheet;
                    return (
                      <label
                        key={sheet}
                        className={cn(
                          'flex cursor-pointer items-center gap-3 rounded-xl border px-4 py-3 text-sm font-medium transition-colors',
                          selected
                            ? 'border-[#28685D] bg-[#E8F3EF] text-[#20574F]'
                            : 'border-[#E9E5DC] bg-[#FAF9F6] text-[#3D4A45] hover:border-[#C4DDD5] hover:bg-[#F4F1EA]/70',
                        )}
                      >
                        <input
                          type="radio"
                          name="excel-sheet"
                          value={sheet}
                          checked={selected}
                          onChange={() => setChosenSheet(sheet)}
                          className="h-4 w-4 accent-[#28685D]"
                        />
                        <span className="truncate">{sheet}</span>
                      </label>
                    );
                  })}
                </div>
              </fieldset>

              {session.emptySheets.length > 0 && (
                <p className="mt-3 text-xs text-slate-500">
                  Empty worksheet(s) excluded: {session.emptySheets.join(', ')}.
                </p>
              )}

              <div className="mt-6 flex flex-wrap items-center gap-2.5">
                <Button onClick={() => void handleSheetSubmit()} disabled={!chosenSheet || session.isProfiling}>
                  {session.isProfiling ? (
                    <>
                      <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                      Profiling sheet...
                    </>
                  ) : (
                    <>
                      Profile selected worksheet
                      <ArrowRight className="h-4 w-4" aria-hidden="true" />
                    </>
                  )}
                </Button>
                <Button variant="secondary" onClick={removeSelectedFile} disabled={session.isProfiling}>
                  Choose a different file
                </Button>
              </div>
            </div>
          </div>
        </div>
      </>
    );
  }

  // State C / E — Uploading or processing (indeterminate, no fake percentages)
  if (session.uploadStatus === 'uploading' || session.uploadStatus === 'processing') {
    const isProcessing = session.uploadStatus === 'processing';
    return (
      <>
        {hiddenInput}
        <div
          role="status"
          aria-live="polite"
          className="flex flex-col items-center justify-center rounded-2xl border border-[#C4DDD5] bg-white px-6 py-12 text-center shadow-card sm:px-10"
        >
          <div className="mb-4 flex h-13 w-13 items-center justify-center rounded-2xl border border-[#C4DDD5] bg-[#E8F3EF] text-[#28685D]">
            <Loader2 className="h-6 w-6 animate-spin" aria-hidden="true" />
          </div>
          <h2 id="dataset-workspace-heading" className="text-lg font-semibold text-slate-900">
            {isProcessing ? 'Profiling worksheet...' : 'Uploading & profiling dataset...'}
          </h2>
          <p className="mt-1.5 max-w-md text-sm text-slate-600">
            {session.filename}
            {session.selectedSheet ? ` · Sheet: ${session.selectedSheet}` : ''}. Processing happens
            in memory on the Python backend with no permanent file storage.
          </p>
          <div className="mt-6 h-1.5 w-full max-w-xs overflow-hidden rounded-full bg-[#F4F1EA]">
            <div className="h-full w-1/2 animate-pulse rounded-full bg-[#28685D]" />
          </div>
          <div className="mt-5">
            <Button variant="ghost" size="sm" onClick={removeSelectedFile}>
              Cancel request
            </Button>
          </div>
        </div>
      </>
    );
  }

  // State G — Validation or upload error
  if (session.uploadStatus === 'error') {
    return (
      <>
        {hiddenInput}
        <div
          role="alert"
          className="rounded-2xl border border-rose-200 bg-white p-6 shadow-card sm:p-8"
        >
          <div className="flex items-start gap-3.5">
            <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border border-rose-200 bg-rose-50 text-rose-600">
              <AlertCircle className="h-5 w-5" aria-hidden="true" />
            </div>
            <div className="min-w-0 flex-1">
              <h2 id="dataset-workspace-heading" className="text-base font-semibold text-slate-900">
                Could not process dataset
              </h2>
              {session.filename && (
                <p className="mt-0.5 text-xs font-medium text-slate-500">{session.filename}</p>
              )}
              <p className="mt-2 rounded-lg border border-rose-200 bg-rose-50/70 px-3.5 py-2.5 text-sm leading-relaxed text-rose-800">
                {session.errorMessage ?? 'An unexpected error occurred while reading the file.'}
              </p>
              <div className="mt-5 flex flex-wrap items-center gap-2.5">
                {session.selectedFile && (
                  <Button
                    onClick={() =>
                      void submitForProfiling({
                        onSuccess: () => navigate('/analysis'),
                      })
                    }
                  >
                    <RefreshCw className="h-4 w-4" aria-hidden="true" />
                    Retry
                  </Button>
                )}
                <Button variant="secondary" onClick={openFilePicker}>
                  Choose another file
                </Button>
                <Button variant="ghost" onClick={removeSelectedFile}>
                  Reset
                </Button>
              </div>
            </div>
          </div>
        </div>
      </>
    );
  }

  // State B — File selected, awaiting confirmation to upload & profile
  if (session.uploadStatus === 'file_selected' && session.selectedFile) {
    return (
      <>
        {hiddenInput}
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-card sm:p-8">
          <div className="flex flex-col gap-5 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex items-start gap-4">
              <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl border border-[#C4DDD5] bg-[#E8F3EF] text-[#28685D]">
                <FileSpreadsheet className="h-6 w-6" aria-hidden="true" />
              </div>
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge variant="brand">File selected</Badge>
                  <Badge variant="default">
                    {(session.fileType ?? 'file').toUpperCase()}
                  </Badge>
                  <span className="text-xs text-slate-500">
                    {formatFileSize(session.selectedFile.size)}
                  </span>
                </div>
                <h2
                  id="dataset-workspace-heading"
                  className="mt-2 truncate text-base font-semibold text-slate-900 sm:text-lg"
                >
                  {session.selectedFile.name}
                </h2>
                <p className="mt-1 text-xs text-slate-500">
                  Not yet processed. Click below to send this file to the FastAPI backend for
                  in-memory validation, profiling, and quality analysis.
                </p>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2.5">
              <Button variant="secondary" onClick={openFilePicker}>
                Change file
              </Button>
              <Button
                variant="ghost"
                size="icon"
                onClick={removeSelectedFile}
                aria-label="Remove selected file"
              >
                <Trash2 className="h-4 w-4 text-slate-500" aria-hidden="true" />
              </Button>
              <Button onClick={() => void handleAnalyzeClick()}>
                Validate &amp; profile
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Button>
            </div>
          </div>
        </div>
      </>
    );
  }

  // State A — Empty drag-and-drop upload area
  return (
    <>
      {hiddenInput}
      <div
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onDrop={handleDrop}
        className={cn(
          'rounded-2xl border-2 border-dashed bg-white p-8 text-center shadow-card transition-all duration-200 sm:p-12',
          isDragging
            ? 'border-[#28685D] bg-[#E8F3EF]/60 shadow-card-hover'
            : 'border-[#D8D2C5] hover:border-[#28685D]/50 hover:bg-[#FAF9F6]',
        )}
      >
        <div
          className={cn(
            'mx-auto mb-4 flex h-15 w-15 items-center justify-center rounded-2xl border transition-all duration-200',
            isDragging
              ? 'border-[#28685D]/30 bg-[#E8F3EF] text-[#28685D] scale-105'
              : 'border-[#C4DDD5] bg-[#E8F3EF]/70 text-[#28685D]',
          )}
        >
          <UploadCloud className="h-7 w-7" aria-hidden="true" />
        </div>

        <h2
          id="dataset-workspace-heading"
          className="text-lg font-semibold tracking-tight text-slate-900 sm:text-xl"
        >
          Start with your data
        </h2>
        <p className="mx-auto mt-2 max-w-xl text-sm leading-relaxed text-slate-600">
          Upload your CSV or Excel dataset to discover its structure, identify data-quality issues
          and prepare it for intelligent analysis.
        </p>

        <div className="mt-6 flex flex-wrap items-center justify-center gap-3">
          <Button size="lg" onClick={openFilePicker}>
            <UploadCloud className="h-4 w-4" aria-hidden="true" />
            Browse files
          </Button>
          <span className="text-xs text-slate-500">or drag and drop a file here</span>
        </div>

        <div className="mt-6 flex flex-wrap items-center justify-center gap-2 text-xs text-[#535D57]">
          <span className="inline-flex items-center gap-1.5 rounded-full border border-[#E9E5DC] bg-[#F8F5EF] px-3 py-1">
            <FileSpreadsheet className="h-3.5 w-3.5 text-[#28685D]" aria-hidden="true" />
            CSV (.csv) &amp; Excel (.xlsx)
          </span>
          <span className="inline-flex items-center gap-1.5 rounded-full border border-[#E9E5DC] bg-[#F8F5EF] px-3 py-1">
            Max {UPLOAD_LIMITS.maxFileSizeMb} MB
          </span>
          <span className="inline-flex items-center gap-1.5 rounded-full border border-[#E9E5DC] bg-[#F8F5EF] px-3 py-1">
            Up to {formatNumber(UPLOAD_LIMITS.maxRows, 0)} rows · {UPLOAD_LIMITS.maxColumns} columns
          </span>
          <span className="inline-flex items-center gap-1.5 rounded-full border border-[#C4DDD5] bg-[#E8F3EF] px-3 py-1 text-[#20574F]">
            In-memory only
          </span>
        </div>
      </div>
    </>
  );
}
