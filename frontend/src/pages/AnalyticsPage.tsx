import React, { useEffect, useState } from 'react';
import {
  BarChart3,
  Bot,
  Building2,
  CheckCircle2,
  Compass,
  Filter,
  Info,
  Loader2,
  MapPin,
  RefreshCw,
  Send,
  ShieldAlert,
  Sparkles,
  TrendingUp,
  Users,
  Wallet,
} from 'lucide-react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Card } from '../components/Card';
import { EmptyState } from '../components/EmptyState';
import { FormattedMessage } from '../components/FormattedMessage';
import { MetricCard } from '../components/MetricCard';
import { PageHeader } from '../components/PageHeader';
import { SkeletonCard } from '../components/Skeleton';
import { useAuth } from '../contexts/AuthContext';
import { apiClient } from '../services/api';
import type {
  AIInsightsResponse,
  AnalyticsOverview,
  ConversionAnalyticsResponse,
  LeadSourceAnalyticsResponse,
  PropertyDemandResponse,
  RepPerformanceResponse,
  RevenueForecastResponse,
  SalesFunnelResponse,
} from '../types';

function formatInrCompact(val: number): string {
  if (!val || Number.isNaN(val)) return '₹0';
  if (val >= 10_000_000) return `₹${(val / 10_000_000).toFixed(2)} Cr`;
  if (val >= 100_000) return `₹${(val / 100_000).toFixed(1)} L`;
  return `₹${Math.round(val).toLocaleString('en-IN')}`;
}

const CHART_COLORS = ['#4F46E5', '#10B981', '#F59E0B', '#0EA5E9', '#EC4899', '#8B5CF6'];

const BI_SUGGESTED_QUESTIONS = [
  'Which leads should my team prioritize today?',
  'Which sales representatives have the highest conversion rates?',
  'Which localities have the highest buyer demand?',
  'Which properties are receiving the most interest?',
  'What actions can improve this month’s sales performance?',
];

