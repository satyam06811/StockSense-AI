import React, { useEffect, useState } from 'react';
import { FileSpreadsheet, PlusCircle, UploadCloud } from 'lucide-react';
import Card from '../ui/Card';
import Badge from '../ui/Badge';
import Button from '../ui/Button';
import Input from '../ui/Input';
import {
  formatFileSize,
  MAX_UPLOAD_SIZE_MB,
  validateSelectedUploadFile,
} from '../../config/upload';

const INITIAL_FORM = {
  sku: '',
  product_name: '',
  opening_stock: '0',
  current_stock: '',
  minimum_stock: '0',
  lead_time_days: '',
  safety_stock_override: '',
  reorder_quantity: '',
  unit_cost: '',
  supplier_name: '',
  supplier_contact: '',
  stock_as_of_date: '',
};

export default function StockEntryAndUploadPanel({
  catalogSkus,
  editingItem,
  onCancelEdit,
  onSubmitManual,
  onUploadCsv,
  isSaving,
  isUploading,
}) {
  const [mode, setMode] = useState('manual'); // 'manual' | 'csv'
  const [form, setForm] = useState(INITIAL_FORM);
  const [formError, setFormError] = useState('');
  const [selectedFile, setSelectedFile] = useState(null);
  const [csvError, setCsvError] = useState('');

  useEffect(() => {
    if (editingItem) {
      setMode('manual');
      setForm({
        sku: editingItem.sku || '',
        product_name: editingItem.product_name || '',
        opening_stock: String(editingItem.opening_stock ?? 0),
        current_stock: String(editingItem.current_stock ?? 0),
        minimum_stock: String(editingItem.minimum_stock ?? 0),
        lead_time_days:
          editingItem.lead_time_days !== null &&
          editingItem.lead_time_days !== undefined
            ? String(editingItem.lead_time_days)
            : '',
        safety_stock_override:
          editingItem.safety_stock_source === 'user_configured'
            ? String(editingItem.safety_stock)
            : '',
        reorder_quantity: editingItem.reorder_quantity_configured
          ? String(editingItem.reorder_quantity_configured)
          : '',
        unit_cost:
          editingItem.unit_cost !== null && editingItem.unit_cost !== undefined
            ? String(editingItem.unit_cost)
            : '',
        supplier_name: editingItem.supplier_name || '',
        supplier_contact: editingItem.supplier_contact || '',
        stock_as_of_date: editingItem.stock_as_of_date || '',
      });
      setFormError('');
    } else {
      setForm(INITIAL_FORM);
    }
  }, [editingItem]);

  const handleField = (key, value) => {
    setForm((prev) => ({ ...prev, [key]: value }));
    if (formError) setFormError('');
  };

  const handleSelectCatalogSku = (skuVal) => {
    const match = catalogSkus.find((s) => s.sku === skuVal);
    setForm((prev) => ({
      ...prev,
      sku: skuVal,
      product_name: match ? match.product_name : prev.product_name,
    }));
  };

  const handleManualSubmit = (event) => {
    event.preventDefault();
    if (!form.sku.trim()) {
      setFormError('SKU is required.');
      return;
    }
    if (form.current_stock === '' || Number(form.current_stock) < 0) {
      setFormError('Current stock must be 0 or greater.');
      return;
    }

    const payload = {
      sku: form.sku.trim(),
      product_name: form.product_name.trim() || null,
      opening_stock: Number(form.opening_stock || 0),
      current_stock: Number(form.current_stock),
      minimum_stock: Number(form.minimum_stock || 0),
      lead_time_days: form.lead_time_days ? Number(form.lead_time_days) : null,
      safety_stock_override:
        form.safety_stock_override !== ''
          ? Number(form.safety_stock_override)
          : null,
      reorder_quantity: form.reorder_quantity
        ? Number(form.reorder_quantity)
        : null,
      unit_cost: form.unit_cost !== '' ? Number(form.unit_cost) : null,
      supplier_name: form.supplier_name.trim() || null,
      supplier_contact: form.supplier_contact.trim() || null,
      stock_as_of_date: form.stock_as_of_date || null,
    };

    onSubmitManual(payload, editingItem?.inventory_id || null);
    if (!editingItem) {
      setForm(INITIAL_FORM);
    }
  };

  return (
    <Card
      title={
        editingItem
          ? `Update Stock Record: ${editingItem.sku}`
          : 'Add or Upload Inventory Records'
      }
      subtitle="Enter manual stock balances & supplier lead times or upload an inventory CSV/Excel snapshot"
      action={
        <div className="flex gap-1 rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-1">
          <button
            type="button"
            onClick={() => setMode('manual')}
            className={`rounded-md px-3 py-1 text-xs font-medium transition-colors ${
              mode === 'manual'
                ? 'bg-white text-[#111827] shadow-card'
                : 'text-[#64748B]'
            }`}
          >
            Manual Entry / Update
          </button>
          <button
            type="button"
            onClick={() => {
              if (editingItem) onCancelEdit();
              setMode('csv');
            }}
            className={`rounded-md px-3 py-1 text-xs font-medium transition-colors ${
              mode === 'csv'
                ? 'bg-white text-[#111827] shadow-card'
                : 'text-[#64748B]'
            }`}
          >
            Inventory CSV Upload
          </button>
        </div>
      }
    >
      {mode === 'manual' ? (
        <form onSubmit={handleManualSubmit} className="space-y-4">
          {catalogSkus.length > 0 && !editingItem && (
            <div>
              <label
                htmlFor="inv-catalog-picker"
                className="mb-1 block text-xs font-medium text-[#64748B]"
              >
                Quick-Fill from Sales Catalog SKUs (optional)
              </label>
              <select
                id="inv-catalog-picker"
                value=""
                onChange={(e) => handleSelectCatalogSku(e.target.value)}
                className="w-full rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] px-3 py-2 text-xs text-[#111827] focus:border-[#6366F1] focus:outline-none"
              >
                <option value="">-- Select an existing SKU --</option>
                {catalogSkus.map((s) => (
                  <option key={s.sku} value={s.sku}>
                    {s.sku} — {s.product_name}{' '}
                    {s.has_inventory ? '(tracked)' : '(untracked)'}
                  </option>
                ))}
              </select>
            </div>
          )}

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <Input
              id="inv-sku"
              label="SKU / StockCode"
              placeholder="SKU-1001"
              required
              disabled={Boolean(editingItem)}
              value={form.sku}
              onChange={(e) => handleField('sku', e.target.value)}
            />
            <Input
              id="inv-product-name"
              label="Product Name"
              placeholder="Wireless Mouse"
              disabled={Boolean(editingItem)}
              value={form.product_name}
              onChange={(e) => handleField('product_name', e.target.value)}
            />
            <Input
              id="inv-opening-stock"
              type="number"
              min="0"
              label="Opening Stock"
              value={form.opening_stock}
              onChange={(e) => handleField('opening_stock', e.target.value)}
            />
            <Input
              id="inv-current-stock"
              type="number"
              min="0"
              label="Current Stock"
              required
              placeholder="50"
              value={form.current_stock}
              onChange={(e) => handleField('current_stock', e.target.value)}
            />
            <Input
              id="inv-min-stock"
              type="number"
              min="0"
              label="Minimum Stock"
              value={form.minimum_stock}
              onChange={(e) => handleField('minimum_stock', e.target.value)}
            />
            <Input
              id="inv-lead-time"
              type="number"
              min="1"
              max="365"
              label="Lead Time (Days)"
              placeholder="Blank = 7d assumed"
              value={form.lead_time_days}
              onChange={(e) => handleField('lead_time_days', e.target.value)}
            />
            <Input
              id="inv-safety-stock"
              type="number"
              min="0"
              label="Safety Stock Override"
              placeholder="Blank = auto-calculated"
              value={form.safety_stock_override}
              onChange={(e) =>
                handleField('safety_stock_override', e.target.value)
              }
            />
            <Input
              id="inv-reorder-qty"
              type="number"
              min="1"
              label="Reorder Quantity"
              placeholder="Optional order lot"
              value={form.reorder_quantity}
              onChange={(e) => handleField('reorder_quantity', e.target.value)}
            />
            <Input
              id="inv-unit-cost"
              type="number"
              step="0.01"
              min="0"
              label="Unit Cost (for Turnover)"
              placeholder="Optional e.g. 12.50"
              value={form.unit_cost}
              onChange={(e) => handleField('unit_cost', e.target.value)}
            />
            <Input
              id="inv-supplier-name"
              label="Supplier Name"
              placeholder="Acme Distributors"
              value={form.supplier_name}
              onChange={(e) => handleField('supplier_name', e.target.value)}
            />
            <Input
              id="inv-supplier-contact"
              label="Supplier Contact / Email"
              placeholder="orders@acme.com"
              value={form.supplier_contact}
              onChange={(e) => handleField('supplier_contact', e.target.value)}
            />
            <Input
              id="inv-as-of-date"
              type="date"
              label="Stock As-Of Date"
              value={form.stock_as_of_date}
              onChange={(e) => handleField('stock_as_of_date', e.target.value)}
            />
          </div>

          {formError && (
            <p className="text-xs font-medium text-rose-600">{formError}</p>
          )}

          <div className="flex flex-wrap items-center justify-end gap-2 border-t border-slate-100 pt-3">
            {editingItem && (
              <Button variant="secondary" size="sm" onClick={onCancelEdit}>
                Cancel Edit
              </Button>
            )}
            <Button type="submit" variant="primary" size="sm" loading={isSaving}>
              {!isSaving && <PlusCircle className="h-4 w-4" />}
              <span>
                {editingItem ? 'Save Stock Update' : 'Save Inventory Record'}
              </span>
            </Button>
          </div>
        </form>
      ) : (
        <div className="space-y-4">
          <div className="flex flex-col items-center justify-center rounded-xl border-2 border-dashed border-[#E2E8F0] bg-[#F8FAFC] px-6 py-8 text-center">
            <UploadCloud className="mb-2 h-8 w-8 text-[#6366F1]" />
            <p className="text-sm font-semibold text-[#111827]">
              Upload Inventory Snapshot (CSV, XLSX, XLS — max {MAX_UPLOAD_SIZE_MB} MB)
            </p>
            <p className="mt-1 max-w-lg text-xs text-[#64748B]">
              Required columns: <code className="font-mono">sku</code>,{' '}
              <code className="font-mono">current_stock</code>. Optional:{' '}
              <code className="font-mono">
                product_name, opening_stock, minimum_stock, lead_time_days,
                safety_stock, reorder_quantity, unit_cost, supplier_name,
                supplier_contact
              </code>
              .
            </p>

            <div className="mt-4 flex flex-wrap items-center justify-center gap-2">
              <label className="inline-flex cursor-pointer items-center gap-2 rounded-lg border border-[#E2E8F0] bg-white px-3.5 py-2 text-xs font-medium text-[#111827] shadow-card hover:bg-slate-50">
                <FileSpreadsheet className="h-4 w-4 text-[#6366F1]" />
                <span>Choose File</span>
                <input
                  type="file"
                  accept=".csv,.xlsx,.xls"
                  className="hidden"
                  onChange={(e) => {
                    const f = e.target.files?.[0];
                    if (f) {
                      const err = validateSelectedUploadFile(f);
                      if (err) {
                        setCsvError(err);
                        setSelectedFile(null);
                      } else {
                        setCsvError('');
                        setSelectedFile(f);
                      }
                    }
                    e.target.value = '';
                  }}
                />
              </label>

              {selectedFile && (
                <>
                  <Badge variant="info">
                    {selectedFile.name} ({formatFileSize(selectedFile.size)})
                  </Badge>
                  <Button
                    variant="primary"
                    size="sm"
                    loading={isUploading}
                    onClick={() => {
                      onUploadCsv(selectedFile);
                      setSelectedFile(null);
                    }}
                  >
                    Import into MySQL
                  </Button>
                </>
              )}
            </div>
            {csvError && (
              <p className="mt-3 text-xs font-medium text-rose-600">
                {csvError}
              </p>
            )}
          </div>
        </div>
      )}
    </Card>
  );
}
