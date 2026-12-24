import apiClient from './api';

export async function fetchApiHealth() {
  const response = await apiClient.get('/health');
  return response.data;
}

export async function fetchSystemModules() {
  const response = await apiClient.get('/system/modules');
  return response.data;
}
