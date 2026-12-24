import React, { useCallback, useEffect, useState } from 'react';
import { AlertCircle, Building2, CheckCircle2 } from 'lucide-react';
import PageHeader from '../components/ui/PageHeader';
import Badge from '../components/ui/Badge';
import Select from '../components/ui/Select';
import UploadDropzone from '../components/upload/UploadDropzone';
import ColumnMappingStep from '../components/upload/ColumnMappingStep';
import DataQualityReportStep from '../components/upload/DataQualityReportStep';
import CleaningDecisionsStep from '../components/upload/CleaningDecisionsStep';
import CleaningResultsStep from '../components/upload/CleaningResultsStep';
import UploadHistoryList from '../components/upload/UploadHistoryList';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import {
  analyzeUploadMapping,
  cleanUploadDataset,
  downloadOriginalDataset,
  fetchUploadDetail,
  fetchUploadHistory,
  uploadRetailDataset,
} from '../services/uploadService';

const WORKFLOW_STEPS = [
  { id: 'upload', label: '1. Upload File' },
  { id: 'mapping', label: '2. Map Columns' },
  { id: 'quality', label: '3. Quality Report' },
  { id: 'decisions', label: '4. Cleaning Review' },
  { id: 'results', label: '5. Processed Audit' },
];

const DEFAULT_DECISIONS = {
  duplicate_strategy: 'flag_and_exclude_from_sales',
  cancellation_strategy: 'separate_as_cancellation',
  negative_non_cancel_strategy: 'quarantine_for_investigation',
  zero_quantity_price_strategy: 'quarantine_for_investigation',
  missing_customer_strategy: 'assign_guest_label',
  invalid_date_strategy: 'quarantine_for_investigation',
  normalize_text: true,
};

