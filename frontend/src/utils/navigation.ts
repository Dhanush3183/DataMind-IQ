import type { NavItemConfig } from '@/types/navigation';

export const NAVIGATION_ITEMS: readonly NavItemConfig[] = [
  {
    id: 'overview',
    label: 'Overview',
    path: '/',
    pageTitle: 'Overview',
    breadcrumb: 'Workspace',
  },
  {
    id: 'analysis',
    label: 'Data Analysis',
    path: '/analysis',
    pageTitle: 'Data Analysis',
    breadcrumb: 'Workspace',
  },
  {
    id: 'forecasting',
    label: 'Forecasting',
    path: '/forecasting',
    pageTitle: 'Predictive Analytics',
    breadcrumb: 'Workspace',
  },
  {
    id: 'copilot',
    label: 'AI Copilot',
    path: '/copilot',
    pageTitle: 'DataMind Copilot',
    breadcrumb: 'Workspace',
  },
  {
    id: 'reports',
    label: 'Reports',
    path: '/reports',
    pageTitle: 'Business Reports',
    breadcrumb: 'Workspace',
  },
] as const;

export function findNavItemByPath(pathname: string): NavItemConfig | undefined {
  return NAVIGATION_ITEMS.find((item) => item.path === pathname);
}
