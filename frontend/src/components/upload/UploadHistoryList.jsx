import React from 'react';
import { Download, Eye, FileSpreadsheet } from 'lucide-react';
import Card from '../ui/Card';
import Badge from '../ui/Badge';
import Button from '../ui/Button';
import { Skeleton } from '../ui/Skeleton';

function getStatusBadge(status) {
  if (status === 'completed') return 'success';
  if (status === 'analyzed') return 'indigo';
  if (status === 'uploaded') return 'info';
  if (status === 'failed') return 'danger';
  return 'neutral';
}

export default function UploadHistoryList({
  history,
  isLoading,
  onInspectUpload,
  onDownloadOriginal,
}) {
  return (
    <Card
      title="Upload History"
      subtitle="Business-scoped dataset ingestion & cleaning audit trail stored in MySQL"
      action={<Badge variant="neutral">{history.length} Uploads</Badge>}
    >
      {isLoading ? (
        <div className="space-y-2.5">
          <Skeleton className="h-10 w-full" />
          <Skeleton className="h-10 w-full" />
        </div>
      ) : history.length === 0 ? (
        <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-[#E2E8F0] bg-[#F8FAFC] px-6 py-8 text-center">
          <FileSpreadsheet className="mb-2 h-6 w-6 text-slate-400" />
          <p className="text-sm font-semibold text-[#111827]">
            No datasets uploaded yet
          </p>
          <p className="mt-1 max-w-sm text-xs text-[#64748B]">
            Upload a CSV, XLSX, or XLS retail transaction file above to inspect
            data quality and prepare clean analytics records.
          </p>
        </div>
      ) : (
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-[#E2E8F0] text-left text-xs">
            <thead className="bg-[#F8FAFC] text-[11px] font-semibold uppercase tracking-wider text-[#64748B]">
              <tr>
                <th className="px-3.5 py-2.5">File Name</th>
                <th className="px-3.5 py-2.5">Status</th>
                <th className="px-3.5 py-2.5">Total Rows</th>
                <th className="px-3.5 py-2.5">Ordinary Sales</th>
                <th className="px-3.5 py-2.5">Cancellations</th>
                <th className="px-3.5 py-2.5">Quarantined</th>
                <th className="px-3.5 py-2.5">Uploaded</th>
                <th className="px-3.5 py-2.5 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 bg-white">
              {history.map((item) => (
                <tr key={item.id} className="hover:bg-slate-50/70">
                  <td className="max-w-[200px] truncate px-3.5 py-3 font-medium text-[#111827]">
                    {item.file_name}
                  </td>
                  <td className="px-3.5 py-3">
                    <Badge variant={getStatusBadge(item.upload_status)}>
                      {item.upload_status}
                    </Badge>
                  </td>
                  <td className="px-3.5 py-3 font-mono text-[#111827]">
                    {item.total_rows.toLocaleString()}
                  </td>
                  <td className="px-3.5 py-3 font-mono text-emerald-700">
                    {item.ordinary_sales_rows.toLocaleString()}
                  </td>
                  <td className="px-3.5 py-3 font-mono text-amber-700">
                    {item.cancellation_rows.toLocaleString()}
                  </td>
                  <td className="px-3.5 py-3 font-mono text-rose-700">
                    {item.quarantined_rows.toLocaleString()}
                  </td>
                  <td className="whitespace-nowrap px-3.5 py-3 text-[#64748B]">
                    {new Date(item.created_at).toLocaleString()}
                  </td>
                  <td className="px-3.5 py-3 text-right">
                    <div className="inline-flex items-center gap-1.5">
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={() => onInspectUpload(item.id)}
                      >
                        <Eye className="h-3.5 w-3.5" />
                        <span>
                          {item.upload_status === 'completed' ? 'Inspect' : 'Resume'}
                        </span>
                      </Button>
                      <button
                        type="button"
                        onClick={() =>
                          onDownloadOriginal(item.id, item.file_name)
                        }
                        title="Download original file"
                        aria-label={`Download ${item.file_name}`}
                        className="rounded-lg border border-[#E2E8F0] p-1.5 text-[#64748B] hover:bg-slate-100 hover:text-[#111827]"
                      >
                        <Download className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Card>
  );
}
