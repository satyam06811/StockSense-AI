import {
  LayoutDashboard,
  Database,
  TrendingUp,
  Users,
  BrainCircuit,
  Boxes,
  FileBarChart2,
  Settings,
} from 'lucide-react';

export const NAVIGATION_SECTIONS = [
  {
    label: 'Workspace',
    items: [
      {
        path: '/',
        title: 'Overview',
        subtitle: 'Executive retail & inventory overview',
        icon: LayoutDashboard,
      },
      {
        path: '/data-upload',
        title: 'Data Management',
        subtitle: 'Dataset ingestion & schema validation',
        icon: Database,
      },
    ],
  },
  {
    label: 'Intelligence',
    items: [
      {
        path: '/sales-analytics',
        title: 'Sales Analytics',
        subtitle: 'Revenue trends & SKU velocity',
        icon: TrendingUp,
      },
      {
        path: '/customer-intelligence',
        title: 'Customer Intelligence',
        subtitle: 'Segmentation & purchase behaviour',
        icon: Users,
      },
      {
        path: '/demand-forecasting',
        title: 'Demand Forecasting',
        subtitle: 'Scikit-learn & XGBoost forecasting',
        icon: BrainCircuit,
      },
      {
        path: '/inventory-intelligence',
        title: 'Inventory Intelligence',
        subtitle: 'Stock health & reorder thresholds',
        icon: Boxes,
      },
    ],
  },
  {
    label: 'System',
    items: [
      {
        path: '/reports',
        title: 'Reports',
        subtitle: 'Executive & operational exports',
        icon: FileBarChart2,
      },
      {
        path: '/settings',
        title: 'Settings',
        subtitle: 'Platform & environment diagnostics',
        icon: Settings,
      },
    ],
  },
];

export const ALL_ROUTES = NAVIGATION_SECTIONS.flatMap((section) => section.items);
