import React from 'react';
import { CheckCircle2, ShieldAlert } from 'lucide-react';
import Card from '../ui/Card';
import Badge from '../ui/Badge';
import Button from '../ui/Button';
import Select from '../ui/Select';

export default function CleaningDecisionsStep({
  qualityReport,
  decisions,
  onChangeDecision,
  onExecuteCleaning,
  onBack,
  isCleaning,
}) {
  const duplicatesCount = qualityReport?.duplicate_records?.count || 0;
  const cancelCount = qualityReport?.cancellation_invoices?.count || 0;
  const invalidQtyCount = qualityReport?.invalid_quantities?.total_flagged || 0;
  const invalidPriceCount = qualityReport?.invalid_prices?.total_flagged || 0;
  const missingCustCount = qualityReport?.missing_customer_id?.count || 0;

  return (
    <Card
      title="Review Cleaning Decisions"
      subtitle="Confirm how each anomaly category is classified — original uploaded rows remain untouched"
      action={<Badge variant="indigo">Step 4 of 4</Badge>}
    >
      <div className="mb-5 flex items-start gap-3 rounded-xl border border-indigo-200 bg-indigo-50/60 px-4 py-3 text-xs text-[#111827]">
        <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-[#6366F1]" />
        <p className="leading-relaxed text-[#64748B]">
          <strong className="text-[#111827]">Audit Guarantee:</strong> No rows
          are silently deleted. Every record is preserved in{' '}
          <code className="rounded bg-white px-1 py-0.5 font-mono text-[11px]">
            raw_transactions
          </code>{' '}
          and explicitly categorized in{' '}
          <code className="rounded bg-white px-1 py-0.5 font-mono text-[11px]">
            cleaned_transactions
          </code>
          . Cancellation transactions are never treated as ordinary sales.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-4">
          <div className="mb-2 flex items-center justify-between">
            <span className="text-xs font-semibold text-[#111827]">
              Cancellation Invoices (C-Prefix)
            </span>
            <Badge variant={cancelCount > 0 ? 'warning' : 'neutral'}>
              {cancelCount.toLocaleString()} rows
            </Badge>
          </div>
          <Select
            id="decision-cancellation"
            aria-label="Cancellation invoice handling"
            value={decisions.cancellation_strategy}
            onChange={(e) =>
              onChangeDecision('cancellation_strategy', e.target.value)
            }
            options={[
              {
                value: 'separate_as_cancellation',
                label: 'Separate into cancellation audit status (Recommended)',
              },
              {
                value: 'quarantine_cancellations',
                label: 'Move into quarantined review queue',
              },
            ]}
          />
        </div>

        <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-4">
          <div className="mb-2 flex items-center justify-between">
            <span className="text-xs font-semibold text-[#111827]">
              Exact Duplicate Records
            </span>
            <Badge variant={duplicatesCount > 0 ? 'warning' : 'neutral'}>
              {duplicatesCount.toLocaleString()} rows
            </Badge>
          </div>
          <Select
            id="decision-duplicates"
            aria-label="Duplicate record handling"
            value={decisions.duplicate_strategy}
            onChange={(e) =>
              onChangeDecision('duplicate_strategy', e.target.value)
            }
            options={[
              {
                value: 'flag_and_exclude_from_sales',
                label: 'Flag & exclude duplicates from ordinary sales (Recommended)',
              },
              {
                value: 'keep_with_audit_flag',
                label: 'Retain with is_duplicate=true audit flag',
              },
            ]}
          />
        </div>

        <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-4">
          <div className="mb-2 flex items-center justify-between">
            <span className="text-xs font-semibold text-[#111827]">
              Negative / Zero Quantities &amp; Prices
            </span>
            <Badge
              variant={
                invalidQtyCount + invalidPriceCount > 0 ? 'danger' : 'neutral'
              }
            >
              {(invalidQtyCount + invalidPriceCount).toLocaleString()} flagged
            </Badge>
          </div>
          <Select
            id="decision-negatives"
            aria-label="Invalid quantity and price handling"
            value={decisions.negative_non_cancel_strategy}
            onChange={(e) => {
              onChangeDecision('negative_non_cancel_strategy', e.target.value);
              onChangeDecision('zero_quantity_price_strategy', e.target.value);
            }}
            options={[
              {
                value: 'quarantine_for_investigation',
                label: 'Quarantine for investigation & exclude from sales (Recommended)',
              },
              {
                value: 'flag_only_not_ordinary_sale',
                label: 'Quarantine & tag detailed reason codes',
              },
            ]}
          />
        </div>

        <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-4">
          <div className="mb-2 flex items-center justify-between">
            <span className="text-xs font-semibold text-[#111827]">
              Missing CustomerID Handling
            </span>
            <Badge variant={missingCustCount > 0 ? 'info' : 'neutral'}>
              {missingCustCount.toLocaleString()} rows
            </Badge>
          </div>
          <Select
            id="decision-customer"
            aria-label="Missing CustomerID handling"
            value={decisions.missing_customer_strategy}
            onChange={(e) =>
              onChangeDecision('missing_customer_strategy', e.target.value)
            }
            options={[
              {
                value: 'assign_guest_label',
                label: "Label as 'GUEST' & preserve valid sales (Recommended)",
              },
              {
                value: 'keep_null_with_flag',
                label: 'Keep NULL with is_missing_customer_id=true flag',
              },
            ]}
          />
        </div>
      </div>

      <div className="mt-4 flex items-center justify-between rounded-xl border border-[#E2E8F0] bg-white px-4 py-3">
        <label className="flex cursor-pointer items-center gap-2.5 text-xs text-[#111827]">
          <input
            type="checkbox"
            checked={decisions.normalize_text}
            onChange={(e) =>
              onChangeDecision('normalize_text', e.target.checked)
            }
            className="h-4 w-4 rounded border-[#E2E8F0] text-[#6366F1] focus:ring-[#6366F1]"
          />
          <span>
            Trim whitespace, normalize spacing, and fill blank descriptions
            with &ldquo;Unspecified Product&rdquo;
          </span>
        </label>
        <Badge variant="success">Documented in Log</Badge>
      </div>

      <div className="mt-6 flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-4">
        <Button
          variant="secondary"
          size="sm"
          disabled={isCleaning}
          onClick={onBack}
        >
          Back to Quality Report
        </Button>
        <Button
          variant="primary"
          size="md"
          loading={isCleaning}
          onClick={onExecuteCleaning}
        >
          {!isCleaning && <CheckCircle2 className="h-4 w-4" />}
          <span>
            {isCleaning
              ? 'Applying Rules & Persisting...'
              : 'Execute Cleaning & Save to Database'}
          </span>
        </Button>
      </div>
    </Card>
  );
}
