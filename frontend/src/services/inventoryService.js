import apiClient from './api';

function cleanParams(params) {
  const out = {};
  Object.entries(params || {}).forEach(([key, val]) => {
    if (val !== undefined && val !== null && val !== '') {
      out[key] = val;
    }
  });
  return out;
}

export async function fetchInventoryDashboard(businessId, params) {
  const response = await apiClient.get(`/businesses/${businessId}/inventory`, {
    params: cleanParams(params),
  });
  return response.data;
}

export async function fetchCatalogSkus(businessId) {
  const response = await apiClient.get(
    `/businesses/${businessId}/inventory/catalog-skus`
  );
  return response.data;
}

export async function upsertInventoryItem(businessId, payload) {
  const response = await apiClient.post(
    `/businesses/${businessId}/inventory/items`,
    payload
  );
  return response.data;
}

export async function updateInventoryItem(businessId, inventoryId, payload) {
  const response = await apiClient.put(
    `/businesses/${businessId}/inventory/items/${inventoryId}`,
    payload
  );
  return response.data;
}

export async function deleteInventoryItem(businessId, inventoryId) {
  await apiClient.delete(
    `/businesses/${businessId}/inventory/items/${inventoryId}`
  );
}

export async function uploadInventorySnapshot(businessId, file) {
  const formData = new FormData();
  formData.append('file', file);
  const response = await apiClient.post(
    `/businesses/${businessId}/inventory/upload`,
    formData,
    {
      headers: { 'Content-Type': 'multipart/form-data' },
      timeout: 300000,
    }
  );
  return response.data;
}

export async function downloadInventoryReportCsv(businessId, params) {
  const response = await apiClient.get(
    `/businesses/${businessId}/inventory/export`,
    {
      params: cleanParams(params),
      responseType: 'blob',
    }
  );
  const blobUrl = window.URL.createObjectURL(new Blob([response.data]));
  const link = document.createElement('a');
  link.href = blobUrl;
  link.setAttribute(
    'download',
    `stocksense_inventory_business_${businessId}.csv`
  );
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.URL.revokeObjectURL(blobUrl);
}
