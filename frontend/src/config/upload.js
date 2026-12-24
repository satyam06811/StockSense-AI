export const MAX_UPLOAD_SIZE_MB = Number(
  import.meta.env.VITE_MAX_UPLOAD_SIZE_MB || 100
);

export const MAX_UPLOAD_SIZE_BYTES = MAX_UPLOAD_SIZE_MB * 1024 * 1024;

export const ALLOWED_UPLOAD_EXTENSIONS = ['.csv', '.xlsx', '.xls'];

export function formatFileSize(bytes) {
  if (!bytes) return '0 B';
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function validateSelectedUploadFile(file) {
  if (!file) return 'Please choose a file.';
  const lowerName = file.name.toLowerCase();
  const validExt = ALLOWED_UPLOAD_EXTENSIONS.some((ext) =>
    lowerName.endsWith(ext)
  );
  if (!validExt) {
    return 'Unsupported file format. Only CSV (.csv) and Excel (.xlsx, .xls) files are allowed.';
  }
  if (file.size === 0) {
    return 'The selected file is empty (0 bytes).';
  }
  if (file.size > MAX_UPLOAD_SIZE_BYTES) {
    return `File size (${formatFileSize(file.size)}) exceeds the maximum allowed limit of ${MAX_UPLOAD_SIZE_MB} MB.`;
  }
  return '';
}
