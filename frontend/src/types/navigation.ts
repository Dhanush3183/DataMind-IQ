export type NavRoutePath = '/' | '/analysis' | '/forecasting' | '/copilot' | '/reports';

export interface NavItemConfig {
  id: 'overview' | 'analysis' | 'forecasting' | 'copilot' | 'reports';
  label: string;
  path: NavRoutePath;
  pageTitle: string;
  breadcrumb: string;
}