export default function DataUploadPage() {
  const {
    businesses,
    selectedBusiness,
    selectedBusinessId,
    setSelectedBusinessId,
  } = useAuth();
  const { addToast } = useToast();

  const [step, setStep] = useState('upload');
  const [uploadMeta, setUploadMeta] = useState(null);
  const [mapping, setMapping] = useState({});
  const [qualityReport, setQualityReport] = useState(null);
  const [decisions, setDecisions] = useState(DEFAULT_DECISIONS);
  const [cleaningResult, setCleaningResult] = useState(null);

  const [isUploading, setIsUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [isCleaning, setIsCleaning] = useState(false);
  const [errorBanner, setErrorBanner] = useState('');

  const [history, setHistory] = useState([]);
  const [loadingHistory, setLoadingHistory] = useState(false);

  const loadHistory = useCallback(async () => {
    if (!selectedBusinessId) return;
    setLoadingHistory(true);
    try {
      const items = await fetchUploadHistory(selectedBusinessId);
      setHistory(items);
    } catch {
      setHistory([]);
    } finally {
      setLoadingHistory(false);
    }
  }, [selectedBusinessId]);

  useEffect(() => {
    setStep('upload');
    setUploadMeta(null);
    setMapping({});
    setQualityReport(null);
    setDecisions(DEFAULT_DECISIONS);
    setCleaningResult(null);
    setErrorBanner('');
    loadHistory();
  }, [selectedBusinessId, loadHistory]);

  const handleUpload = async (file) => {
    if (!selectedBusinessId) return;
    setErrorBanner('');
    setIsUploading(true);
    setUploadProgress(0);
    try {
      const data = await uploadRetailDataset(
        selectedBusinessId,
        file,
        setUploadProgress
      );
      setUploadMeta(data);
      setMapping(data.suggested_mapping || {});
      setQualityReport(null);
      setCleaningResult(null);
      setStep('mapping');
      addToast({
        title: 'File uploaded',
        description: `Detected ${data.total_rows.toLocaleString()} rows and ${data.detected_columns.length} columns.`,
        variant: 'success',
      });
      loadHistory();
    } catch (err) {
      const detail =
        err?.response?.data?.detail ||
        'Upload failed. Verify file format, size, and server availability.';
      setErrorBanner(detail);
      addToast({ title: 'Upload failed', description: detail, variant: 'error' });
    } finally {
      setIsUploading(false);
    }
  };

  const handleChangeMapping = (stdField, sourceColumn) => {
    setMapping((prev) => ({
      ...prev,
      [stdField]: sourceColumn,
    }));
  };

  const handleRunAnalysis = async () => {
    if (!selectedBusinessId || !uploadMeta?.upload_id) return;
    setErrorBanner('');
    setIsAnalyzing(true);
    try {
      const data = await analyzeUploadMapping(
        selectedBusinessId,
        uploadMeta.upload_id,
        mapping
      );
      setMapping(data.column_mapping);
      setQualityReport(data.quality_report);
      if (data.quality_report?.recommended_decisions) {
        setDecisions(data.quality_report.recommended_decisions);
      }
      setStep('quality');
      addToast({
        title: 'Data quality report ready',
        description: `Quality score: ${data.quality_report.quality_score}%`,
        variant: 'info',
      });
      loadHistory();
    } catch (err) {
      const detail =
        err?.response?.data?.detail ||
        'Column analysis failed. Verify required fields are mapped without duplicates.';
      setErrorBanner(detail);
      addToast({ title: 'Analysis error', description: detail, variant: 'error' });
    } finally {
      setIsAnalyzing(false);
    }
  };

  const handleExecuteCleaning = async () => {
    if (!selectedBusinessId || !uploadMeta?.upload_id) return;
    setErrorBanner('');
    setIsCleaning(true);
    try {
      const data = await cleanUploadDataset(
        selectedBusinessId,
        uploadMeta.upload_id,
        decisions
      );
      setCleaningResult(data);
      setStep('results');
      addToast({
        title: 'Cleaning completed',
        description: `${data.summary.ordinary_sales_rows.toLocaleString()} ordinary sales verified; ${data.summary.cancellation_rows.toLocaleString()} cancellations & ${data.summary.quarantined_rows.toLocaleString()} quarantined rows separated.`,
        variant: 'success',
      });
      loadHistory();
    } catch (err) {
      const detail =
        err?.response?.data?.detail ||
        'Cleaning pipeline failed. Please verify the uploaded dataset.';
      setErrorBanner(detail);
      addToast({ title: 'Cleaning error', description: detail, variant: 'error' });
    } finally {
      setIsCleaning(false);
    }
  };

  const handleInspectHistoryItem = async (uploadId) => {
    if (!selectedBusinessId) return;
    setErrorBanner('');
    try {
      const detail = await fetchUploadDetail(selectedBusinessId, uploadId);
      setUploadMeta({
        upload_id: detail.id,
        business_id: detail.business_id,
        file_name: detail.file_name,
        file_type: detail.file_type,
        file_size_bytes: detail.file_size_bytes,
        upload_status: detail.upload_status,
        total_rows: detail.total_rows,
        detected_columns: detail.detected_columns_json || [],
        standard_fields: [
          'InvoiceNo',
          'StockCode',
          'Description',
          'Quantity',
          'InvoiceDate',
          'UnitPrice',
          'CustomerID',
          'Country',
        ],
        required_fields: [
          'InvoiceNo',
          'StockCode',
          'Quantity',
          'InvoiceDate',
          'UnitPrice',
        ],
        raw_preview: detail.raw_preview || [],
      });
      setMapping(detail.column_mapping_json || {});
      setQualityReport(detail.quality_report_json || null);
      if (detail.cleaning_decisions_json) {
        setDecisions(detail.cleaning_decisions_json);
      }

      if (detail.upload_status === 'completed') {
        setCleaningResult({
          upload_id: detail.id,
          business_id: detail.business_id,
          file_name: detail.file_name,
          upload_status: detail.upload_status,
          summary: {
            total_rows: detail.total_rows,
            ordinary_sales_rows: detail.ordinary_sales_rows,
            cancellation_rows: detail.cancellation_rows,
            quarantined_rows: detail.quarantined_rows,
            duplicate_rows: detail.duplicate_rows,
            missing_customer_rows: detail.missing_customer_rows,
          },
          cleaning_log: detail.cleaning_log_json || [],
          cleaned_preview: detail.cleaned_preview || [],
        });
        setStep('results');
      } else if (detail.upload_status === 'analyzed' && detail.quality_report_json) {
        setStep('quality');
      } else {
        setStep('mapping');
      }
      window.scrollTo({ top: 0, behavior: 'smooth' });
    } catch (err) {
      const msg =
        err?.response?.data?.detail || 'Unable to load upload details.';
      setErrorBanner(msg);
      addToast({ title: 'Error', description: msg, variant: 'error' });
    }
  };

  const handleReset = () => {
    setStep('upload');
    setUploadMeta(null);
    setMapping({});
    setQualityReport(null);
    setDecisions(DEFAULT_DECISIONS);
    setCleaningResult(null);
    setErrorBanner('');
  };

  const currentStepIdx = WORKFLOW_STEPS.findIndex((s) => s.id === step);
  const businessOptions = businesses.map((b) => ({
    value: String(b.id),
    label: b.business_name,
  }));

  return (
    <div className="space-y-6">
      <PageHeader
        title="Data Management & Cleaning Engine"
        description="Upload CSV or Excel retail files, audit quality anomalies, and separate raw vs. cleaned transactions."
        badge={<Badge variant="indigo">Phase 3 Active</Badge>}
        actions={
          businesses.length > 0 && (
            <Select
              id="upload-business-select"
              aria-label="Target business for upload"
              icon={Building2}
              value={selectedBusinessId ? String(selectedBusinessId) : ''}
              onChange={(e) => setSelectedBusinessId(Number(e.target.value))}
              options={businessOptions}
              className="min-w-[200px]"
            />
          )
        }
      />

      {/* Pipeline Progress Stepper */}
      <div className="grid grid-cols-2 gap-2 rounded-xl border border-[#E2E8F0] bg-white p-2.5 shadow-card sm:grid-cols-5">
        {WORKFLOW_STEPS.map((s, idx) => {
          const isActive = s.id === step;
          const isCompleted = idx < currentStepIdx;
          return (
            <div
              key={s.id}
              className={`flex items-center gap-2 rounded-lg px-3 py-2 text-xs font-medium transition-colors ${
                isActive
                  ? 'bg-[#6366F1] text-white shadow-card'
                  : isCompleted
                    ? 'bg-emerald-50 text-emerald-700'
                    : 'bg-[#F8FAFC] text-[#64748B]'
              }`}
            >
              {isCompleted && <CheckCircle2 className="h-3.5 w-3.5 shrink-0" />}
              <span className="truncate">{s.label}</span>
            </div>
          );
        })}
      </div>

      {errorBanner && (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-800"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
          <span>{errorBanner}</span>
        </div>
      )}

      {/* Active Step Workspace */}
      {step === 'upload' && (
        <UploadDropzone
          onUpload={handleUpload}
          isUploading={isUploading}
          uploadProgress={uploadProgress}
          businessName={selectedBusiness?.business_name}
        />
      )}

      {step === 'mapping' && uploadMeta && (
        <ColumnMappingStep
          uploadMeta={uploadMeta}
          mapping={mapping}
          onChangeMapping={handleChangeMapping}
          onRunAnalysis={handleRunAnalysis}
          isAnalyzing={isAnalyzing}
          onReset={handleReset}
        />
      )}

      {step === 'quality' && qualityReport && (
        <DataQualityReportStep
          qualityReport={qualityReport}
          onProceedToDecisions={() => setStep('decisions')}
          onBackToMapping={() => setStep('mapping')}
        />
      )}

      {step === 'decisions' && qualityReport && (
        <CleaningDecisionsStep
          qualityReport={qualityReport}
          decisions={decisions}
          onChangeDecision={(key, val) =>
            setDecisions((prev) => ({ ...prev, [key]: val }))
          }
          onExecuteCleaning={handleExecuteCleaning}
          onBack={() => setStep('quality')}
          isCleaning={isCleaning}
        />
      )}

      {step === 'results' && cleaningResult && (
        <CleaningResultsStep
          businessId={selectedBusinessId}
          uploadId={cleaningResult.upload_id}
          fileName={cleaningResult.file_name}
          summary={cleaningResult.summary}
          cleaningLog={cleaningResult.cleaning_log}
          onStartNewUpload={handleReset}
        />
      )}

      {/* Persistent MySQL Upload History */}
      <UploadHistoryList
        history={history}
        isLoading={loadingHistory}
        onInspectUpload={handleInspectHistoryItem}
        onDownloadOriginal={(uploadId, fileName) =>
          downloadOriginalDataset(selectedBusinessId, uploadId, fileName)
        }
      />
    </div>
  );
}
