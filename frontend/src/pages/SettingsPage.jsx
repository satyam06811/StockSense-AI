import React, { useEffect, useState } from 'react';
import { useOutletContext } from 'react-router-dom';
import {
  Building2,
  Database,
  Layers,
  RefreshCw,
  Server,
  UserCheck,
} from 'lucide-react';
import PageHeader from '../components/ui/PageHeader';
import Badge from '../components/ui/Badge';
import Card from '../components/ui/Card';
import Button from '../components/ui/Button';
import { Skeleton } from '../components/ui/Skeleton';
import { fetchSystemModules } from '../services/healthService';
import { useAuth } from '../context/AuthContext';

export default function SettingsPage() {
  const { apiHealth, healthError, isCheckingHealth, refreshHealth } =
    useOutletContext();
  const { user, businesses, selectedBusinessId, setSelectedBusinessId } =
    useAuth();
  const [modulesData, setModulesData] = useState(null);
  const [modulesError, setModulesError] = useState(null);

  useEffect(() => {
    let active = true;
    fetchSystemModules()
      .then((data) => {
        if (active) {
          setModulesData(data);
          setModulesError(null);
        }
      })
      .catch((err) => {
        if (active) {
          setModulesError(err?.message || 'Unable to load module status');
        }
      });
    return () => {
      active = false;
    };
  }, [apiHealth]);

  const isApiOnline = apiHealth?.status === 'healthy';
  const isDbConnected = apiHealth?.database?.status === 'connected';

  return (
    <div className="space-y-6">
      <PageHeader
        title="Settings & Diagnostics"
        description="Account profile, retail business tenancy, backend API health, and MySQL status."
        badge={<Badge variant="indigo">Phase 2 Active</Badge>}
        actions={
          <Button
            variant="secondary"
            size="sm"
            onClick={refreshHealth}
            loading={isCheckingHealth}
          >
            {!isCheckingHealth && <RefreshCw className="h-3.5 w-3.5" />}
            <span>Re-check Health</span>
          </Button>
        }
      />

      {/* User Profile & Businesses */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card
          title="Authenticated Profile"
          subtitle="Loaded via JWT GET /api/v1/auth/me"
          action={<Badge variant="success">Authenticated</Badge>}
        >
          <dl className="divide-y divide-slate-100 text-xs">
            <div className="flex justify-between py-2.5">
              <dt className="text-[#64748B]">Full Name</dt>
              <dd className="font-medium text-[#111827]">
                {user?.full_name || '--'}
              </dd>
            </div>
            <div className="flex justify-between py-2.5">
              <dt className="text-[#64748B]">Email Address</dt>
              <dd className="font-medium text-[#111827]">
                {user?.email || '--'}
              </dd>
            </div>
            <div className="flex justify-between py-2.5">
              <dt className="text-[#64748B]">Account Created</dt>
              <dd className="text-[#64748B]">
                {user?.created_at
                  ? new Date(user.created_at).toLocaleDateString()
                  : '--'}
              </dd>
            </div>
          </dl>
        </Card>

        <Card
          title="Owned Retail Businesses"
          subtitle="Strict tenant isolation enforced per user_id"
          action={
            <Badge variant="info">
              <UserCheck className="h-3 w-3" />
              <span>{businesses.length} Tenant(s)</span>
            </Badge>
          }
        >
          {businesses.length > 0 ? (
            <div className="space-y-2.5">
              {businesses.map((biz) => {
                const isSelected = biz.id === selectedBusinessId;
                return (
                  <button
                    key={biz.id}
                    type="button"
                    onClick={() => setSelectedBusinessId(biz.id)}
                    className={`flex w-full items-center justify-between rounded-lg border px-3.5 py-2.5 text-left text-xs transition-colors ${
                      isSelected
                        ? 'border-[#6366F1] bg-indigo-50/50'
                        : 'border-[#E2E8F0] bg-[#F8FAFC] hover:bg-slate-100/70'
                    }`}
                  >
                    <div className="flex items-center gap-2.5">
                      <Building2 className="h-4 w-4 text-[#6366F1]" />
                      <div>
                        <p className="font-semibold text-[#111827]">
                          {biz.business_name}
                        </p>
                        <p className="text-[11px] text-[#64748B]">
                          Type: {biz.business_type || 'Retail'}
                        </p>
                      </div>
                    </div>
                    <Badge variant={isSelected ? 'indigo' : 'neutral'}>
                      {isSelected ? 'Active' : 'Switch'}
                    </Badge>
                  </button>
                );
              })}
            </div>
          ) : (
            <p className="text-xs text-[#64748B]">No businesses associated.</p>
          )}
        </Card>
      </div>

      {/* Infrastructure Diagnostics */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card
          title="Backend API Service"
          subtitle="Live response from GET /api/v1/health"
          action={
            <Badge variant={isApiOnline ? 'success' : 'danger'}>
              {isApiOnline ? 'Healthy' : 'Unreachable'}
            </Badge>
          }
        >
          {isApiOnline ? (
            <dl className="divide-y divide-slate-100 text-xs">
              <div className="flex justify-between py-2.5">
                <dt className="text-[#64748B]">Application</dt>
                <dd className="font-medium text-[#111827]">
                  {apiHealth.app_name}
                </dd>
              </div>
              <div className="flex justify-between py-2.5">
                <dt className="text-[#64748B]">Version</dt>
                <dd className="font-mono text-[#111827]">{apiHealth.version}</dd>
              </div>
              <div className="flex justify-between py-2.5">
                <dt className="text-[#64748B]">Environment</dt>
                <dd className="font-medium text-[#111827]">
                  {apiHealth.environment}
                </dd>
              </div>
              <div className="flex justify-between py-2.5">
                <dt className="text-[#64748B]">Last Checked (UTC)</dt>
                <dd className="font-mono text-[#64748B]">
                  {new Date(apiHealth.timestamp).toLocaleString()}
                </dd>
              </div>
            </dl>
          ) : (
            <div className="flex items-start gap-3 rounded-lg border border-amber-200 bg-amber-50 p-4 text-xs text-amber-900">
              <Server className="mt-0.5 h-4 w-4 shrink-0" />
              <div>
                <p className="font-semibold">Backend API not reachable</p>
                <p className="mt-1 text-amber-800">
                  {healthError ||
                    'Start the FastAPI server on port 8000 and click Re-check Health.'}
                </p>
              </div>
            </div>
          )}
        </Card>

        <Card
          title="MySQL Database Configuration"
          subtitle="Configured via backend/.env environment variables"
          action={
            <Badge variant={isDbConnected ? 'success' : 'warning'}>
              {apiHealth?.database?.status || 'Unknown'}
            </Badge>
          }
        >
          {apiHealth?.database ? (
            <dl className="divide-y divide-slate-100 text-xs">
              <div className="flex justify-between py-2.5">
                <dt className="text-[#64748B]">Dialect</dt>
                <dd className="font-mono text-[#111827]">
                  {apiHealth.database.dialect}
                </dd>
              </div>
              <div className="flex justify-between py-2.5">
                <dt className="text-[#64748B]">Host</dt>
                <dd className="font-mono text-[#111827]">
                  {apiHealth.database.host}
                </dd>
              </div>
              <div className="flex justify-between py-2.5">
                <dt className="text-[#64748B]">Database Name</dt>
                <dd className="font-mono text-[#111827]">
                  {apiHealth.database.database}
                </dd>
              </div>
              <div className="flex justify-between gap-4 py-2.5">
                <dt className="shrink-0 text-[#64748B]">Detail</dt>
                <dd className="text-right text-[#64748B]">
                  {apiHealth.database.detail}
                </dd>
              </div>
            </dl>
          ) : (
            <div className="flex items-start gap-3 rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-4 text-xs text-[#64748B]">
              <Database className="mt-0.5 h-4 w-4 shrink-0 text-slate-400" />
              <span>
                Database diagnostics will appear once the backend API is online.
              </span>
            </div>
          )}
        </Card>
      </div>

      {/* System Modules Registry */}
      <Card
        title="Platform Module Registry"
        subtitle="Module readiness reported by GET /api/v1/system/modules"
        action={<Badge variant="neutral">Architecture Overview</Badge>}
      >
        {modulesData?.modules ? (
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
            {modulesData.modules.map((mod) => (
              <div
                key={mod.id}
                className="flex items-start justify-between gap-3 rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-3.5"
              >
                <div className="flex items-start gap-2.5">
                  <Layers className="mt-0.5 h-4 w-4 shrink-0 text-[#6366F1]" />
                  <div>
                    <p className="text-xs font-semibold text-[#111827]">
                      {mod.name}
                    </p>
                    <p className="mt-0.5 text-xs text-[#64748B]">
                      {mod.description}
                    </p>
                  </div>
                </div>
                <Badge variant="neutral" className="shrink-0">
                  {mod.phase_status}
                </Badge>
              </div>
            ))}
          </div>
        ) : modulesError ? (
          <p className="text-xs text-[#64748B]">{modulesError}</p>
        ) : (
          <div className="space-y-2.5">
            <Skeleton className="h-12 w-full" />
            <Skeleton className="h-12 w-full" />
          </div>
        )}
      </Card>
    </div>
  );
}
