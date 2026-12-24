import React from 'react';
import { Boxes, BrainCircuit, LineChart, ShieldCheck } from 'lucide-react';

const HIGHLIGHTS = [
  {
    title: 'Intelligent Sales Analytics',
    description: 'Track revenue velocity, category mix, and store-level margins.',
    icon: LineChart,
  },
  {
    title: 'AI-Powered Demand Forecasting',
    description: 'Anticipate seasonal demand shifts with ML forecasting pipelines.',
    icon: BrainCircuit,
  },
  {
    title: 'Smart Inventory Intelligence',
    description: 'Prevent costly stockouts with dynamic reorder thresholds.',
    icon: ShieldCheck,
  },
];

export default function AuthBrandPanel() {
  return (
    <div className="relative hidden flex-col justify-between overflow-hidden bg-[#0B1220] p-10 text-white lg:flex lg:col-span-6 xl:col-span-5">
      {/* Subtle architectural grid background */}
      <div
        className="pointer-events-none absolute inset-0 opacity-[0.06]"
        style={{
          backgroundImage:
            'linear-gradient(to right, #94a3b8 1px, transparent 1px), linear-gradient(to bottom, #94a3b8 1px, transparent 1px)',
          backgroundSize: '36px 36px',
        }}
      />

      {/* Brand Mark */}
      <div className="relative z-10 flex items-center gap-3">
        <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#6366F1] text-white shadow-sm ring-1 ring-indigo-400/30">
          <Boxes className="h-5 w-5" />
        </div>
        <div>
          <span className="block text-base font-semibold tracking-tight text-white">
            StockSense AI
          </span>
          <span className="block text-xs text-slate-400">
            Smart Retail Demand &amp; Inventory Intelligence
          </span>
        </div>
      </div>

      {/* Headline + Custom Abstract Analytics Visual */}
      <div className="relative z-10 my-auto space-y-7 py-8">
        <div>
          <h1 className="text-3xl font-bold leading-tight tracking-tight text-white xl:text-4xl">
            Smarter Retail Decisions Start Here.
          </h1>
          <p className="mt-3 max-w-md text-sm leading-relaxed text-slate-400">
            Unify POS sales data, customer behavior, and inventory operations in
            one multi-tenant retail intelligence workspace.
          </p>
        </div>

        {/* Custom Abstract Analytics Illustration */}
        <div className="rounded-2xl border border-slate-800 bg-[#111827]/90 p-5 shadow-xl">
          <div className="flex items-center justify-between border-b border-slate-800 pb-3">
            <div className="flex items-center gap-2">
              <span className="h-2 w-2 rounded-full bg-[#06B6D4]" />
              <span className="text-xs font-medium text-slate-300">
                Demand &amp; Stock Architecture
              </span>
            </div>
            <span className="rounded-md bg-slate-800 px-2 py-0.5 text-[10px] font-medium text-slate-400">
              Platform Preview
            </span>
          </div>

          <div className="mt-4">
            <svg
              viewBox="0 0 360 110"
              className="h-24 w-full overflow-visible"
              aria-hidden="true"
            >
              <defs>
                <linearGradient id="authChartFill" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="#6366F1" stopOpacity="0.32" />
                  <stop offset="100%" stopColor="#6366F1" stopOpacity="0" />
                </linearGradient>
              </defs>
              <line
                x1="0"
                y1="25"
                x2="360"
                y2="25"
                stroke="#1E293B"
                strokeDasharray="4 4"
              />
              <line
                x1="0"
                y1="60"
                x2="360"
                y2="60"
                stroke="#1E293B"
                strokeDasharray="4 4"
              />
              <line
                x1="0"
                y1="95"
                x2="360"
                y2="95"
                stroke="#1E293B"
                strokeDasharray="4 4"
              />
              <path
                d="M0,88 C45,82 70,58 115,64 C160,70 190,34 240,40 C285,45 315,18 360,14 L360,110 L0,110 Z"
                fill="url(#authChartFill)"
              />
              <path
                d="M0,88 C45,82 70,58 115,64 C160,70 190,34 240,40 C285,45 315,18 360,14"
                fill="none"
                stroke="#6366F1"
                strokeWidth="2.5"
                strokeLinecap="round"
              />
              <path
                d="M240,40 C285,32 320,24 360,10"
                fill="none"
                stroke="#06B6D4"
                strokeWidth="2"
                strokeDasharray="5 4"
                strokeLinecap="round"
              />
              <circle cx="240" cy="40" r="4" fill="#06B6D4" />
              <circle cx="360" cy="14" r="4" fill="#6366F1" />
            </svg>
          </div>

          <div className="mt-3 grid grid-cols-3 gap-2.5 border-t border-slate-800 pt-3">
            <div className="rounded-lg bg-slate-900/90 px-3 py-2">
              <span className="block text-[10px] text-slate-400">Pipeline</span>
              <span className="mt-0.5 block text-xs font-semibold text-white">
                MySQL 8.0
              </span>
            </div>
            <div className="rounded-lg bg-slate-900/90 px-3 py-2">
              <span className="block text-[10px] text-slate-400">Security</span>
              <span className="mt-0.5 block text-xs font-semibold text-[#06B6D4]">
                JWT + Argon2
              </span>
            </div>
            <div className="rounded-lg bg-slate-900/90 px-3 py-2">
              <span className="block text-[10px] text-slate-400">Tenancy</span>
              <span className="mt-0.5 block text-xs font-semibold text-white">
                Business-Scoped
              </span>
            </div>
          </div>
        </div>

        {/* Three Feature Highlights */}
        <div className="space-y-3.5">
          {HIGHLIGHTS.map((item) => {
            const Icon = item.icon;
            return (
              <div key={item.title} className="flex items-start gap-3">
                <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-slate-800/90 text-[#06B6D4] ring-1 ring-slate-700/80">
                  <Icon className="h-4 w-4" />
                </div>
                <div>
                  <h2 className="text-sm font-semibold text-white">
                    {item.title}
                  </h2>
                  <p className="text-xs text-slate-400">{item.description}</p>
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Footer */}
      <p className="relative z-10 text-xs text-slate-500">
        StockSense AI &middot; Retail Demand &amp; Inventory Platform
      </p>
    </div>
  );
}
