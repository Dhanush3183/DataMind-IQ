export type CopilotMessageRole = 'user' | 'assistant';

export type CopilotChartType = 'bar' | 'line' | 'scatter' | 'donut' | 'heatmap' | 'area';

export type AgentName =
  | 'supervisor'
  | 'dataset_intelligence'
  | 'business_analytics'
  | 'forecasting'
  | 'scenario_inventory'
  | 'visualization'
  | 'business_insights'
  | 'validation'
  | 'response_composer'
  | 'general_assistant';

export type AgentActivityStatus = 'waiting' | 'working' | 'completed' | 'failed' | 'skipped';

export interface AgentActivityItem {
  agent: AgentName;
  display_name: string;
  status: AgentActivityStatus;
  summary: string;
  tool_calls_count: number;
  duration_ms: number | null;
}

export interface BusinessRecommendation {
  title: string;
  finding: string;
  importance: 'high' | 'medium' | 'low';
  evidence_ids: string[];
  suggested_action: string;
  metric_to_monitor: string;
  assumptions: string[];
  limitations: string[];
}

export interface WorkflowSummary {
  intent: string;
  complexity: 'general' | 'simple' | 'multi_domain' | 'clarification';
  needs_clarification: boolean;
  clarification_question: string | null;
  validation_status: 'passed' | 'passed_with_warnings' | 'partial' | 'failed';
  discrepancies: string[];
  rejected_findings_count: number;
}

export interface ExecutionMetadata {
  agents_used: string[];
  tool_calls: number;
  gemini_calls: number;
  graph_steps: number;
  parallel_tasks_run: number;
  duration_ms: number;
}

export type CopilotResponseStatus =
  | 'success'
  | 'unavailable'
  | 'rate_limited'
  | 'configuration_required'
  | 'blocked';

export interface CopilotEvidenceItem {
  evidence_id?: string | null;
  source_agent?: string | null;
  tool: string;
  title: string;
  metric: string | null;
  group_by: string | null;
  date_column: string | null;
  method: string | null;
  result_summary: string;
  values: Record<string, string | number | boolean | null>;
  limitations?: string[];
}

export interface CopilotChartSeries {
  name: string;
  x: Array<string | number | null>;
  y: Array<number | null>;
  mode?: 'lines' | 'lines+markers' | 'markers' | null;
  dashed?: boolean;
}

export interface CopilotHeatmapData {
  x_labels: string[];
  y_labels: string[];
  z: Array<Array<number | null>>;
}

export interface CopilotVisualization {
  chart_type: CopilotChartType;
  title: string;
  subtitle?: string | null;
  x_label?: string | null;
  y_label?: string | null;
  series: CopilotChartSeries[];
  heatmap?: CopilotHeatmapData | null;
  value_format: 'number' | 'currency' | 'percentage';
  currency?: string | null;
}

export interface CopilotResponseMetadata {
  model: string;
  api_interface: 'generate_content';
  tool_rounds: number;
  tool_calls_executed: number;
  duration_ms: number;
  rate_limit_remaining: number | null;
}

export interface CopilotChatResponse {
  status: CopilotResponseStatus;
  conversation_id: string;
  message: {
    role: 'assistant';
    content: string;
  };
  agent_activity?: AgentActivityItem[];
  workflow_summary?: WorkflowSummary | null;
  evidence: CopilotEvidenceItem[];
  recommendations?: BusinessRecommendation[];
  used_tools: string[];
  visualization: CopilotVisualization | null;
  visualizations?: CopilotVisualization[];
  suggested_followups: string[];
  warnings: string[];
  metadata: CopilotResponseMetadata;
  execution_metadata?: ExecutionMetadata | null;
}

export interface CopilotStatusResponse {
  configured: boolean;
  model: string;
  api_interface: 'generate_content';
  orchestration?: 'langgraph_multi_agent';
  max_question_length: number;
  max_history_turns: number;
  max_tool_rounds: number;
  rate_limit_per_minute: number;
  tool_count: number;
  tools: string[];
  agents?: string[];
  privacy_note: string;
}

export interface CopilotMessage {
  id: string;
  role: CopilotMessageRole;
  content: string;
  createdAt: string;
  status?: CopilotResponseStatus | 'error';
  agentActivity?: AgentActivityItem[];
  workflowSummary?: WorkflowSummary | null;
  evidence?: CopilotEvidenceItem[];
  recommendations?: BusinessRecommendation[];
  usedTools?: string[];
  visualization?: CopilotVisualization | null;
  visualizations?: CopilotVisualization[];
  suggestedFollowups?: string[];
  warnings?: string[];
  metadata?: CopilotResponseMetadata;
  executionMetadata?: ExecutionMetadata | null;
}

export type CopilotStage =
  | 'idle'
  | 'preparing'
  | 'analyzing'
  | 'synthesizing';
