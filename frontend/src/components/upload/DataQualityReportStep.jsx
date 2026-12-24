import React, { useState } from 'react';
import {
  AlertTriangle,
  Ban,
  CalendarX,
  Copy,
  FileWarning,
  ShieldCheck,
  UserX,
} from 'lucide-react';
import Card from '../ui/Card';
import Badge from '../ui/Badge';
import Button from '../ui/Button';

const ANOMALY_TABS = [
  { id: 'cancellations', label: 'Cancellations (C-Prefix)' },
  { id: 'invalid_quantities', label: 'Invalid Quantities' },
  { id: 'invalid_prices', label: 'Invalid Prices' },
  { id: 'duplicates', label: 'Duplicates' },
  { id: 'missing_customer', label: 'Missing CustomerID' },
  { id: 'invalid_dates', label: 'Invalid Dates' },
];

export default function DataQualityReportStep({
  qualityReport,
  onProceedToDecisions,
  onBackToMapping,
}) {
  const [activeTab, setActiveTab] = useState('cancellations');

  const totalRows = qualityReport?.total_rows || 0;
  const usableRows = qualityReport?.usable_ordinary_sales_rows || 0;
  const qualityScore = qualityReport?.quality_score ?? 0;
  const missingValues = qualityReport?.missing_values || [];
  const duplicates = qualityReport?.duplicate_records || { count: 0, sample_rows: [] };
  const cancellations = qualityReport?.cancellation_invoices || { count: 0, sample_rows: [] };
  const invalidQuantities = qualityReport?.invalid_quantities || { total_flagged: 0, sample_rows: [] };
  const invalidPrices = qualityReport?.invalid_prices || { total_flagged: 0, sample_rows: [] };
  const invalidDates = qualityReport?.invalid_dates || { count: 0, sample_rows: [] };
  const missingCustomer = qualityReport?.missing_customer_id || { count: 0, percentage: 0, sample_rows: [] };

  const activeSampleRows =
    activeTab === 'cancellations'
      ? cancellations.sample_rows
      : activeTab === 'invalid_quantities'
        ? invalidQuantities.sample_rows
        : activeTab === 'invalid_prices'
          ? invalidPrices.sample_rows
          : activeTab === 'duplicates'
            ? duplicates.sample_rows
            : activeTab === 'missing_customer'
              ? missingCustomer.sample_rows
              : invalidDates.sample_rows;

  return (
    <div className="space-y-6">
      {/* Top Quality Metrics */}
      <Card
        title="Data Quality Diagnostic Report"
        subtitle="Audit findings prior to applying cleaning rules — no records have been removed"
        action={<Badge variant="indigo">Step 3 of 4</Badge>}
      >
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-4">
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium text-[#64748B]">
                Quality Readiness Score
              </span>
              <ShieldCheck className="h-4 w-4 text-[#6366F1]" />
            </div>
            <p className="mt-2 text-2xl font-bold text-[#111827]">
              {qualityScore}%
            </p>
            <p className="mt-1 text-[11px] text-[#64748B]">
              {usableRows.toLocaleString()} / {totalRows.toLocaleString()} clean
              ordinary sales
            </p>
          </div>

          <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-4">
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium text-[#64748B]">
                Cancellation Invoices
              </span>
              <Ban className="h-4 w-4 text-amber-600" />
            </div>
            <p className="mt-2 text-2xl font-bold text-[#111827]">
              {cancellations.count.toLocaleString()}
            </p>
            <p className="mt-1 text-[11px] text-[#64748B]">
              Separated from ordinary sales
            </p>
          </div>

          <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-4">
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium text-[#64748B]">
                Invalid Qty / Prices
              </span>
              <AlertTriangle className="h-4 w-4 text-rose-600" />
            </div>
            <p className="mt-2 text-2xl font-bold text-[#111827]">
              {(
                invalidQuantities.total_flagged + invalidPrices.total_flagged
              ).toLocaleString()}
            </p>
            <p className="mt-1 text-[11px] text-[#64748B]">
              Neg. non-cancel: {invalidQuantities.negative_non_cancellation_count}, Zero/invalid price: {invalidPrices.total_flagged}
            </p>
          </div>

          <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-4">
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium text-[#64748B]">
                Duplicates &amp; Guest IDs
              </span>
              <Copy className="h-4 w-4 text-[#06B6D4]" />
            </div>
            <p className="mt-2 text-2xl font-bold text-[#111827]">
              {duplicates.count.toLocaleString()} dup
            </p>
            <p className="mt-1 text-[11px] text-[#64748B]">
              Missing CustomerID: {missingCustomer.count.toLocaleString()} ({missingCustomer.percentage}%)
            </p>
          </div>
        </div>

        {/* Missing Values Breakdown */}
        <div className="mt-6">
          <h4 className="mb-2.5 text-xs font-semibold uppercase tracking-wider text-[#64748B]">
            Missing Values by Standard Field
          </h4>
          <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-4">
            {missingValues.map((item) => (
              <div
                key={item.field}
                className="flex items-center justify-between rounded-lg border border-[#E2E8F0] bg-white px-3.5 py-2.5 text-xs"
              >
                <div>
                  <p className="font-semibold text-[#111827]">{item.field}</p>
                  <p className="text-[11px] text-[#64748B]">
                    {item.missing_count.toLocaleString()} missing ({item.missing_pct}%)
                  </p>
                </div>
                <Badge
                  variant={
                    item.missing_count === 0
                      ? 'success'
                      : item.severity === 'separate_handling'
                        ? 'info'
                        : item.severity === 'high'
                          ? 'danger'
                          : 'warning'
                  }
                >
                  {item.missing_count === 0
                    ? 'Complete'
                    : item.severity === 'separate_handling'
                      ? 'Guest Sales'
                      : 'Flagged'}
                </Badge>
              </div>
            ))}
          </div>
        </div>

        {/* Anomaly Investigation Samples */}
        <div className="mt-6">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <h4 className="text-xs font-semibold uppercase tracking-wider text-[#64748B]">
              Investigate Flagged Records
            </h4>
            <div className="flex flex-wrap gap-1.5">
              {ANOMALY_TABS.map((tab) => (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => setActiveTab(tab.id)}
                  className={`rounded-lg border px-2.5 py-1 text-xs font-medium transition-colors ${
                    activeTab === tab.id
                      ? 'border-[#6366F1] bg-indigo-50 text-[#6366F1]'
                      : 'border-[#E2E8F0] bg-white text-[#64748B] hover:bg-slate-50'
                  }`}
                >
                  {tab.label}
                </button>
              ))}
            </div>
          </div>

          {activeSampleRows && activeSampleRows.length > 0 ? (
            <div className="overflow-x-auto rounded-lg border border-[#E2E8F0]">
              <table className="min-w-full divide-y divide-[#E2E8F0] text-left text-xs">
                <thead className="bg-[#F8FAFC] text-[11px] font-semibold uppercase text-[#64748B]">
                  <tr>
                    <th className="px-3 py-2">Row #</th>
                    <th className="px-3 py-2">InvoiceNo</th>
                    <th className="px-3 py-2">StockCode</th>
                    <th className="px-3 py-2">Description</th>
                    <th className="px-3 py-2">Quantity</th>
                    <th className="px-3 py-2">UnitPrice</th>
                    <th className="px-3 py-2">InvoiceDate</th>
                    <th className="px-3 py-2">CustomerID</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 bg-white">
                  {activeSampleRows.map((r, i) => (
                    <tr key={`${r.row_number}-${i}`} className="hover:bg-slate-50/70">
                      <td className="px-3 py-2 font-mono text-[#64748B]">
                        {r.row_number}
                      </td>
                      <td className="px-3 py-2 font-medium text-[#111827]">
                        {r.InvoiceNo ?? <span className="text-rose-500">null</span>}
                      </td>
                      <td className="px-3 py-2 text-[#111827]">
                        {r.StockCode ?? <span className="text-rose-500">null</span>}
                      </td>
                      <td className="max-w-[180px] truncate px-3 py-2 text-[#64748B]">
                        {r.Description ?? 'null'}
                      </td>
                      <td className="px-3 py-2 font-mono text-[#111827]">
                        {r.Quantity ?? <span className="text-rose-500">null</span>}
                      </td>
                      <td className="px-3 py-2 font-mono text-[#111827]">
                        {r.UnitPrice ?? <span className="text-rose-500">null</span>}
                      </td>
                      <td className="px-3 py-2 text-[#64748B]">
                        {r.InvoiceDate ?? <span className="text-rose-500">null</span>}
                      </td>
                      <td className="px-3 py-2 text-[#64748B]">
                        {r.CustomerID ?? (
                          <span className="inline-flex items-center gap-1 text-cyan-700">
                            <UserX className="h-3 w-3" /> missing
                          </span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="flex items-center gap-2 rounded-lg border border-dashed border-[#E2E8F0] bg-[#F8FAFC] px-4 py-5 text-xs text-[#64748B]">
              {activeTab === 'invalid_dates' ? (
                <CalendarX className="h-4 w-4 text-slate-400" />
              ) : (
                <FileWarning className="h-4 w-4 text-slate-400" />
              )}
              <span>No anomalies detected in this category.</span>
            </div>
          )}
        </div>

        <div className="mt-6 flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-4">
          <Button variant="secondary" size="sm" onClick={onBackToMapping}>
            Adjust Column Mapping
          </Button>
          <Button variant="primary" size="sm" onClick={onProceedToDecisions}>
            Review Cleaning Decisions
          </Button>
        </div>
      </Card>
    </div>
  );
}