export const AnalyticsPage: React.FC = () => {
  const { user } = useAuth();
  const isAdminOrManager = user?.role === 'admin' || user?.role === 'sales_manager';

  // Filter state
  const [datePreset, setDatePreset] = useState<'all' | '7d' | '30d' | '90d' | 'custom'>('all');
  const [startDate, setStartDate] = useState<string>('');
  const [endDate, setEndDate] = useState<string>('');
  const [cityFilter, setCityFilter] = useState<string>('all');
  const [sourceFilter, setSourceFilter] = useState<string>('all');
  const [repFilter, setRepFilter] = useState<string>('all');

  // Data state
  const [overview, setOverview] = useState<AnalyticsOverview | null>(null);
  const [funnel, setFunnel] = useState<SalesFunnelResponse | null>(null);
  const [conversions, setConversions] = useState<ConversionAnalyticsResponse | null>(null);
  const [sources, setSources] = useState<LeadSourceAnalyticsResponse | null>(null);
  const [reps, setReps] = useState<RepPerformanceResponse | null>(null);
  const [demand, setDemand] = useState<PropertyDemandResponse | null>(null);
  const [forecast, setForecast] = useState<RevenueForecastResponse | null>(null);

  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  // AI BI Assistant state
  const [biQuestion, setBiQuestion] = useState<string>('');
  const [biLoading, setBiLoading] = useState<boolean>(false);
  const [biResponse, setBiResponse] = useState<AIInsightsResponse | null>(null);
  const [biError, setBiError] = useState<string | null>(null);

  const applyPreset = (preset: 'all' | '7d' | '30d' | '90d' | 'custom') => {
    setDatePreset(preset);
    if (preset === 'all') {
      setStartDate('');
      setEndDate('');
    } else if (preset !== 'custom') {
      const days = preset === '7d' ? 7 : preset === '30d' ? 30 : 90;
      const end = new Date();
      const start = new Date();
      start.setDate(end.getDate() - days);
      setStartDate(start.toISOString().slice(0, 10));
      setEndDate(end.toISOString().slice(0, 10));
    }
  };

  const buildFilterParams = () => ({
    start_date: startDate || undefined,
    end_date: endDate || undefined,
    city: cityFilter !== 'all' ? cityFilter : undefined,
    lead_source: sourceFilter !== 'all' ? sourceFilter : undefined,
    rep_id: repFilter !== 'all' ? Number(repFilter) : undefined,
  });

  const loadAllAnalytics = async () => {
    setLoading(true);
    setError(null);
    const params = buildFilterParams();
    try {
      const [ov, fn, cv, sr, rp, dm, fc] = await Promise.all([
        apiClient.getAnalyticsOverview(params),
        apiClient.getSalesFunnel(params),
        apiClient.getConversionAnalytics(params),
        apiClient.getLeadSourcesAnalytics(params),
        apiClient.getRepresentativesAnalytics(params),
        apiClient.getPropertyDemandAnalytics(params),
        apiClient.getRevenueForecastAnalytics(params),
      ]);
      setOverview(ov);
      setFunnel(fn);
      setConversions(cv);
      setSources(sr);
      setReps(rp);
      setDemand(dm);
      setForecast(fc);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load analytics dashboard.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadAllAnalytics();
  }, [startDate, endDate, cityFilter, sourceFilter, repFilter]);

  const handleAskBI = async (questionText?: string) => {
    const q = (questionText || biQuestion).trim();
    if (!q || biLoading) return;
    setBiQuestion(q);
    setBiLoading(true);
    setBiError(null);
    try {
      const res = await apiClient.generateAIInsights({
        question: q,
        ...buildFilterParams(),
      });
      setBiResponse(res);
    } catch (err) {
      setBiError(err instanceof Error ? err.message : 'Failed to generate AI BI insights.');
    } finally {
      setBiLoading(false);
    }
  };

  const availableCities = demand?.top_cities.map((c) => c.name) || [];
  const availableSources = sources?.sources.map((s) => s.source) || [];
  const availableReps = reps?.representatives || [];

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Executive & Predictive Telemetry"
        title="Advanced Business Intelligence"
        description="Real-time sales funnel analytics, representative KPIs, property demand intelligence, and weighted pipeline forecasting backed strictly by PropNexa CRM data."
        actions={
          <button
            type="button"
            onClick={() => void loadAllAnalytics()}
            disabled={loading}
            className="inline-flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 shadow-card hover:bg-slate-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
            Recalculate
          </button>
        }
      />

      {/* Filter Bar */}
      <Card className="p-4">
        <div className="flex flex-wrap items-center gap-3">
          <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-600">
            <Filter className="h-3.5 w-3.5 text-propnexa-600" />
            <span>Period:</span>
          </div>
          <div className="flex items-center gap-1 rounded-xl bg-slate-100 p-1 text-xs">
            {(['all', '7d', '30d', '90d', 'custom'] as const).map((p) => (
              <button
                key={p}
                type="button"
                onClick={() => applyPreset(p)}
                className={`rounded-lg px-2.5 py-1 font-semibold transition-colors ${
                  datePreset === p
                    ? 'bg-white text-slate-900 shadow-xs'
                    : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                {p === 'all' ? 'All Time' : p === 'custom' ? 'Custom' : p.toUpperCase()}
              </button>
            ))}
          </div>

          {datePreset === 'custom' && (
            <div className="flex items-center gap-2 text-xs">
              <input
                type="date"
                value={startDate}
                onChange={(e) => setStartDate(e.target.value)}
                className="rounded-xl border border-slate-200 px-2.5 py-1.5 text-xs"
              />
              <span className="text-slate-400">to</span>
              <input
                type="date"
                value={endDate}
                onChange={(e) => setEndDate(e.target.value)}
                className="rounded-xl border border-slate-200 px-2.5 py-1.5 text-xs"
              />
            </div>
          )}

          <select
            value={cityFilter}
            onChange={(e) => setCityFilter(e.target.value)}
            className="rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700"
          >
            <option value="all">All Cities</option>
            {availableCities.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>

          <select
            value={sourceFilter}
            onChange={(e) => setSourceFilter(e.target.value)}
            className="rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700"
          >
            <option value="all">All Sources</option>
            {availableSources.map((s) => (
              <option key={s} value={s}>
                {s.replace('_', ' ')}
              </option>
            ))}
          </select>

          {isAdminOrManager && (
            <select
              value={repFilter}
              onChange={(e) => setRepFilter(e.target.value)}
              className="rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700"
            >
              <option value="all">All Representatives</option>
              {availableReps.map((r) => (
                <option key={r.rep_id} value={r.rep_id}>
                  {r.rep_name}
                </option>
              ))}
            </select>
          )}
        </div>
      </Card>

      {error ? (
        <EmptyState
          icon={BarChart3}
          tone="warning"
          title="Analytics service unavailable"
          description={error}
        />
      ) : loading ? (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <SkeletonCard />
          <SkeletonCard />
          <SkeletonCard />
        </div>
      ) : (
        <>
          {/* Overview KPI Row */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
            <MetricCard
              label="Total Leads"
              value={overview?.total_leads ?? 0}
              sublabel={`${overview?.hot_leads ?? 0} HOT · ${overview?.warm_leads ?? 0} WARM`}
              icon={Users}
              accent="indigo"
            />
            <MetricCard
              label="Qualified Leads"
              value={overview?.qualified_leads ?? 0}
              sublabel="Qualified / Visit / Negotiation"
              icon={CheckCircle2}
              accent="sky"
            />
            <MetricCard
              label="Converted Leads"
              value={overview?.converted_leads ?? 0}
              sublabel={`${overview?.lost_leads ?? 0} closed lost`}
              icon={Sparkles}
              accent="emerald"
            />
            <MetricCard
              label="Conversion Rate"
              value={`${overview?.lead_conversion_rate ?? 0}%`}
              sublabel={`Avg Score: ${overview?.average_lead_score ?? 0}/100`}
              icon={TrendingUp}
              accent="amber"
            />
            <MetricCard
              label="Active Pipeline (Est.)"
              value={formatInrCompact(overview?.active_pipeline_value ?? 0)}
              sublabel={`${forecast?.eligible_active_leads ?? 0} open opportunities`}
              icon={Building2}
              accent="indigo"
            />
            <MetricCard
              label="Weighted Pipeline (Est.)"
              value={formatInrCompact(overview?.weighted_pipeline_value ?? 0)}
              sublabel="Value × est. probability"
              icon={Wallet}
              accent="emerald"
            />
          </div>

          {/* AI Business Intelligence Assistant + Automated Insights */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
            <Card className="lg:col-span-8 p-5 border-propnexa-200/80 bg-gradient-to-br from-white to-propnexa-50/30">
              <div className="flex items-center justify-between gap-2 border-b border-slate-100 pb-3">
                <div className="flex items-center gap-2">
                  <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-propnexa-600 text-white">
                    <Bot className="h-4 w-4" />
                  </div>
                  <div>
                    <h2 className="font-display text-sm font-bold text-slate-900">
                      AI Business Intelligence Assistant
                    </h2>
                    <p className="text-[11px] text-slate-500">
                      Ask natural-language questions grounded strictly in live backend analytics
                    </p>
                  </div>
                </div>
                <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[10px] font-bold text-slate-600">
                  Scope: {reps?.rbac_scope === 'self_only' ? 'My Data Only' : 'Agency-Wide'}
                </span>
              </div>

              <div className="mt-3 flex flex-wrap gap-1.5">
                {BI_SUGGESTED_QUESTIONS.map((q) => (
                  <button
                    key={q}
                    type="button"
                    onClick={() => void handleAskBI(q)}
                    className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-[11px] font-medium text-slate-700 hover:border-propnexa-400 hover:bg-propnexa-50 transition-colors"
                  >
                    {q}
                  </button>
                ))}
              </div>

              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  void handleAskBI();
                }}
                className="mt-3 flex gap-2"
              >
                <input
                  type="text"
                  value={biQuestion}
                  onChange={(e) => setBiQuestion(e.target.value)}
                  placeholder="Ask e.g. 'Which localities have the highest buyer demand?' or 'Why did conversion change?'"
                  className="flex-1 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs focus:border-propnexa-500 focus:outline-none"
                />
                <button
                  type="submit"
                  disabled={biLoading || !biQuestion.trim()}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-propnexa-600 px-4 py-2 text-xs font-semibold text-white hover:bg-propnexa-700 disabled:opacity-50"
                >
                  {biLoading ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : (
                    <Send className="h-3.5 w-3.5" />
                  )}
                  Analyze
                </button>
              </form>

              {biError && (
                <div className="mt-3 rounded-xl bg-rose-50 p-3 text-xs text-rose-700">
                  {biError}
                </div>
              )}

              {biResponse && (
                <div className="mt-4 rounded-xl border border-slate-200 bg-white p-4 space-y-3 text-xs shadow-xs">
                  <FormattedMessage content={biResponse.answer} />
                  {biResponse.recommended_actions.length > 0 && (
                    <div className="rounded-lg bg-indigo-50/70 p-2.5">
                      <p className="font-bold text-indigo-900 mb-1">Recommended Actions:</p>
                      <ul className="list-disc pl-4 space-y-0.5 text-indigo-800">
                        {biResponse.recommended_actions.map((act, idx) => (
                          <li key={idx}>{act}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                  <p className="text-[10px] text-slate-400 border-t border-slate-100 pt-2">
                    <Info className="inline h-3 w-3 mr-1" />
                    {biResponse.data_vs_estimates_note}
                  </p>
                </div>
              )}
            </Card>

            <Card className="lg:col-span-4 p-5 space-y-3">
              <div className="border-b border-slate-100 pb-2.5">
                <h2 className="font-display text-sm font-bold text-slate-900">
                  Key Actionable Insights
                </h2>
                <p className="text-[11px] text-slate-500">
                  Bottlenecks & high-leverage opportunities
                </p>
              </div>
              {overview?.insights && overview.insights.length > 0 ? (
                <div className="space-y-2.5">
                  {overview.insights.map((ins, idx) => (
                    <div
                      key={idx}
                      className={`rounded-xl border p-3 text-xs ${
                        ins.priority === 'high'
                          ? 'border-rose-200 bg-rose-50/60'
                          : 'border-slate-200 bg-slate-50/70'
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2 mb-0.5">
                        <span className="text-[10px] font-bold uppercase tracking-wider text-slate-500">
                          {ins.category}
                        </span>
                        {ins.is_estimate && (
                          <span className="rounded bg-amber-100 px-1.5 py-0.5 text-[9px] font-bold text-amber-800">
                            Estimate
                          </span>
                        )}
                      </div>
                      <p className="font-bold text-slate-900">{ins.title}</p>
                      <p className="mt-0.5 text-[11px] text-slate-600">{ins.detail}</p>
                    </div>
                  ))}
                  {funnel?.biggest_drop_off_stage && (
                    <div className="rounded-xl border border-amber-200 bg-amber-50/60 p-3 text-xs">
                      <span className="text-[10px] font-bold uppercase tracking-wider text-amber-700">
                        Funnel Drop-off Alert
                      </span>
                      <p className="font-bold text-slate-900 mt-0.5">
                        Largest drop before: {funnel.biggest_drop_off_stage}
                      </p>
                      <p className="text-[11px] text-slate-600 mt-0.5">
                        Focus coaching and follow-up cadence on leads approaching this stage.
                      </p>
                    </div>
                  )}
                </div>
              ) : (
                <p className="text-xs text-slate-400">
                  Add leads and follow-ups to surface automated performance insights.
                </p>
              )}
            </Card>
          </div>

          {/* Row 2: Sales Funnel + Acquisition/Conversion Trends */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
            <Card className="lg:col-span-7 p-5">
              <div className="flex items-center justify-between mb-4">
                <div>
                  <h2 className="font-display text-sm font-bold text-slate-900">
                    Sales Funnel Progression & Drop-off
                  </h2>
                  <p className="text-xs text-slate-500">
                    Stage attainment from real CRM status transitions & site visits
                  </p>
                </div>
                <span className="rounded-full bg-emerald-50 px-2.5 py-1 text-xs font-bold text-emerald-700">
                  Overall Conv: {funnel?.overall_conversion_rate ?? 0}%
                </span>
              </div>

              {funnel && funnel.total_leads > 0 ? (
                <>
                  <div className="h-64">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart
                        data={funnel.stages}
                        margin={{ top: 8, right: 12, left: -12, bottom: 24 }}
                      >
                        <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false} />
                        <XAxis
                          dataKey="label"
                          tick={{ fontSize: 10, fill: '#64748B' }}
                          interval={0}
                          angle={-18}
                          textAnchor="end"
                        />
                        <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: '#64748B' }} />
                        <Tooltip
                          contentStyle={{
                            borderRadius: '0.75rem',
                            border: '1px solid #E2E8F0',
                            fontSize: '12px',
                          }}
                        />
                        <Bar dataKey="count" name="Leads Reached" radius={[6, 6, 0, 0]} maxBarSize={42}>
                          {funnel.stages.map((entry, idx) => (
                            <Cell
                              key={entry.stage}
                              fill={
                                entry.stage === 'lost'
                                  ? '#F43F5E'
                                  : entry.stage === 'converted'
                                  ? '#10B981'
                                  : CHART_COLORS[idx % CHART_COLORS.length]
                              }
                            />
                          ))}
                        </Bar>
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                  <p className="mt-2 text-[10px] text-slate-400">{funnel.methodology_note}</p>
                </>
              ) : (
                <EmptyState
                  icon={BarChart3}
                  title="No funnel data in range"
                  description="Funnel stages populate from persisted CRM leads and status transitions."
                />
              )}
            </Card>

            <Card className="lg:col-span-5 p-5">
              <div className="mb-4">
                <h2 className="font-display text-sm font-bold text-slate-900">
                  Lead Acquisition & Conversion Trends
                </h2>
                <p className="text-xs text-slate-500">
                  Monthly lead volume vs converted outcomes
                </p>
              </div>
              {conversions && conversions.trends.length > 0 ? (
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart
                      data={conversions.trends}
                      margin={{ top: 8, right: 12, left: -16, bottom: 0 }}
                    >
                      <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false} />
                      <XAxis dataKey="period" tick={{ fontSize: 11, fill: '#64748B' }} />
                      <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: '#64748B' }} />
                      <Tooltip />
                      <Legend wrapperStyle={{ fontSize: '11px' }} />
                      <Area
                        type="monotone"
                        dataKey="total_leads"
                        name="Total Leads"
                        stroke="#4F46E5"
                        fill="#4F46E5"
                        fillOpacity={0.15}
                      />
                      <Area
                        type="monotone"
                        dataKey="converted_leads"
                        name="Converted"
                        stroke="#10B981"
                        fill="#10B981"
                        fillOpacity={0.25}
                      />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <EmptyState
                  icon={TrendingUp}
                  title="No monthly trend data yet"
                  description="Trends appear as buyer leads accumulate over time."
                />
              )}
            </Card>
          </div>

          {/* Row 3: Lead Source Performance + Sales Representative Performance */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
            <Card className="lg:col-span-5 p-5">
              <div className="flex items-center justify-between mb-4">
                <div>
                  <h2 className="font-display text-sm font-bold text-slate-900">
                    Lead Source Performance
                  </h2>
                  <p className="text-xs text-slate-500">
                    Volume & conversion rate by acquisition channel
                  </p>
                </div>
                {sources?.best_performing_source && (
                  <span className="rounded-full bg-indigo-50 px-2.5 py-0.5 text-[11px] font-bold text-indigo-700 capitalize">
                    Top: {sources.best_performing_source.replace('_', ' ')}
                  </span>
                )}
              </div>
              {sources && sources.sources.length > 0 ? (
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                      data={sources.sources}
                      margin={{ top: 8, right: 12, left: -16, bottom: 0 }}
                    >
                      <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false} />
                      <XAxis dataKey="source" tick={{ fontSize: 11, fill: '#64748B' }} />
                      <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: '#64748B' }} />
                      <Tooltip />
                      <Legend wrapperStyle={{ fontSize: '11px' }} />
                      <Bar dataKey="total_leads" name="Total Leads" fill="#4F46E5" radius={[4, 4, 0, 0]} />
                      <Bar dataKey="converted_leads" name="Converted" fill="#10B981" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <EmptyState
                  icon={BarChart3}
                  title="No lead source records"
                  description="Channel attribution populates once buyer leads are logged."
                />
              )}
            </Card>

            <Card className="lg:col-span-7 p-5">
              <div className="flex items-center justify-between mb-3">
                <div>
                  <h2 className="font-display text-sm font-bold text-slate-900">
                    Sales Representative Performance
                  </h2>
                  <p className="text-xs text-slate-500">
                    Leads, follow-up discipline, site visits & conversion rate
                  </p>
                </div>
                <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[10px] font-bold text-slate-700">
                  {reps?.rbac_scope === 'self_only' ? 'RBAC: Self Only' : 'RBAC: Team Comparison'}
                </span>
              </div>

              {reps && reps.representatives.length > 0 ? (
                <>
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead>
                        <tr className="border-b border-slate-200 text-[11px] font-semibold text-slate-500">
                          <th className="py-2 pr-3">Representative</th>
                          <th className="py-2 px-2 text-right">Assigned</th>
                          <th className="py-2 px-2 text-right">Follow-ups</th>
                          <th className="py-2 px-2 text-right">Overdue</th>
                          <th className="py-2 px-2 text-right">Site Visits</th>
                          <th className="py-2 pl-2 text-right">Conv. Rate</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {reps.representatives.map((r) => (
                          <tr key={r.rep_id} className="hover:bg-slate-50/70">
                            <td className="py-2.5 pr-3 font-semibold text-slate-900">
                              {r.rep_name}
                              <span className="block text-[10px] font-normal text-slate-400">
                                {r.role.replace('_', ' ')}
                              </span>
                            </td>
                            <td className="py-2.5 px-2 text-right font-mono">{r.leads_assigned}</td>
                            <td className="py-2.5 px-2 text-right font-mono text-emerald-700">
                              {r.followups_completed}
                            </td>
                            <td className="py-2.5 px-2 text-right font-mono text-rose-600">
                              {r.overdue_followups}
                            </td>
                            <td className="py-2.5 px-2 text-right font-mono">
                              {r.site_visits_scheduled} ({r.site_visits_completed} done)
                            </td>
                            <td className="py-2.5 pl-2 text-right font-mono font-bold text-propnexa-700">
                              {r.conversion_rate}%
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                  <p className="mt-3 rounded-lg bg-slate-50 p-2 text-[10px] text-slate-500">
                    <ShieldAlert className="inline h-3 w-3 mr-1 text-slate-400" />
                    {reps.limitation_note}
                  </p>
                </>
              ) : (
                <EmptyState
                  icon={Users}
                  title="No representative activity in range"
                  description="Assign leads and follow-ups to representatives to measure performance."
                />
              )}
            </Card>
          </div>

          {/* Row 4: Property Demand & Revenue Forecast */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
            <Card className="lg:col-span-6 p-5">
              <div className="flex items-center justify-between mb-4">
                <div>
                  <h2 className="font-display text-sm font-bold text-slate-900">
                    City & Locality Buyer Demand vs Inventory
                  </h2>
                  <p className="text-xs text-slate-500">
                    Verified ({demand?.inventory_breakdown.verified_listings ?? 0}) vs Demo (
                    {demand?.inventory_breakdown.demo_listings ?? 0}) listings
                  </p>
                </div>
                <Compass className="h-4 w-4 text-propnexa-600" />
              </div>

              {demand && demand.top_cities.length > 0 ? (
                <>
                  <div className="h-60">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart
                        data={demand.top_cities}
                        margin={{ top: 8, right: 12, left: -16, bottom: 0 }}
                      >
                        <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false} />
                        <XAxis dataKey="name" tick={{ fontSize: 11, fill: '#64748B' }} />
                        <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: '#64748B' }} />
                        <Tooltip />
                        <Legend wrapperStyle={{ fontSize: '11px' }} />
                        <Bar dataKey="buyer_requests" name="Buyer Requests" fill="#4F46E5" radius={[4, 4, 0, 0]} />
                        <Bar dataKey="available_verified_inventory" name="Verified Inventory" fill="#10B981" radius={[4, 4, 0, 0]} />
                        <Bar dataKey="available_demo_inventory" name="Demo Inventory" fill="#F59E0B" radius={[4, 4, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                  {demand.bhk_demand.length > 0 && (
                    <div className="mt-3 flex flex-wrap gap-2">
                      {demand.bhk_demand.map((b) => (
                        <span
                          key={b.name}
                          className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-[11px] font-medium text-slate-700"
                        >
                          <MapPin className="inline h-3 w-3 mr-1 text-propnexa-500" />
                          {b.name}: <strong>{b.buyer_requests}</strong> req · {b.available_inventory} avail
                        </span>
                      ))}
                    </div>
                  )}
                  <p className="mt-2.5 text-[10px] text-slate-400">{demand.methodology_note}</p>
                </>
              ) : (
                <EmptyState
                  icon={Building2}
                  title="No city demand recorded yet"
                  description="Capture buyer preferred cities and properties to map demand."
                />
              )}
            </Card>

            <Card className="lg:col-span-6 p-5">
              <div className="flex items-center justify-between mb-4">
                <div>
                  <h2 className="font-display text-sm font-bold text-slate-900">
                    Revenue & Weighted Pipeline Forecast
                  </h2>
                  <p className="text-xs text-slate-500">
                    Confirmed converted deals vs estimated open pipeline value
                  </p>
                </div>
                <span className="rounded-full bg-amber-100 px-2.5 py-0.5 text-[10px] font-bold text-amber-800">
                  Forecast Estimate
                </span>
              </div>

              {forecast ? (
                <div className="space-y-4">
                  <div className="grid grid-cols-3 gap-2.5 text-center">
                    <div className="rounded-xl border border-emerald-200 bg-emerald-50/50 p-2.5">
                      <span className="text-[10px] font-semibold text-emerald-800">Confirmed Value</span>
                      <p className="font-mono text-sm font-bold text-emerald-900">
                        {formatInrCompact(forecast.converted_deal_value)}
                      </p>
                      <span className="text-[10px] text-emerald-700">
                        {forecast.converted_deals_with_recorded_value} recorded deal(s)
                      </span>
                    </div>
                    <div className="rounded-xl border border-slate-200 bg-slate-50 p-2.5">
                      <span className="text-[10px] font-semibold text-slate-600">Open Pipeline (Est.)</span>
                      <p className="font-mono text-sm font-bold text-slate-900">
                        {formatInrCompact(forecast.potential_pipeline_value)}
                      </p>
                      <span className="text-[10px] text-slate-500">
                        {forecast.eligible_active_leads} active leads
                      </span>
                    </div>
                    <div className="rounded-xl border border-indigo-200 bg-indigo-50/50 p-2.5">
                      <span className="text-[10px] font-semibold text-indigo-800">Weighted Forecast</span>
                      <p className="font-mono text-sm font-bold text-indigo-900">
                        {formatInrCompact(forecast.weighted_pipeline_value)}
                      </p>
                      <span className="text-[10px] text-indigo-700">
                        ~{forecast.forecasted_conversions} est. conversions
                      </span>
                    </div>
                  </div>

                  {forecast.monthly_trends.length > 0 && (
                    <div className="h-44">
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart
                          data={forecast.monthly_trends}
                          margin={{ top: 4, right: 12, left: -12, bottom: 0 }}
                        >
                          <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false} />
                          <XAxis dataKey="month" tick={{ fontSize: 11, fill: '#64748B' }} />
                          <YAxis
                            tickFormatter={(v) => formatInrCompact(Number(v))}
                            tick={{ fontSize: 10, fill: '#64748B' }}
                          />
                          <Tooltip formatter={(val: any) => formatInrCompact(Number(val))} />
                          <Bar
                            dataKey="weighted_pipeline_value"
                            name="Weighted Forecast"
                            fill="#4F46E5"
                            radius={[4, 4, 0, 0]}
                          />
                          <Bar
                            dataKey="converted_value"
                            name="Confirmed Value"
                            fill="#10B981"
                            radius={[4, 4, 0, 0]}
                          />
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                  )}

                  <div className="rounded-xl border border-slate-100 bg-slate-50 p-3 text-[10px] text-slate-500 space-y-1">
                    <p className="font-bold text-slate-700">Transparent Forecast Assumptions:</p>
                    {forecast.assumptions.slice(0, 3).map((a, idx) => (
                      <p key={idx}>• {a}</p>
                    ))}
                  </div>
                </div>
              ) : null}
            </Card>
          </div>

          {/* Row 5: Property Type, Budget Distribution & High-Demand Property Signals */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
            <Card className="lg:col-span-4 p-5">
              <div className="mb-4">
                <h2 className="font-display text-sm font-bold text-slate-900">
                  Property Type Demand
                </h2>
                <p className="text-xs text-slate-500">
                  Buyer requests across property categories
                </p>
              </div>
              {demand && demand.property_type_distribution.length > 0 ? (
                <div className="h-56">
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie
                        data={demand.property_type_distribution}
                        dataKey="buyer_requests"
                        nameKey="name"
                        innerRadius={45}
                        outerRadius={78}
                        paddingAngle={3}
                      >
                        {demand.property_type_distribution.map((entry, idx) => (
                          <Cell key={entry.name} fill={CHART_COLORS[idx % CHART_COLORS.length]} />
                        ))}
                      </Pie>
                      <Tooltip />
                      <Legend wrapperStyle={{ fontSize: '11px' }} />
                    </PieChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <EmptyState
                  icon={Building2}
                  title="No property type data"
                  description="Property type distribution renders once buyer criteria exist."
                />
              )}
            </Card>

            <Card className="lg:col-span-4 p-5">
              <div className="mb-4">
                <h2 className="font-display text-sm font-bold text-slate-900">
                  Budget Distribution
                </h2>
                <p className="text-xs text-slate-500">
                  Buyer budget brackets vs available properties
                </p>
              </div>
              {demand && demand.budget_distribution.some((b) => b.buyer_count > 0 || b.property_count > 0) ? (
                <div className="h-56">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                      data={demand.budget_distribution}
                      margin={{ top: 8, right: 8, left: -18, bottom: 0 }}
                    >
                      <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false} />
                      <XAxis dataKey="label" tick={{ fontSize: 10, fill: '#64748B' }} />
                      <YAxis allowDecimals={false} tick={{ fontSize: 10, fill: '#64748B' }} />
                      <Tooltip />
                      <Legend wrapperStyle={{ fontSize: '11px' }} />
                      <Bar dataKey="buyer_count" name="Buyers" fill="#4F46E5" radius={[4, 4, 0, 0]} />
                      <Bar dataKey="property_count" name="Listings" fill="#0EA5E9" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <EmptyState
                  icon={Wallet}
                  title="No budget distribution yet"
                  description="Budget buckets populate from buyer min/max budgets and listings."
                />
              )}
            </Card>

            <Card className="lg:col-span-4 p-5">
              <div className="mb-3">
                <h2 className="font-display text-sm font-bold text-slate-900">
                  High-Demand Properties & Gaps
                </h2>
                <p className="text-xs text-slate-500">
                  Most matched & visited listings inside agency catalog
                </p>
              </div>
              {demand && demand.high_demand_properties.length > 0 ? (
                <div className="space-y-2 max-h-56 overflow-y-auto pr-1">
                  {demand.high_demand_properties.slice(0, 5).map((p) => (
                    <div
                      key={p.property_id}
                      className="rounded-xl border border-slate-100 bg-slate-50/70 p-2.5 text-xs"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-bold text-slate-900 truncate">{p.property_title}</span>
                        <span
                          className={`rounded px-1.5 py-0.5 text-[9px] font-bold ${
                            p.is_demo ? 'bg-amber-100 text-amber-800' : 'bg-emerald-100 text-emerald-800'
                          }`}
                        >
                          {p.is_demo ? 'Demo' : 'Verified'}
                        </span>
                      </div>
                      <p className="text-[11px] text-slate-500 mt-0.5">
                        {p.locality}, {p.city} · {p.matched_leads_count} matches · {p.site_visits_count} visit(s)
                      </p>
                    </div>
                  ))}
                </div>
              ) : (
                <EmptyState
                  icon={Compass}
                  title="No property interest recorded"
                  description="Match buyers to properties or schedule site visits to track interest."
                />
              )}
            </Card>
          </div>
        </>
      )}
    </div>
  );
};
