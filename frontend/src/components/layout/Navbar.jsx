import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import {
  Bell,
  ChevronDown,
  ChevronRight,
  HelpCircle,
  LogOut,
  Menu,
  RefreshCw,
  Search,
  Settings,
  User,
} from 'lucide-react';
import { ALL_ROUTES } from '../../config/navigation';
import { useAuth } from '../../context/AuthContext';

function getInitials(name) {
  if (!name) return 'SS';
  const parts = name.trim().split(/\s+/);
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase();
}

export default function Navbar({
  onMenuClick,
  apiHealth,
  isCheckingHealth,
  onRefreshHealth,
  onLogout,
}) {
  const location = useLocation();
  const navigate = useNavigate();
  const { user, selectedBusiness } = useAuth();

  const [searchQuery, setSearchQuery] = useState('');
  const [searchOpen, setSearchOpen] = useState(false);
  const [activeMenu, setActiveMenu] = useState(null); // 'notifications' | 'help' | 'profile' | null
  const navRef = useRef(null);

  const currentRoute =
    ALL_ROUTES.find((route) => route.path === location.pathname) ||
    ALL_ROUTES[0];

  const isApiOnline = apiHealth?.status === 'healthy';

  const searchResults = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (!q) return ALL_ROUTES;
    return ALL_ROUTES.filter(
      (route) =>
        route.title.toLowerCase().includes(q) ||
        route.subtitle.toLowerCase().includes(q)
    );
  }, [searchQuery]);

  useEffect(() => {
    function handleOutsideClick(event) {
      if (navRef.current && !navRef.current.contains(event.target)) {
        setSearchOpen(false);
        setActiveMenu(null);
      }
    }
    document.addEventListener('mousedown', handleOutsideClick);
    return () => document.removeEventListener('mousedown', handleOutsideClick);
  }, []);

  const handleSelectRoute = (path) => {
    setSearchQuery('');
    setSearchOpen(false);
    navigate(path);
  };

  return (
    <header
      ref={navRef}
      className="sticky top-0 z-30 flex h-16 shrink-0 items-center justify-between gap-4 border-b border-[#E2E8F0] bg-white/95 px-4 backdrop-blur-sm sm:px-6"
    >
      {/* Left: Mobile toggle + Breadcrumb */}
      <div className="flex min-w-0 items-center gap-3">
        <button
          type="button"
          onClick={onMenuClick}
          className="rounded-lg p-2 text-[#64748B] hover:bg-slate-100 hover:text-[#111827] lg:hidden"
          aria-label="Open navigation menu"
        >
          <Menu className="h-5 w-5" />
        </button>

        <nav aria-label="Breadcrumb" className="flex items-center gap-1.5 text-sm">
          <span className="hidden font-medium text-[#64748B] sm:inline">
            StockSense AI
          </span>
          <ChevronRight className="hidden h-3.5 w-3.5 text-slate-400 sm:inline" />
          <span className="truncate font-semibold text-[#111827]">
            {currentRoute.title}
          </span>
        </nav>
      </div>

      {/* Center: Global Search UI */}
      <div className="relative hidden max-w-sm flex-1 md:block">
        <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#64748B]" />
        <input
          type="search"
          value={searchQuery}
          onFocus={() => setSearchOpen(true)}
          onChange={(e) => {
            setSearchQuery(e.target.value);
            setSearchOpen(true);
          }}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && searchResults.length > 0) {
              handleSelectRoute(searchResults[0].path);
            }
            if (e.key === 'Escape') {
              setSearchOpen(false);
            }
          }}
          placeholder="Search modules, analytics, settings..."
          aria-label="Global workspace search"
          className="w-full rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] py-1.5 pl-9 pr-3 text-xs text-[#111827] placeholder-[#64748B] transition-colors focus:border-[#6366F1] focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#6366F1]/20"
        />

        {searchOpen && (
          <div className="absolute left-0 right-0 top-full z-40 mt-1.5 overflow-hidden rounded-xl border border-[#E2E8F0] bg-white shadow-lg">
            <div className="border-b border-slate-100 px-3 py-2 text-[11px] font-semibold uppercase tracking-wider text-[#64748B]">
              Jump to Page
            </div>
            {searchResults.length > 0 ? (
              <ul className="max-h-64 overflow-y-auto py-1">
                {searchResults.map((route) => {
                  const Icon = route.icon;
                  return (
                    <li key={route.path}>
                      <button
                        type="button"
                        onClick={() => handleSelectRoute(route.path)}
                        className="flex w-full items-center gap-2.5 px-3 py-2 text-left text-xs transition-colors hover:bg-slate-50"
                      >
                        <Icon className="h-4 w-4 shrink-0 text-[#6366F1]" />
                        <div className="min-w-0">
                          <p className="font-medium text-[#111827]">
                            {route.title}
                          </p>
                          <p className="truncate text-[11px] text-[#64748B]">
                            {route.subtitle}
                          </p>
                        </div>
                      </button>
                    </li>
                  );
                })}
              </ul>
            ) : (
              <p className="px-3 py-4 text-center text-xs text-[#64748B]">
                No matching modules found.
              </p>
            )}
          </div>
        )}
      </div>

      {/* Right: API Status, Notifications, Help, User Menu */}
      <div className="flex items-center gap-2">
        <button
          type="button"
          onClick={onRefreshHealth}
          title="Re-check FastAPI /api/v1/health"
          className={`hidden items-center gap-2 rounded-full border px-2.5 py-1 text-xs font-medium transition-colors sm:inline-flex ${
            isApiOnline
              ? 'border-emerald-200 bg-emerald-50 text-emerald-700 hover:bg-emerald-100/70'
              : 'border-amber-200 bg-amber-50 text-amber-800 hover:bg-amber-100/70'
          }`}
        >
          <span
            className={`h-1.5 w-1.5 rounded-full ${
              isApiOnline ? 'bg-emerald-500' : 'bg-amber-500'
            }`}
          />
          <span>
            {isCheckingHealth
              ? 'Checking'
              : isApiOnline
                ? 'API Online'
                : 'API Offline'}
          </span>
          <RefreshCw
            className={`h-3 w-3 ${isCheckingHealth ? 'animate-spin' : ''}`}
          />
        </button>

        {/* Notification Icon */}
        <div className="relative">
          <button
            type="button"
            onClick={() =>
              setActiveMenu((prev) =>
                prev === 'notifications' ? null : 'notifications'
              )
            }
            aria-label="Notifications"
            className="relative rounded-lg border border-[#E2E8F0] p-2 text-[#64748B] transition-colors hover:bg-slate-50 hover:text-[#111827]"
          >
            <Bell className="h-4 w-4" />
            <span className="absolute right-1.5 top-1.5 h-1.5 w-1.5 rounded-full bg-[#6366F1]" />
          </button>

          {activeMenu === 'notifications' && (
            <div className="absolute right-0 top-full z-40 mt-2 w-72 rounded-xl border border-[#E2E8F0] bg-white p-3.5 shadow-lg">
              <div className="flex items-center justify-between border-b border-slate-100 pb-2">
                <span className="text-xs font-semibold text-[#111827]">
                  Workspace Notices
                </span>
                <span className="rounded bg-indigo-50 px-1.5 py-0.5 text-[10px] font-semibold text-[#6366F1]">
                  Phase 2
                </span>
              </div>
              <p className="mt-2.5 text-xs leading-relaxed text-[#64748B]">
                Authentication and MySQL business scoping are active. Real-time
                stockout and anomaly alerts will appear here once Phase 3 data
                ingestion runs.
              </p>
            </div>
          )}
        </div>

        {/* Help Icon */}
        <div className="relative">
          <button
            type="button"
            onClick={() =>
              setActiveMenu((prev) => (prev === 'help' ? null : 'help'))
            }
            aria-label="Help & Documentation"
            className="rounded-lg border border-[#E2E8F0] p-2 text-[#64748B] transition-colors hover:bg-slate-50 hover:text-[#111827]"
          >
            <HelpCircle className="h-4 w-4" />
          </button>

          {activeMenu === 'help' && (
            <div className="absolute right-0 top-full z-40 mt-2 w-72 rounded-xl border border-[#E2E8F0] bg-white p-3.5 shadow-lg">
              <p className="text-xs font-semibold text-[#111827]">
                StockSense AI Guide
              </p>
              <p className="mt-1.5 text-xs leading-relaxed text-[#64748B]">
                Use the business selector on the Overview page to switch retail
                tenants. Visit Settings to inspect FastAPI and MySQL database
                diagnostics.
              </p>
              <Link
                to="/settings"
                onClick={() => setActiveMenu(null)}
                className="mt-2.5 inline-block text-xs font-semibold text-[#6366F1] hover:underline"
              >
                Open Diagnostics &rarr;
              </Link>
            </div>
          )}
        </div>

        {/* User Avatar Dropdown */}
        <div className="relative">
          <button
            type="button"
            onClick={() =>
              setActiveMenu((prev) => (prev === 'profile' ? null : 'profile'))
            }
            className="flex items-center gap-2 rounded-lg border border-[#E2E8F0] bg-white py-1 pl-1.5 pr-2.5 text-left transition-colors hover:bg-slate-50"
            aria-label="Account menu"
          >
            <div className="flex h-7 w-7 items-center justify-center rounded-md bg-[#111827] text-xs font-semibold text-white">
              {getInitials(user?.full_name)}
            </div>
            <span className="hidden max-w-[110px] truncate text-xs font-medium text-[#111827] sm:inline">
              {user?.full_name || 'Account'}
            </span>
            <ChevronDown className="h-3.5 w-3.5 text-[#64748B]" />
          </button>

          {activeMenu === 'profile' && (
            <div className="absolute right-0 top-full z-40 mt-2 w-60 overflow-hidden rounded-xl border border-[#E2E8F0] bg-white shadow-lg">
              <div className="border-b border-slate-100 px-3.5 py-3">
                <p className="truncate text-xs font-semibold text-[#111827]">
                  {user?.full_name}
                </p>
                <p className="truncate text-[11px] text-[#64748B]">
                  {user?.email}
                </p>
                {selectedBusiness && (
                  <p className="mt-1 truncate text-[11px] font-medium text-[#6366F1]">
                    {selectedBusiness.business_name}
                  </p>
                )}
              </div>
              <div className="py-1">
                <Link
                  to="/settings"
                  onClick={() => setActiveMenu(null)}
                  className="flex items-center gap-2.5 px-3.5 py-2 text-xs text-[#111827] hover:bg-slate-50"
                >
                  <User className="h-3.5 w-3.5 text-[#64748B]" />
                  <span>Profile &amp; Diagnostics</span>
                </Link>
                <Link
                  to="/settings"
                  onClick={() => setActiveMenu(null)}
                  className="flex items-center gap-2.5 px-3.5 py-2 text-xs text-[#111827] hover:bg-slate-50"
                >
                  <Settings className="h-3.5 w-3.5 text-[#64748B]" />
                  <span>Workspace Settings</span>
                </Link>
                <button
                  type="button"
                  onClick={() => {
                    setActiveMenu(null);
                    onLogout();
                  }}
                  className="flex w-full items-center gap-2.5 px-3.5 py-2 text-left text-xs font-medium text-rose-600 hover:bg-rose-50"
                >
                  <LogOut className="h-3.5 w-3.5" />
                  <span>Sign Out</span>
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
