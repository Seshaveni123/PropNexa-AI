import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowRight,
  Brain,
  CalendarCheck,
  CheckCircle2,
  Clock,
  Flame,
  Info,
  Loader2,
  MapPin,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  TrendingDown,
  Zap,
} from 'lucide-react';
import { Card } from '../components/Card';
import { EmptyState } from '../components/EmptyState';
import { PageHeader } from '../components/PageHeader';
import { ScoreRing } from '../components/ScoreRing';
import { LeadCategoryBadge } from '../components/StatusBadge';
import { apiClient } from '../services/api';
import type { LeadIntelligenceItem, LeadIntelligenceListResponse } from '../types';

const SEGMENT_TABS = [
  { key: 'all', label: 'All Leads', icon: Brain },
  { key: 'high_priority', label: 'High Priority', icon: Flame },
  { key: 'needs_followup', label: 'Needs Follow-up', icon: Zap },
  { key: 'declining_engagement', label: 'Declining Engagement', icon: TrendingDown },
  { key: 'upcoming_visits', label: 'Upcoming Site Visits', icon: CalendarCheck },
  { key: 'inactive', label: 'No Recent Activity', icon: Clock },
];

export const LeadIntelligencePage: React.FC = () => {
  const navigate = useNavigate();
  const [data, setData] = useState<LeadIntelligenceListResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [recalculatingId, setRecalculatingId] = useState<number | null>(null);

  const [segment, setSegment] = useState<string>('all');
  const [temperature, setTemperature] = useState<string>('all');
  const [status, setStatus] = useState<string>('all');
  const [city, setCity] = useState<string>('');
  const [sortBy, setSortBy] = useState<string>('score');
  const [sortOrder, setSortOrder] = useState<string>('desc');

  const loadIntelligence = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiClient.getLeadsIntelligence({
        segment,
        temperature,
        status,
        city: city.trim() || undefined,
        sort_by: sortBy,
        sort_order: sortOrder,
        page: 1,
        page_size: 30,
      });
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load lead intelligence.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadIntelligence();
  }, [segment, temperature, status, sortBy, sortOrder]);

  const handleRecalculate = async (leadId: number) => {
    setRecalculatingId(leadId);
    try {
      await apiClient.recalculateLeadIntelligence(leadId);
      await loadIntelligence();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Score recalculation failed.');
    } finally {
      setRecalculatingId(null);
    }
  };

  const items: LeadIntelligenceItem[] = data?.items || [];
  const counts = data?.segment_counts || {};

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Predictive CRM Intelligence"
        title="Lead Intelligence & Priority Queue"
        description="Explainable 0–100 lead scoring, conversion probability estimates, engagement signals, and recommended next sales actions calculated from live agency CRM data."
        actions={
          <button
            type="button"
            onClick={() => void loadIntelligence()}
            disabled={loading}
            className="inline-flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 shadow-card hover:bg-slate-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
            Refresh Intelligence
          </button>
        }
      />

      {/* Segment Filter Tabs */}
      <div className="flex flex-wrap items-center gap-2">
        {SEGMENT_TABS.map((tab) => {
          const Icon = tab.icon;
          const active = segment === tab.key;
          const cnt = counts[tab.key] ?? 0;
          return (
            <button
              key={tab.key}
              type="button"
              onClick={() => setSegment(tab.key)}
              className={`inline-flex items-center gap-2 rounded-xl border px-3.5 py-2 text-xs font-semibold transition-all ${
                active
                  ? 'border-propnexa-600 bg-propnexa-600 text-white shadow-sm'
                  : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
              }`}
            >
              <Icon className={`h-3.5 w-3.5 ${active ? 'text-white' : 'text-propnexa-600'}`} />
              <span>{tab.label}</span>
              <span
                className={`rounded-full px-1.5 py-0.5 text-[10px] font-bold ${
                  active ? 'bg-white/20 text-white' : 'bg-slate-100 text-slate-700'
                }`}
              >
                {cnt}
              </span>
            </button>
          );
        })}
      </div>

      {/* Filters & Sorting Bar */}
      <Card className="p-4">
        <div className="flex flex-wrap items-center gap-3">
          <div className="flex items-center gap-2 text-xs">
            <span className="font-semibold text-slate-500">Temperature:</span>
            <select
              value={temperature}
              onChange={(e) => setTemperature(e.target.value)}
              className="rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 focus:border-propnexa-500 focus:outline-none"
            >
              <option value="all">All</option>
              <option value="hot">Hot</option>
              <option value="warm">Warm</option>
              <option value="cold">Cold</option>
            </select>
          </div>

          <div className="flex items-center gap-2 text-xs">
            <span className="font-semibold text-slate-500">Stage:</span>
            <select
              value={status}
              onChange={(e) => setStatus(e.target.value)}
              className="rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 focus:border-propnexa-500 focus:outline-none"
            >
              <option value="all">All Stages</option>
              <option value="new">New</option>
              <option value="contacted">Contacted</option>
              <option value="qualified">Qualified</option>
              <option value="site_visit">Site Visit</option>
              <option value="negotiation">Negotiation</option>
              <option value="converted">Converted</option>
              <option value="lost">Lost</option>
            </select>
          </div>

          <div className="flex items-center gap-2 text-xs">
            <span className="font-semibold text-slate-500">City:</span>
            <input
              type="text"
              placeholder="Filter city..."
              value={city}
              onChange={(e) => setCity(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && void loadIntelligence()}
              className="w-36 rounded-xl border border-slate-200 px-3 py-1.5 text-xs focus:border-propnexa-500 focus:outline-none"
            />
          </div>

          <div className="ml-auto flex items-center gap-2 text-xs">
            <span className="font-semibold text-slate-500">Sort by:</span>
            <select
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value)}
              className="rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 focus:border-propnexa-500 focus:outline-none"
            >
              <option value="score">AI Lead Score</option>
              <option value="conversion_probability">Conversion Probability</option>
              <option value="inactivity">Days Since Contact</option>
            </select>
            <select
              value={sortOrder}
              onChange={(e) => setSortOrder(e.target.value)}
              className="rounded-xl border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 focus:border-propnexa-500 focus:outline-none"
            >
              <option value="desc">High → Low</option>
              <option value="asc">Low → High</option>
            </select>
          </div>
        </div>
      </Card>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-xs font-medium text-rose-800">
          {error}
        </div>
      )}

      {loading ? (
        <Card className="flex h-64 items-center justify-center">
          <div className="flex items-center gap-2.5 text-xs font-medium text-slate-500">
            <Loader2 className="h-5 w-5 animate-spin text-propnexa-600" />
            <span>Evaluating buyer lead scores, engagement & conversion signals...</span>
          </div>
        </Card>
      ) : items.length === 0 ? (
        <EmptyState
          icon={Brain}
          title="No buyer leads match this intelligence segment"
          description="Try switching segments or add buyer leads in the CRM to view scoring breakdowns and priority actions."
          action={
            <button
              type="button"
              onClick={() => navigate('/admin/leads')}
              className="rounded-xl bg-propnexa-600 px-4 py-2 text-xs font-semibold text-white hover:bg-propnexa-700"
            >
              Go to Leads CRM
            </button>
          }
        />
      ) : (
        <div className="space-y-4">
          {items.map((item) => {
            const pred = item.conversion_prediction;
            return (
              <Card key={item.lead_id} className="p-5 transition-all hover:border-propnexa-300">
                <div className="flex flex-col gap-5 lg:flex-row lg:items-center lg:justify-between">
                  {/* Left: Score Ring + Lead Overview */}
                  <div className="flex items-start gap-4 min-w-0 flex-1">
                    <div className="shrink-0">
                      <ScoreRing score={item.score} category={item.category} size={74} />
                    </div>

                    <div className="min-w-0 flex-1 space-y-1.5">
                      <div className="flex flex-wrap items-center gap-2">
                        <h3 className="font-display text-base font-bold text-slate-900">
                          {item.lead_name}
                        </h3>
                        <LeadCategoryBadge category={item.category} />
                        <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-semibold text-slate-700 capitalize">
                          {item.lead_status.replace('_', ' ')}
                        </span>
                        {item.is_demo && (
                          <span className="rounded bg-purple-100 px-2 py-0.5 text-[10px] font-bold text-purple-700">
                            Demo Lead
                          </span>
                        )}
                      </div>

                      <div className="flex flex-wrap items-center gap-3 text-xs text-slate-500">
                        {item.preferred_city && (
                          <span className="inline-flex items-center gap-1">
                            <MapPin className="h-3.5 w-3.5 text-slate-400" />
                            {item.preferred_locality ? `${item.preferred_locality}, ` : ''}
                            {item.preferred_city}
                          </span>
                        )}
                        {item.preferred_bhk && <span>· {item.preferred_bhk}</span>}
                        {item.budget && <span className="font-semibold text-slate-700">· {item.budget}</span>}
                        {item.assigned_rep_name && <span>· Rep: {item.assigned_rep_name}</span>}
                      </div>

                      <p className="text-xs text-slate-700 leading-relaxed">{item.explanation}</p>

                      {/* Factor Chips */}
                      <div className="flex flex-wrap gap-1.5 pt-1">
                        {item.positive_factors.slice(0, 3).map((pf, i) => (
                          <span
                            key={`pos-${i}`}
                            className="inline-flex items-center gap-1 rounded-md bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-800 border border-emerald-200"
                          >
                            <CheckCircle2 className="h-3 w-3 text-emerald-600" />
                            {pf.factor} (+{pf.points})
                          </span>
                        ))}
                        {item.negative_factors.slice(0, 2).map((nf, i) => (
                          <span
                            key={`neg-${i}`}
                            className="inline-flex items-center gap-1 rounded-md bg-rose-50 px-2 py-0.5 text-[11px] font-medium text-rose-800 border border-rose-200"
                          >
                            <AlertTriangle className="h-3 w-3 text-rose-600" />
                            {nf.factor} ({nf.points})
                          </span>
                        ))}
                        {item.missing_info.length > 0 && (
                          <span className="inline-flex items-center gap-1 rounded-md bg-amber-50 px-2 py-0.5 text-[11px] font-medium text-amber-800 border border-amber-200">
                            <Info className="h-3 w-3 text-amber-600" />
                            {item.missing_info.length} missing field(s)
                          </span>
                        )}
                      </div>
                    </div>
                  </div>

                  {/* Right: Conversion Probability Estimate + Actions */}
                  <div className="flex flex-col gap-3 rounded-2xl border border-slate-100 bg-slate-50/80 p-3.5 lg:w-80 shrink-0">
                    <div className="flex items-center justify-between">
                      <div>
                        <span className="text-[10px] font-bold uppercase tracking-wider text-slate-500">
                          Conversion Probability
                        </span>
                        <div className="mt-0.5 flex items-baseline gap-1.5">
                          <span className="font-mono text-xl font-bold text-propnexa-700">
                            {pred.percentage}%
                          </span>
                          <span
                            className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                              pred.method === 'ml_logistic_regression'
                                ? 'bg-indigo-100 text-indigo-800'
                                : pred.method === 'measured_outcome'
                                ? 'bg-emerald-100 text-emerald-800'
                                : 'bg-amber-100 text-amber-800'
                            }`}
                          >
                            {pred.is_estimate ? 'Estimate' : 'Confirmed'}
                          </span>
                        </div>
                      </div>
                      <ShieldCheck className="h-5 w-5 text-propnexa-600" />
                    </div>

                    <p className="text-[11px] text-slate-500">{pred.prediction_label}</p>

                    <div className="rounded-xl bg-white p-2.5 text-[11px] text-slate-700 border border-slate-200/70">
                      <span className="font-bold text-propnexa-700 flex items-center gap-1 mb-0.5">
                        <Sparkles className="h-3 w-3" /> Next Action:
                      </span>
                      {item.recommended_next_action}
                    </div>

                    <div className="flex items-center justify-between gap-2 pt-1">
                      <button
                        type="button"
                        onClick={() => void handleRecalculate(item.lead_id)}
                        disabled={recalculatingId === item.lead_id}
                        className="inline-flex items-center gap-1 rounded-xl border border-slate-200 bg-white px-2.5 py-1.5 text-[11px] font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
                      >
                        <RefreshCw
                          className={`h-3 w-3 ${
                            recalculatingId === item.lead_id ? 'animate-spin' : ''
                          }`}
                        />
                        Recalculate
                      </button>

                      <button
                        type="button"
                        onClick={() => navigate(`/admin/lead-details/${item.lead_id}`)}
                        className="inline-flex items-center gap-1 rounded-xl bg-propnexa-600 px-3 py-1.5 text-[11px] font-semibold text-white hover:bg-propnexa-700"
                      >
                        Open Dossier
                        <ArrowRight className="h-3 w-3" />
                      </button>
                    </div>
                  </div>
                </div>
              </Card>
            );
          })}
        </div>
      )}
    </div>
  );
};
