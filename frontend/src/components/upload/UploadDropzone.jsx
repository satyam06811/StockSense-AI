import React, { useRef, useState } from 'react';
import {
  AlertCircle,
  FileSpreadsheet,
  UploadCloud,
  X,
} from 'lucide-react';
import Card from '../ui/Card';
import Button from '../ui/Button';
import Badge from '../ui/Badge';
import {
  formatFileSize,
  MAX_UPLOAD_SIZE_MB,
  validateSelectedUploadFile,
} from '../../config/upload';

export default function UploadDropzone({
  onUpload,
  isUploading,
  uploadProgress,
  businessName,
}) {
  const inputRef = useRef(null);
  const [isDragging, setIsDragging] = useState(false);
  const [selectedFile, setSelectedFile] = useState(null);
  const [validationError, setValidationError] = useState('');

  const handleFileSelected = (file) => {
    const err = validateSelectedUploadFile(file);
    if (err) {
      setValidationError(err);
      setSelectedFile(null);
      return;
    }
    setValidationError('');
    setSelectedFile(file);
  };

  const handleDrop = (event) => {
    event.preventDefault();
    setIsDragging(false);
    if (isUploading) return;
    const file = event.dataTransfer.files?.[0];
    if (file) {
      handleFileSelected(file);
    }
  };

  const handleSubmitUpload = () => {
    if (!selectedFile || isUploading) return;
    onUpload(selectedFile);
  };

  return (
    <Card
      title="Upload Retail Transaction Dataset"
      subtitle={`Uploading into ${businessName || 'active business'} • Supported: CSV, XLSX, XLS (max ${MAX_UPLOAD_SIZE_MB} MB)`}
      action={<Badge variant="indigo">Step 1 of 4</Badge>}
    >
      <div
        onDragOver={(e) => {
          e.preventDefault();
          if (!isUploading) setIsDragging(true);
        }}
        onDragLeave={() => setIsDragging(false)}
        onDrop={handleDrop}
        className={`flex flex-col items-center justify-center rounded-xl border-2 border-dashed px-6 py-10 text-center transition-colors ${
          isDragging
            ? 'border-[#6366F1] bg-indigo-50/60'
            : 'border-[#E2E8F0] bg-[#F8FAFC] hover:border-slate-300'
        }`}
      >
        <input
          ref={inputRef}
          type="file"
          accept=".csv,.xlsx,.xls"
          className="hidden"
          onChange={(e) => {
            const file = e.target.files?.[0];
            if (file) handleFileSelected(file);
            e.target.value = '';
          }}
        />

        <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-xl bg-indigo-50 text-[#6366F1] ring-1 ring-indigo-100">
          <UploadCloud className="h-6 w-6" />
        </div>

        <h4 className="text-sm font-semibold text-[#111827]">
          Drag and drop your retail sales file here
        </h4>
        <p className="mt-1 max-w-md text-xs text-[#64748B]">
          Original uploaded files and raw rows are preserved untouched before
          cleaning and classification.
        </p>

        <div className="mt-4 flex flex-wrap items-center justify-center gap-2">
          <Button
            variant="secondary"
            size="sm"
            disabled={isUploading}
            onClick={() => inputRef.current?.click()}
          >
            <FileSpreadsheet className="h-4 w-4" />
            <span>Browse Files</span>
          </Button>
          <span className="text-[11px] text-[#64748B]">
            .csv, .xlsx, .xls up to {MAX_UPLOAD_SIZE_MB} MB
          </span>
        </div>
      </div>

      {validationError && (
        <div
          role="alert"
          className="mt-4 flex items-start gap-2.5 rounded-lg border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs text-rose-800"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
          <span>{validationError}</span>
        </div>
      )}

      {selectedFile && (
        <div className="mt-4 rounded-xl border border-[#E2E8F0] bg-white p-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex min-w-0 items-center gap-3">
              <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-cyan-50 text-[#06B6D4]">
                <FileSpreadsheet className="h-5 w-5" />
              </div>
              <div className="min-w-0">
                <p className="truncate text-sm font-semibold text-[#111827]">
                  {selectedFile.name}
                </p>
                <p className="text-xs text-[#64748B]">
                  {formatFileSize(selectedFile.size)}
                </p>
              </div>
            </div>

            <div className="flex items-center gap-2">
              {!isUploading && (
                <button
                  type="button"
                  onClick={() => setSelectedFile(null)}
                  className="rounded-lg p-1.5 text-[#64748B] hover:bg-slate-100 hover:text-[#111827]"
                  aria-label="Remove selected file"
                >
                  <X className="h-4 w-4" />
                </button>
              )}
              <Button
                variant="primary"
                size="sm"
                loading={isUploading}
                onClick={handleSubmitUpload}
              >
                {isUploading
                  ? `Uploading (${uploadProgress}%)`
                  : 'Upload & Inspect Columns'}
              </Button>
            </div>
          </div>

          {isUploading && (
            <div className="mt-3">
              <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-100">
                <div
                  className="h-full rounded-full bg-[#6366F1] transition-all duration-200"
                  style={{ width: `${Math.max(uploadProgress, 8)}%` }}
                />
              </div>
            </div>
          )}
        </div>
      )}
    </Card>
  );
}
