import apiClient from './api';

export async function fetchForecastProducts(businessId) {
  const response = await apiClient.get(
    `/businesses/${businessId}/forecasting/products`
  );
  return response.data;
}

export async function fetchDemandForecast(
  businessId,
  { stockCode, horizonDays = 30, modelChoice = 'auto' }
) {
  const response = await apiClient.get(
    `/businesses/${businessId}/forecasting/predict`,
    {
      params: {
        stock_code: stockCode,
        horizon_days: horizonDays,
        model_choice: modelChoice,
      },
      timeout: 60000,
    }
  );
  return response.data;
}
