import React, { useCallback, useEffect, useState } from 'react';
import { AlertCircle, Boxes, Building2, RefreshCw } from 'lucide-react';
import PageHeader from '../components/ui/PageHeader';
import Badge from '../components/ui/Badge';
import Button from '../components/ui/Button';
import EmptyState from '../components/ui/EmptyState';
import Select from '../components/ui/Select';
import { CardSkeleton, Skeleton } from '../components/ui/Skeleton';
import InventorySummarySection from '../components/inventory/InventorySummarySection';
import StockEntryAndUploadPanel from '../components/inventory/StockEntryAndUploadPanel';
import InventoryAlertsAndReorderSection from '../components/inventory/InventoryAlertsAndReorderSection';
import InventoryTableSection from '../components/inventory/InventoryTableSection';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import {
  deleteInventoryItem,
  downloadInventoryReportCsv,
  fetchCatalogSkus,
  fetchInventoryDashboard,
  updateInventoryItem,
  uploadInventorySnapshot,
  upsertInventoryItem,
} from '../services/inventoryService';

export default function InventoryIntelligencePage() {
  const {
    businesses,
    selectedBusiness,
    selectedBusinessId,
    setSelectedBusinessId,
  } = useAuth();
  const { addToast } = useToast();

  const [dashboard, setDashboard] = useState(null);
  const [catalogSkus, setCatalogSkus] = useState([]);
  const [editingItem, setEditingItem] = useState(null);

  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [sortBy, setSortBy] = useState('current_stock');
  const [sortDir, setSortDir] = useState('asc');

  const [loading, setLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [isExporting, setIsExporting] = useState(false);
  const [error, setError] = useState('');

  const loadCatalog = useCallback(async () => {
    if (!selectedBusinessId) return;
    try {
      const skus = await fetchCatalogSkus(selectedBusinessId);
      setCatalogSkus(skus);
    } catch {
      setCatalogSkus([]);
    }
  }, [selectedBusinessId]);

  const loadInventory = useCallback(async () => {
    if (!selectedBusinessId) return;
    setLoading(true);
    setError('');
    try {
      const data = await fetchInventoryDashboard(selectedBusinessId, {
        search,
        status_filter: statusFilter,
        sort_by: sortBy,
        sort_dir: sortDir,
      });
      setDashboard(data);
    } catch (err) {
      setError(
        err?.response?.data?.detail || 'Unable to load inventory intelligence.'
      );
    } finally {
      setLoading(false);
    }
  }, [selectedBusinessId, search, statusFilter, sortBy, sortDir]);

  useEffect(() => {
    setEditingItem(null);
    setSearch('');
    setStatusFilter('');
    loadCatalog();
  }, [selectedBusinessId, loadCatalog]);

  useEffect(() => {
    loadInventory();
  }, [loadInventory]);

  const handleSort = (key) => {
    if (sortBy === key) {
      setSortDir((prev) => (prev === 'asc' ? 'desc' : 'asc'));
    } else {
      setSortBy(key);
      setSortDir('asc');
    }
  };

  const handleManualSubmit = async (payload, inventoryId) => {
    if (!selectedBusinessId) return;
    setIsSaving(true);
    try {
      if (inventoryId) {
        await updateInventoryItem(selectedBusinessId, inventoryId, payload);
        addToast({
          title: 'Stock updated',
          description: `Updated inventory thresholds for ${payload.sku}.`,
          variant: 'success',
        });
        setEditingItem(null);
      } else {
        await upsertInventoryItem(selectedBusinessId, payload);
        addToast({
          title: 'Inventory saved',
          description: `Recorded stock balance for ${payload.sku} in MySQL.`,
          variant: 'success',
        });
      }
      await Promise.all([loadCatalog(), loadInventory()]);
    } catch (err) {
      const msg =
        err?.response?.data?.detail || 'Failed to save inventory record.';
      addToast({ title: 'Save failed', description: msg, variant: 'error' });
    } finally {
      setIsSaving(false);
    }
  };

  const handleUploadCsv = async (file) => {
    if (!selectedBusinessId) return;
    setIsUploading(true);
    try {
      const res = await uploadInventorySnapshot(selectedBusinessId, file);
      addToast({
        title: 'Inventory imported',
        description: `${res.created_count} created, ${res.updated_count} updated (${res.skipped_count} skipped).`,
        variant: 'success',
      });
      await Promise.all([loadCatalog(), loadInventory()]);
    } catch (err) {
      const msg =
        err?.response?.data?.detail || 'Failed to import inventory file.';
      addToast({ title: 'Import failed', description: msg, variant: 'error' });
    } finally {
      setIsUploading(false);
    }
  };

  const handleDeleteItem = async (inventoryId, sku) => {
    if (!selectedBusinessId) return;
    try {
      await deleteInventoryItem(selectedBusinessId, inventoryId);
      addToast({
        title: 'Record removed',
        description: `Deleted inventory record for ${sku}.`,
        variant: 'info',
      });
      if (editingItem?.inventory_id === inventoryId) {
        setEditingItem(null);
      }
      await Promise.all([loadCatalog(), loadInventory()]);
    } catch {
      addToast({
        title: 'Delete failed',
        description: 'Could not remove inventory record.',
        variant: 'error',
      });
    }
  };

  const handleExportCsv = async () => {
    if (!selectedBusinessId) return;
    setIsExporting(true);
    try {
      await downloadInventoryReportCsv(selectedBusinessId, {
        search,
        status_filter: statusFilter,
      });
      addToast({
        title: 'Export ready',
        description: 'Downloaded inventory & replenishment CSV report.',
        variant: 'success',
      });
    } catch {
      addToast({
        title: 'Export failed',
        description: 'Could not download inventory report.',
        variant: 'error',
      });
    } finally {
      setIsExporting(false);
    }
  };

  const businessOptions = businesses.map((b) => ({
    value: String(b.id),
    label: b.business_name,
  }));

  return (
    <div className="space-y-6">
      <PageHeader
        title="Inventory Intelligence"
        description={`Stock monitoring, safety stock, reorder points, and replenishment for ${selectedBusiness?.business_name || 'your business'}.`}
        badge={<Badge variant="indigo">Phase 8 Active</Badge>}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            {businesses.length > 0 && (
              <Select
                id="inv-business-select"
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
              onClick={loadInventory}
            >
              {!loading && <RefreshCw className="h-4 w-4" />}
              <span>Refresh</span>
            </Button>
          </div>
        }
      />

      <StockEntryAndUploadPanel
        catalogSkus={catalogSkus}
        editingItem={editingItem}
        onCancelEdit={() => setEditingItem(null)}
        onSubmitManual={handleManualSubmit}
        onUploadCsv={handleUploadCsv}
        isSaving={isSaving}
        isUploading={isUploading}
      />

      {error && (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-800"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
          <span>{error}</span>
        </div>
      )}

      {loading ? (
        <div className="space-y-6">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-6">
            {Array.from({ length: 6 }).map((_, i) => (
              <CardSkeleton key={i} lines={1} />
            ))}
          </div>
          <Skeleton className="h-72 w-full rounded-xl" />
        </div>
      ) : !dashboard?.has_inventory ? (
        <EmptyState
          icon={Boxes}
          badgeText="No Simulated Stock Fabricated"
          title="No Inventory Stock Balances Recorded Yet"
          description="Transaction datasets (such as Online Retail II) do not include on-hand stock or supplier lead times. Enter stock records manually or upload an inventory CSV above to compute Reorder Points, Safety Stock, and Turnover."
        />
      ) : (
        <div className="space-y-6">
          <InventorySummarySection
            summary={dashboard.summary}
            assumptionsNotice={dashboard.assumptions_notice}
          />

          <InventoryAlertsAndReorderSection
            alerts={dashboard.alerts}
            recommendations={dashboard.replenishment_recommendations}
          />

          <InventoryTableSection
            items={dashboard.items}
            search={search}
            onSearchChange={setSearch}
            statusFilter={statusFilter}
            onStatusFilterChange={setStatusFilter}
            sortBy={sortBy}
            onSort={handleSort}
            onEditItem={(item) => {
              setEditingItem(item);
              window.scrollTo({ top: 0, behavior: 'smooth' });
            }}
            onDeleteItem={handleDeleteItem}
            onExportCsv={handleExportCsv}
            isExporting={isExporting}
          />
        </div>
      )}
    </div>
  );
}
