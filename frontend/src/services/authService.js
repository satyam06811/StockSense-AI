import apiClient from './api';

export async function loginUser(payload) {
  const response = await apiClient.post('/auth/login', payload);
  return response.data;
}

export async function sendRegistrationOtp(payload) {
  const response = await apiClient.post('/auth/send-otp', payload);
  return response.data;
}

export async function verifyRegistrationOtp(payload) {
  const response = await apiClient.post('/auth/verify-otp', payload);
  return response.data;
}

export async function registerUser(payload) {
  const response = await apiClient.post('/auth/register', payload);
  return response.data;
}

export async function fetchCurrentUser() {
  const response = await apiClient.get('/auth/me');
  return response.data;
}

export async function logoutUser(token) {
  const config = {
    timeout: 3000,
    ...(token ? { headers: { Authorization: `Bearer ${token}` } } : {}),
  };
  const response = await apiClient.post('/auth/logout', null, config);
  return response.data;
}

export async function fetchMyBusinesses() {
  const response = await apiClient.get('/businesses');
  return response.data;
}
