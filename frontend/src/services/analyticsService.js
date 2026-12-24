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

export async function fetchAnalyticsFilters(businessId) {
  const response = await apiClient.get(
    `/businesses/${businessId}/analytics/sales/filters`
  );
  return response.data;
}

export async function fetchSalesSummary(businessId, filters) {
  const response = await apiClient.get(
    `/businesses/${businessId}/analytics/sales/summary`,
    { params: cleanParams(filters) }
  );
  return response.data;
}

export async function fetchSalesTrends(businessId, granularity, filters) {
  const response = await apiClient.get(
    `/businesses/${businessId}/analytics/sales/trends`,
    { params: cleanParams({ granularity, ...filters }) }
  );
  return response.data;
}

export async function fetchProductAnalytics(businessId, filters, limit = 10) {
  const response = await apiClient.get(
    `/businesses/${businessId}/analytics/sales/products`,
    { params: cleanParams({ limit, ...filters }) }
  );
  return response.data;
}

export async function fetchCountryAnalytics(businessId, filters, limit = 20) {
  const response = await apiClient.get(
    `/businesses/${businessId}/analytics/sales/countries`,
    { params: cleanParams({ limit, ...filters }) }
  );
  return response.data;
}

export async function fetchSeasonalityAnalytics(businessId, filters) {
  const response = await apiClient.get(
    `/businesses/${businessId}/analytics/sales/seasonality`,
    { params: cleanParams(filters) }
  );
  return response.data;
}

export async function fetchCancellationAnalytics(businessId, filters, limit = 10) {
  const response = await apiClient.get(
    `/businesses/${businessId}/analytics/sales/cancellations`,
    { params: cleanParams({ limit, ...filters }) }
  );
  return response.data;
}

export async function fetchBusinessInsights(businessId, filters) {
  const response = await apiClient.get(
    `/businesses/${businessId}/analytics/sales/insights`,
    { params: cleanParams(filters) }
  );
  return response.data;
}

export async function downloadSalesReportCsv(businessId, filters) {
  const response = await apiClient.get(
    `/businesses/${businessId}/analytics/sales/export`,
    {
      params: cleanParams(filters),
      responseType: 'blob',
    }
  );
  const blobUrl = window.URL.createObjectURL(new Blob([response.data]));
  const link = document.createElement('a');
  link.href = blobUrl;
  link.setAttribute(
    'download',
    `stocksense_sales_business_${businessId}.csv`
  );
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.URL.revokeObjectURL(blobUrl);
}
