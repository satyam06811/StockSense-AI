import apiClient from './api';

export async function uploadRetailDataset(businessId, file, onProgress) {
  const formData = new FormData();
  formData.append('file', file);

  const response = await apiClient.post(
    `/businesses/${businessId}/uploads`,
    formData,
    {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
      timeout: 300000,
      onUploadProgress: (progressEvent) => {
        if (onProgress && progressEvent.total) {
          const percent = Math.round(
            (progressEvent.loaded * 100) / progressEvent.total
          );
          onProgress(percent);
        }
      },
    }
  );
  return response.data;
}

export async function analyzeUploadMapping(businessId, uploadId, mapping) {
  const response = await apiClient.post(
    `/businesses/${businessId}/uploads/${uploadId}/analyze`,
    { mapping },
    { timeout: 60000 }
  );
  return response.data;
}

export async function cleanUploadDataset(businessId, uploadId, decisions) {
  const response = await apiClient.post(
    `/businesses/${businessId}/uploads/${uploadId}/clean`,
    decisions,
    { timeout: 600000 }
  );
  return response.data;
}

export async function fetchUploadHistory(businessId) {
  const response = await apiClient.get(`/businesses/${businessId}/uploads`);
  return response.data;
}

export async function fetchUploadDetail(businessId, uploadId) {
  const response = await apiClient.get(
    `/businesses/${businessId}/uploads/${uploadId}`
  );
  return response.data;
}

export async function fetchUploadRecords(
  businessId,
  uploadId,
  { dataset = 'cleaned', recordStatus = '', limit = 20, offset = 0 } = {}
) {
  const params = { dataset, limit, offset };
  if (dataset === 'cleaned' && recordStatus) {
    params.record_status = recordStatus;
  }
  const response = await apiClient.get(
    `/businesses/${businessId}/uploads/${uploadId}/records`,
    { params }
  );
  return response.data;
}

export async function downloadOriginalDataset(
  businessId,
  uploadId,
  fallbackFileName = 'original_dataset'
) {
  const response = await apiClient.get(
    `/businesses/${businessId}/uploads/${uploadId}/download-original`,
    { responseType: 'blob' }
  );
  const blobUrl = window.URL.createObjectURL(new Blob([response.data]));
  const link = document.createElement('a');
  link.href = blobUrl;
  link.setAttribute('download', fallbackFileName);
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.URL.revokeObjectURL(blobUrl);
}
