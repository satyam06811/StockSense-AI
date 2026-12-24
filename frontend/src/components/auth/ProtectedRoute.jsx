import React from 'react';
import { Navigate, Outlet, useLocation } from 'react-router-dom';
import { Boxes } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { Skeleton } from '../ui/Skeleton';

export default function ProtectedRoute() {
  const { isAuthenticated, isLoading } = useAuth();
  const location = useLocation();

  if (isLoading) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center bg-[#F8FAFC] px-4">
        <div className="w-full max-w-sm rounded-xl border border-[#E2E8F0] bg-white p-6 shadow-card">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-[#6366F1] text-white">
              <Boxes className="h-5 w-5" />
            </div>
            <div className="flex-1 space-y-2">
              <Skeleton className="h-3.5 w-32" />
              <Skeleton className="h-2.5 w-24" />
            </div>
          </div>
          <div className="mt-5 space-y-2.5">
            <Skeleton className="h-3 w-full" />
            <Skeleton className="h-3 w-4/5" />
          </div>
        </div>
      </div>
    );
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  return <Outlet />;
}
