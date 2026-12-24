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

export async function fetchCustomerOverview(businessId, params) {
  const response = await apiClient.get(
    `/businesses/${businessId}/analytics/customers/overview`,
    { params: cleanParams(params) }
  );
  return response.data;
}

export async function fetchCustomerList(businessId, params) {
  const response = await apiClient.get(
    `/businesses/${businessId}/analytics/customers/list`,
    { params: cleanParams(params) }
  );
  return response.data;
}

export async function downloadCustomerSegmentsCsv(businessId, params) {
  const response = await apiClient.get(
    `/businesses/${businessId}/analytics/customers/export`,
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
    `stocksense_customers_business_${businessId}.csv`
  );
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.URL.revokeObjectURL(blobUrl);
}
