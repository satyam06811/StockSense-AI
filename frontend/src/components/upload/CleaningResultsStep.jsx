import React, { useEffect, useState } from 'react';
import {
  CheckCircle2,
  ClipboardList,
  Download,
  RefreshCw,
  Table2,
} from 'lucide-react';
import Card from '../ui/Card';
import Badge from '../ui/Badge';
import Button from '../ui/Button';
import {
  downloadOriginalDataset,
  fetchUploadRecords,
} from '../../services/uploadService';
import { useToast } from '../../context/ToastContext';

const STATUS_FILTERS = [
  { value: '', label: 'All Cleaned' },
  { value: 'ordinary_sale', label: 'Ordinary Sales' },
  { value: 'cancellation', label: 'Cancellations' },
  { value: 'quarantined', label: 'Quarantined' },
  { value: 'duplicate_flagged', label: 'Duplicates' },
];

function statusBadgeVariant(status) {
  if (status === 'ordinary_sale') return 'success';
  if (status === 'cancellation') return 'warning';
  if (status === 'quarantined') return 'danger';
  if (status === 'duplicate_flagged') return 'info';
  return 'neutral';
}

export default function CleaningResultsStep({
  businessId,
  uploadId,
  fileName,
  summary,
  cleaningLog,
  onStartNewUpload,
}) {
  const { addToast } = useToast();
  const [datasetView, setDatasetView] = useState('cleaned'); // 'cleaned' | 'raw'
  const [recordStatus, setRecordStatus] = useState('');
  const [recordsPayload, setRecordsPayload] = useState(null);
  const [offset, setOffset] = useState(0);
  const [loadingRecords, setLoadingRecords] = useState(false);
  const [downloading, setDownloading] = useState(false);

  const limit = 15;

  useEffect(() => {
    let active = true;
    setLoadingRecords(true);
    fetchUploadRecords(businessId, uploadId, {
      dataset: datasetView,
      recordStatus,
      limit,
      offset,
    })
      .then((data) => {
        if (active) setRecordsPayload(data);
      })
      .catch(() => {
        if (active) setRecordsPayload(null);
      })
      .finally(() => {
        if (active) setLoadingRecords(false);
      });

    return () => {
      active = false;
    };
  }, [businessId, uploadId, datasetView, recordStatus, offset]);

  const handleDownloadOriginal = async () => {
    setDownloading(true);
    try {
      await downloadOriginalDataset(businessId, uploadId, fileName);
      addToast({
        title: 'Download started',
        description: `Downloaded untouched original file ${fileName}.`,
        variant: 'success',
      });
    } catch {
      addToast({
        title: 'Download failed',
        description: 'Could not download the original file.',
        variant: 'error',
      });
    } finally {
      setDownloading(false);
    }
  };

  const rows = recordsPayload?.records || [];
  const totalCount = recordsPayload?.total_count || 0;
  const rawColumns =
    datasetView === 'raw' && rows.length > 0
      ? Object.keys(rows[0]).filter((k) => k !== 'row_number')
      : [];

  return (
    <div className="space-y-6">
      {/* Execution Summary */}
      <Card
        title={`Processing Complete: ${fileName}`}
        subtitle="Original uploaded rows preserved separately from cleaned retail transactions"
        action={
          <div className="flex flex-wrap items-center gap-2">
            <Button
              variant="secondary"
              size="sm"
              loading={downloading}
              onClick={handleDownloadOriginal}
            >
              {!downloading && <Download className="h-3.5 w-3.5" />}
              <span>Download Original</span>
            </Button>
            <Button variant="primary" size="sm" onClick={onStartNewUpload}>
              <RefreshCw className="h-3.5 w-3.5" />
              <span>New Upload</span>
            </Button>
          </div>
        }
      >
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
          <div className="rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-3">
            <p className="text-[11px] font-medium text-[#64748B]">Total Raw</p>
            <p className="mt-1 text-lg font-bold text-[#111827]">
              {(summary?.total_rows ?? 0).toLocaleString()}
            </p>
          </div>
          <div className="rounded-lg border border-emerald-200 bg-emerald-50/60 p-3">
            <p className="text-[11px] font-medium text-emerald-700">
              Ordinary Sales
            </p>
            <p className="mt-1 text-lg font-bold text-emerald-900">
              {(summary?.ordinary_sales_rows ?? 0).toLocaleString()}
            </p>
          </div>
          <div className="rounded-lg border border-amber-200 bg-amber-50/60 p-3">
            <p className="text-[11px] font-medium text-amber-800">
              Cancellations
            </p>
            <p className="mt-1 text-lg font-bold text-amber-950">
              {(summary?.cancellation_rows ?? 0).toLocaleString()}
            </p>
          </div>
          <div className="rounded-lg border border-rose-200 bg-rose-50/60 p-3">
            <p className="text-[11px] font-medium text-rose-700">Quarantined</p>
            <p className="mt-1 text-lg font-bold text-rose-900">
              {(summary?.quarantined_rows ?? 0).toLocaleString()}
            </p>
          </div>
          <div className="rounded-lg border border-cyan-200 bg-cyan-50/60 p-3">
            <p className="text-[11px] font-medium text-cyan-800">Duplicates</p>
            <p className="mt-1 text-lg font-bold text-cyan-950">
              {(summary?.duplicate_rows ?? 0).toLocaleString()}
            </p>
          </div>
          <div className="rounded-lg border border-indigo-200 bg-indigo-50/60 p-3">
            <p className="text-[11px] font-medium text-[#6366F1]">
              Guest / Null ID
            </p>
            <p className="mt-1 text-lg font-bold text-[#111827]">
              {(summary?.missing_customer_rows ?? 0).toLocaleString()}
            </p>
          </div>
        </div>
      </Card>

      {/* Cleaning Audit Log */}
      <Card
        title="Cleaning Transformation Log"
        subtitle="Complete audit trail of all applied data preparation rules"
        action={
          <Badge variant="success">
            <ClipboardList className="h-3 w-3" />
            <span>{cleaningLog?.length || 0} Steps Documented</span>
          </Badge>
        }
      >
        <div className="space-y-2.5">
          {(cleaningLog || []).map((entry, idx) => (
            <div
              key={`${entry.step}-${idx}`}
              className="flex flex-col justify-between gap-2 rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] px-4 py-3 sm:flex-row sm:items-center"
            >
              <div className="flex items-start gap-2.5">
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />
                <div>
                  <p className="text-xs font-semibold text-[#111827]">
                    {entry.step}
                  </p>
                  <p className="mt-0.5 text-xs text-[#64748B]">
                    {entry.action_taken}
                  </p>
                  <p className="mt-0.5 text-[11px] text-slate-500">
                    Rationale: {entry.rationale}
                  </p>
                </div>
              </div>
              <Badge variant="neutral" className="shrink-0 self-start sm:self-center">
                {entry.affected_rows} rows
              </Badge>
            </div>
          ))}
        </div>
      </Card>

      {/* Separate Original vs Processed Records Explorer */}
      <Card
        title="Original vs. Processed Records Explorer"
        subtitle="Inspect immutable raw_transactions separately from categorized cleaned_transactions"
        action={
          <div className="flex items-center gap-1.5 rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-1">
            <button
              type="button"
              onClick={() => {
                setDatasetView('cleaned');
                setOffset(0);
              }}
              className={`rounded-md px-3 py-1 text-xs font-medium transition-colors ${
                datasetView === 'cleaned'
                  ? 'bg-white text-[#111827] shadow-card'
                  : 'text-[#64748B] hover:text-[#111827]'
              }`}
            >
              Processed Data
            </button>
            <button
              type="button"
              onClick={() => {
                setDatasetView('raw');
                setOffset(0);
              }}
              className={`rounded-md px-3 py-1 text-xs font-medium transition-colors ${
                datasetView === 'raw'
                  ? 'bg-white text-[#111827] shadow-card'
                  : 'text-[#64748B] hover:text-[#111827]'
              }`}
            >
              Original Raw Data
            </button>
          </div>
        }
      >
        {datasetView === 'cleaned' && (
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap gap-1.5">
              {STATUS_FILTERS.map((f) => (
                <button
                  key={f.value}
                  type="button"
                  onClick={() => {
                    setRecordStatus(f.value);
                    setOffset(0);
                  }}
                  className={`rounded-lg border px-2.5 py-1 text-xs font-medium transition-colors ${
                    recordStatus === f.value
                      ? 'border-[#6366F1] bg-indigo-50 text-[#6366F1]'
                      : 'border-[#E2E8F0] bg-white text-[#64748B] hover:bg-slate-50'
                  }`}
                >
                  {f.label}
                </button>
              ))}
            </div>
            <span className="text-xs text-[#64748B]">
              {totalCount.toLocaleString()} matching records
            </span>
          </div>
        )}

        {loadingRecords ? (
          <p className="py-8 text-center text-xs text-[#64748B]">
            Loading records...
          </p>
        ) : rows.length === 0 ? (
          <div className="flex items-center justify-center gap-2 rounded-lg border border-dashed border-[#E2E8F0] bg-[#F8FAFC] py-8 text-xs text-[#64748B]">
            <Table2 className="h-4 w-4 text-slate-400" />
            <span>No records match the current filter.</span>
          </div>
        ) : datasetView === 'cleaned' ? (
          <div className="overflow-x-auto rounded-lg border border-[#E2E8F0]">
            <table className="min-w-full divide-y divide-[#E2E8F0] text-left text-xs">
              <thead className="bg-[#F8FAFC] text-[11px] font-semibold uppercase text-[#64748B]">
                <tr>
                  <th className="px-3 py-2.5">Row</th>
                  <th className="px-3 py-2.5">Status</th>
                  <th className="px-3 py-2.5">InvoiceNo</th>
                  <th className="px-3 py-2.5">StockCode</th>
                  <th className="px-3 py-2.5">Description</th>
                  <th className="px-3 py-2.5">Qty</th>
                  <th className="px-3 py-2.5">UnitPrice</th>
                  <th className="px-3 py-2.5">CustomerID</th>
                  <th className="px-3 py-2.5">Audit Flags</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 bg-white">
                {rows.map((r) => (
                  <tr key={r.id} className="hover:bg-slate-50/70">
                    <td className="px-3 py-2 font-mono text-[#64748B]">
                      {r.raw_row_number}
                    </td>
                    <td className="px-3 py-2">
                      <Badge variant={statusBadgeVariant(r.record_status)}>
                        {r.record_status}
                      </Badge>
                    </td>
                    <td className="px-3 py-2 font-medium text-[#111827]">
                      {r.InvoiceNo ?? '--'}
                    </td>
                    <td className="px-3 py-2 text-[#111827]">
                      {r.StockCode ?? '--'}
                    </td>
                    <td className="max-w-[160px] truncate px-3 py-2 text-[#64748B]">
                      {r.Description ?? '--'}
                    </td>
                    <td className="px-3 py-2 font-mono text-[#111827]">
                      {r.Quantity ?? '--'}
                    </td>
                    <td className="px-3 py-2 font-mono text-[#111827]">
                      {r.UnitPrice !== null && r.UnitPrice !== undefined
                        ? r.UnitPrice.toFixed(2)
                        : '--'}
                    </td>
                    <td className="px-3 py-2 text-[#64748B]">
                      {r.CustomerID ?? 'NULL'}
                    </td>
                    <td className="px-3 py-2">
                      {r.issue_flags?.length > 0 ? (
                        <span className="font-mono text-[11px] text-[#64748B]">
                          {r.issue_flags.join(', ')}
                        </span>
                      ) : (
                        <span className="text-[11px] text-emerald-600">clean</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="overflow-x-auto rounded-lg border border-[#E2E8F0]">
            <table className="min-w-full divide-y divide-[#E2E8F0] text-left text-xs">
              <thead className="bg-[#F8FAFC] text-[11px] font-semibold uppercase text-[#64748B]">
                <tr>
                  <th className="px-3 py-2.5">Raw Row #</th>
                  {rawColumns.map((col) => (
                    <th key={col} className="whitespace-nowrap px-3 py-2.5">
                      {col}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 bg-white">
                {rows.map((r) => (
                  <tr key={r.row_number} className="hover:bg-slate-50/70">
                    <td className="px-3 py-2 font-mono text-[#64748B]">
                      {r.row_number}
                    </td>
                    {rawColumns.map((col) => (
                      <td
                        key={col}
                        className="max-w-[200px] truncate whitespace-nowrap px-3 py-2 text-[#111827]"
                      >
                        {r[col] !== null && r[col] !== undefined
                          ? String(r[col])
                          : <span className="text-slate-300">null</span>}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {/* Pagination */}
        {totalCount > limit && (
          <div className="mt-4 flex items-center justify-between text-xs text-[#64748B]">
            <span>
              Showing {offset + 1}–{Math.min(offset + limit, totalCount)} of{' '}
              {totalCount.toLocaleString()}
            </span>
            <div className="flex gap-2">
              <Button
                variant="secondary"
                size="sm"
                disabled={offset === 0}
                onClick={() => setOffset((prev) => Math.max(0, prev - limit))}
              >
                Previous
              </Button>
              <Button
                variant="secondary"
                size="sm"
                disabled={offset + limit >= totalCount}
                onClick={() => setOffset((prev) => prev + limit)}
              >
                Next
              </Button>
            </div>
          </div>
        )}
      </Card>
    </div>
  );
}
