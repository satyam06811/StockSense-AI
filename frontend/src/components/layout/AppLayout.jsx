import React, { useCallback, useEffect, useState } from 'react';
import { Outlet, useLocation, useNavigate } from 'react-router-dom';
import Sidebar from './Sidebar';
import Navbar from './Navbar';
import PageTransition from '../ui/PageTransition';
import { fetchApiHealth } from '../../services/healthService';
import { useAuth } from '../../context/AuthContext';
import { useToast } from '../../context/ToastContext';

export default function AppLayout() {
  const location = useLocation();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [apiHealth, setApiHealth] = useState(null);
  const [healthError, setHealthError] = useState(null);
  const [isCheckingHealth, setIsCheckingHealth] = useState(false);

  const { logout } = useAuth();
  const { addToast } = useToast();
  const navigate = useNavigate();

  const checkHealth = useCallback(async () => {
    setIsCheckingHealth(true);
    setHealthError(null);
    try {
      const data = await fetchApiHealth();
      setApiHealth(data);
    } catch (err) {
      setApiHealth(null);
      setHealthError(err?.message || 'Unable to reach backend API');
    } finally {
      setIsCheckingHealth(false);
    }
  }, []);

  useEffect(() => {
    checkHealth();
  }, [checkHealth]);

  const handleLogout = useCallback(async () => {
    await logout();
    addToast({
      title: 'Signed out',
      description: 'Your session has been securely closed.',
      variant: 'info',
    });
    navigate('/login', { replace: true });
  }, [logout, addToast, navigate]);

  return (
    <div className="flex h-screen overflow-hidden bg-[#F8FAFC]">
      <Sidebar
        isOpen={sidebarOpen}
        onClose={() => setSidebarOpen(false)}
        isCollapsed={sidebarCollapsed}
        onToggleCollapse={() => setSidebarCollapsed((prev) => !prev)}
        onLogout={handleLogout}
      />

      <div className="flex min-w-0 flex-1 flex-col overflow-hidden">
        <Navbar
          onMenuClick={() => setSidebarOpen(true)}
          apiHealth={apiHealth}
          isCheckingHealth={isCheckingHealth}
          onRefreshHealth={checkHealth}
          onLogout={handleLogout}
        />

        <main className="flex-1 overflow-y-auto px-4 py-6 sm:px-6 lg:px-8">
          <div className="mx-auto max-w-7xl">
            <PageTransition key={location.pathname}>
              <Outlet
                context={{
                  apiHealth,
                  healthError,
                  isCheckingHealth,
                  refreshHealth: checkHealth,
                }}
              />
            </PageTransition>
          </div>
        </main>
      </div>
    </div>
  );
}
