import React, { useCallback, useEffect, useState } from 'react';
import {
  Building2,
  Download,
  FileBarChart2,
  FileSpreadsheet,
  RefreshCw,
  Users,
} from 'lucide-react';
import PageHeader from '../components/ui/PageHeader';
import Badge from '../components/ui/Badge';
import Card from '../components/ui/Card';
import Button from '../components/ui/Button';
import Select from '../components/ui/Select';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import {
  downloadSalesReportCsv,
  fetchSalesSummary,
} from '../services/analyticsService';
import {
  downloadCustomerSegmentsCsv,
  fetchCustomerOverview,
} from '../services/customerService';
import {
  downloadInventoryReportCsv,
  fetchInventoryDashboard,
} from '../services/inventoryService';
import { formatCurrency, formatNumber } from '../utils/formatters';

export default function ReportsPage() {
  const {
    businesses,
    selectedBusiness,
    selectedBusinessId,
    setSelectedBusinessId,
  } = useAuth();
  const { addToast } = useToast();

  const [salesSummary, setSalesSummary] = useState(null);
  const [customerOverview, setCustomerOverview] = useState(null);
  const [inventoryDash, setInventoryDash] = useState(null);
  const [loading, setLoading] = useState(true);
  const [downloadingKey, setDownloadingKey] = useState('');

  const loadReportReadiness = useCallback(async () => {
    if (!selectedBusinessId) return;
    setLoading(true);
    try {
      const [salesRes, custRes, invRes] = await Promise.all([
        fetchSalesSummary(selectedBusinessId, {}),
        fetchCustomerOverview(selectedBusinessId, {}),
        fetchInventoryDashboard(selectedBusinessId, {}),
      ]);
      setSalesSummary(salesRes);
      setCustomerOverview(custRes);
      setInventoryDash(invRes);
    } catch {
      setSalesSummary(null);
      setCustomerOverview(null);
      setInventoryDash(null);
    } finally {
      setLoading(false);
    }
  }, [selectedBusinessId]);

  useEffect(() => {
    loadReportReadiness();
  }, [loadReportReadiness]);

  const handleDownload = async (key, fn, label) => {
    if (!selectedBusinessId) return;
    setDownloadingKey(key);
    try {
      await fn(selectedBusinessId, {});
      addToast({
        title: 'Report downloaded',
        description: `Exported ${label} CSV for ${selectedBusiness?.business_name || 'your business'}.`,
        variant: 'success',
      });
    } catch {
      addToast({
        title: 'Export failed',
        description: `Could not export ${label}.`,
        variant: 'error',
      });
    } finally {
      setDownloadingKey('');
    }
  };

  const businessOptions = businesses.map((b) => ({
    value: String(b.id),
    label: b.business_name,
  }));

  const cards = [
    {
      key: 'sales',
      title: 'Sales & Product Performance Report',
      format: 'CSV',
      icon: FileBarChart2,
      ready: Boolean(salesSummary?.has_data),
      metric: salesSummary?.has_data
        ? `${formatCurrency(salesSummary.kpis.total_revenue)} across ${formatNumber(salesSummary.kpis.total_orders)} orders`
        : 'No cleaned sales data uploaded yet',
      description:
        'Ranked SKU revenue, units sold, order counts, average unit price, and revenue share percentages.',
      onExport: () =>
        handleDownload(
          'sales',
          downloadSalesReportCsv,
          'Sales & Product Performance'
        ),
    },
    {
      key: 'customers',
      title: 'Customer RFM & Segmentation Report',
      format: 'CSV',
      icon: Users,
      ready: Boolean(customerOverview?.has_identified_customers),
      metric: customerOverview?.has_identified_customers
        ? `${formatNumber(customerOverview.rfm_overview.identified_customers)} identified customers`
        : 'No identified CustomerIDs available',
      description:
        'Customer-level Recency, Frequency, Monetary scores, K-Means segment labels, and high-value flags.',
      onExport: () =>
        handleDownload(
          'customers',
          downloadCustomerSegmentsCsv,
          'Customer RFM & Segmentation'
        ),
    },
    {
      key: 'inventory',
      title: 'Inventory & Replenishment Report',
      format: 'CSV',
      icon: FileSpreadsheet,
      ready: Boolean(inventoryDash?.has_inventory),
      metric: inventoryDash?.has_inventory
        ? `${formatNumber(inventoryDash.summary.total_tracked_skus)} tracked SKUs (${formatNumber(inventoryDash.summary.reorder_needed_count)} need reorder)`
        : 'No inventory stock balances recorded yet',
      description:
        'Current stock, reorder points, safety stock, turnover, movement status, and suggested purchase quantities.',
      onExport: () =>
        handleDownload(
          'inventory',
          downloadInventoryReportCsv,
          'Inventory & Replenishment'
        ),
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Reports & Exports"
        description={`Download live CSV intelligence reports for ${selectedBusiness?.business_name || 'your business'}.`}
        badge={<Badge variant="indigo">Phase 9 Active</Badge>}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            {businesses.length > 0 && (
              <Select
                id="reports-business-select"
                aria-label="Select business"
                icon={Building2}
                value={selectedBusinessId ? String(selectedBusinessId) : ''}
                onChange={(e) => setSelectedBusinessId(Number(e.target.value))}
                options={businessOptions}
                className="min-w-[190px]"
              />
            )}
            <Button
              variant="secondary"
              size="md"
              loading={loading}
              onClick={loadReportReadiness}
            >
              {!loading && <RefreshCw className="h-4 w-4" />}
              <span>Refresh</span>
            </Button>
          </div>
        }
      />

      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        {cards.map((report) => {
          const Icon = report.icon;
          return (
            <Card key={report.key} className="flex flex-col justify-between">
              <div>
                <div className="flex items-start justify-between gap-3">
                  <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-indigo-50 text-[#6366F1]">
                    <Icon className="h-5 w-5" />
                  </div>
                  <Badge variant={report.ready ? 'success' : 'neutral'}>
                    {report.ready ? `${report.format} Ready` : 'Empty'}
                  </Badge>
                </div>
                <h3 className="mt-4 text-sm font-semibold text-[#111827]">
                  {report.title}
                </h3>
                <p className="mt-1.5 text-xs leading-relaxed text-[#64748B]">
                  {report.description}
                </p>
                <p className="mt-3 rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] px-3 py-2 text-[11px] font-medium text-[#111827]">
                  {loading ? 'Checking live data...' : report.metric}
                </p>
              </div>

              <div className="mt-5 border-t border-slate-100 pt-4">
                <Button
                  variant={report.ready ? 'primary' : 'secondary'}
                  size="sm"
                  className="w-full"
                  loading={downloadingKey === report.key}
                  onClick={report.onExport}
                >
                  {downloadingKey !== report.key && (
                    <Download className="h-3.5 w-3.5" />
                  )}
                  <span>Download {report.format}</span>
                </Button>
              </div>
            </Card>
          );
        })}
      </div>
    </div>
  );
}
