import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider } from './context/AuthContext';
import { ToastProvider } from './context/ToastContext';
import ProtectedRoute from './components/auth/ProtectedRoute';
import PublicOnlyRoute from './components/auth/PublicOnlyRoute';
import AppLayout from './components/layout/AppLayout';
import LoginPage from './pages/LoginPage';
import RegisterPage from './pages/RegisterPage';
import DashboardPage from './pages/DashboardPage';
import DataUploadPage from './pages/DataUploadPage';
import SalesAnalyticsPage from './pages/SalesAnalyticsPage';
import CustomerIntelligencePage from './pages/CustomerIntelligencePage';
import DemandForecastingPage from './pages/DemandForecastingPage';
import InventoryIntelligencePage from './pages/InventoryIntelligencePage';
import ReportsPage from './pages/ReportsPage';
import SettingsPage from './pages/SettingsPage';

export default function App() {
  return (
    <BrowserRouter>
      <ToastProvider>
        <AuthProvider>
          <Routes>
            {/* Public authentication routes */}
            <Route element={<PublicOnlyRoute />}>
              <Route path="/login" element={<LoginPage />} />
              <Route path="/register" element={<RegisterPage />} />
            </Route>

            {/* Protected application shell routes */}
            <Route element={<ProtectedRoute />}>
              <Route element={<AppLayout />}>
                <Route path="/" element={<DashboardPage />} />
                <Route path="/data-upload" element={<DataUploadPage />} />
                <Route
                  path="/sales-analytics"
                  element={<SalesAnalyticsPage />}
                />
                <Route
                  path="/customer-intelligence"
                  element={<CustomerIntelligencePage />}
                />
                <Route
                  path="/demand-forecasting"
                  element={<DemandForecastingPage />}
                />
                <Route
                  path="/inventory-intelligence"
                  element={<InventoryIntelligencePage />}
                />
                <Route path="/reports" element={<ReportsPage />} />
                <Route path="/settings" element={<SettingsPage />} />
              </Route>
            </Route>

            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </AuthProvider>
      </ToastProvider>
    </BrowserRouter>
  );
}
