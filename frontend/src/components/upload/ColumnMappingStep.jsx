import React from 'react';
import { ArrowRight, CheckCircle2, Table2 } from 'lucide-react';
import Card from '../ui/Card';
import Badge from '../ui/Badge';
import Button from '../ui/Button';

const FIELD_DESCRIPTIONS = {
  InvoiceNo: 'Invoice or order identifier (C-prefix indicates cancellation)',
  StockCode: 'Product SKU or item identifier',
  Description: 'Product name or item description',
  Quantity: 'Units sold or returned',
  InvoiceDate: 'Transaction timestamp or date',
  UnitPrice: 'Price per single unit',
  CustomerID: 'Customer identifier (missing handled separately as guest)',
  Country: 'Country or sales region',
};

export default function ColumnMappingStep({
  uploadMeta,
  mapping,
  onChangeMapping,
  onRunAnalysis,
  isAnalyzing,
  onReset,
}) {
  const detectedColumns = uploadMeta?.detected_columns || [];
  const standardFields = uploadMeta?.standard_fields || [];
  const requiredFields = uploadMeta?.required_fields || [];
  const rawPreview = uploadMeta?.raw_preview || [];

  const getSampleValue = (sourceCol) => {
    if (!sourceCol || rawPreview.length === 0) return '--';
    for (const row of rawPreview) {
      const val = row[sourceCol];
      if (val !== null && val !== undefined && String(val).trim() !== '') {
        return String(val);
      }
    }
    return 'Empty in sample';
  };

  const missingRequired = requiredFields.filter((f) => !mapping[f]);

  return (
    <div className="space-y-6">
      <Card
        title="Map Columns to Standard Retail Schema"
        subtitle={`${uploadMeta.file_name} • ${uploadMeta.total_rows.toLocaleString()} rows detected across ${detectedColumns.length} columns`}
        action={<Badge variant="indigo">Step 2 of 4</Badge>}
      >
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-[#E2E8F0] text-left text-xs">
            <thead className="bg-[#F8FAFC] text-[11px] font-semibold uppercase tracking-wider text-[#64748B]">
              <tr>
                <th className="px-4 py-3">Standard Field</th>
                <th className="px-4 py-3">Requirement</th>
                <th className="px-4 py-3">Source File Column</th>
                <th className="px-4 py-3">Sample Value</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 bg-white">
              {standardFields.map((stdField) => {
                const isRequired = requiredFields.includes(stdField);
                const selectedSource = mapping[stdField] || '';
                const isMapped = Boolean(selectedSource);

                return (
                  <tr key={stdField} className="hover:bg-slate-50/70">
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-2">
                        <CheckCircle2
                          className={`h-4 w-4 shrink-0 ${
                            isMapped ? 'text-emerald-600' : 'text-slate-300'
                          }`}
                        />
                        <div>
                          <p className="font-semibold text-[#111827]">
                            {stdField}
                          </p>
                          <p className="text-[11px] text-[#64748B]">
                            {FIELD_DESCRIPTIONS[stdField]}
                          </p>
                        </div>
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      <Badge variant={isRequired ? 'indigo' : 'neutral'}>
                        {isRequired ? 'Required' : 'Optional'}
                      </Badge>
                    </td>
                    <td className="px-4 py-3">
                      <select
                        aria-label={`Map column for ${stdField}`}
                        value={selectedSource}
                        onChange={(e) =>
                          onChangeMapping(stdField, e.target.value || null)
                        }
                        className="w-full min-w-[180px] rounded-lg border border-[#E2E8F0] bg-white px-3 py-1.5 text-xs text-[#111827] focus:border-[#6366F1] focus:outline-none focus:ring-2 focus:ring-[#6366F1]/20"
                      >
                        <option value="">-- Not Mapped --</option>
                        {detectedColumns.map((col) => (
                          <option key={col} value={col}>
                            {col}
                          </option>
                        ))}
                      </select>
                    </td>
                    <td className="max-w-[200px] truncate px-4 py-3 font-mono text-[11px] text-[#64748B]">
                      {getSampleValue(selectedSource)}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>

        <div className="mt-5 flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-4">
          <div className="text-xs text-[#64748B]">
            {missingRequired.length > 0 ? (
              <span className="font-medium text-rose-600">
                Map required fields to continue: {missingRequired.join(', ')}
              </span>
            ) : (
              <span>All required transaction fields are mapped.</span>
            )}
          </div>
          <div className="flex items-center gap-2">
            <Button variant="secondary" size="sm" onClick={onReset}>
              Upload Another File
            </Button>
            <Button
              variant="primary"
              size="sm"
              loading={isAnalyzing}
              disabled={missingRequired.length > 0}
              onClick={onRunAnalysis}
            >
              <span>Generate Data Quality Report</span>
              {!isAnalyzing && <ArrowRight className="h-4 w-4" />}
            </Button>
          </div>
        </div>
      </Card>

      {/* Raw Preview Table */}
      <Card
        title="Original File Data Preview"
        subtitle="First rows exactly as read from your uploaded file (preserved untouched)"
        action={
          <Badge variant="neutral">
            <Table2 className="h-3 w-3" />
            <span>Showing {rawPreview.length} rows</span>
          </Badge>
        }
      >
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-[#E2E8F0] text-left text-xs">
            <thead className="bg-[#F8FAFC] text-[11px] font-semibold uppercase tracking-wider text-[#64748B]">
              <tr>
                {detectedColumns.map((col) => (
                  <th key={col} className="whitespace-nowrap px-3 py-2.5">
                    {col}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 bg-white">
              {rawPreview.map((row, idx) => (
                <tr key={idx} className="hover:bg-slate-50/70">
                  {detectedColumns.map((col) => (
                    <td
                      key={col}
                      className="max-w-[220px] truncate whitespace-nowrap px-3 py-2 text-[#111827]"
                    >
                      {row[col] !== null && row[col] !== undefined
                        ? String(row[col])
                        : <span className="text-slate-300">null</span>}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}
