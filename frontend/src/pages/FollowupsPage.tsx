import React, { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  AlertCircle,
  Calendar,
  CheckCircle2,
  Clock,
  Flame,
  PhoneCall,
  Plus,
  RefreshCw,
  Search,
  Sparkles,
  Users,
  Video,
  X,
  Zap,
} from 'lucide-react';
import { EmptyState } from '../components/EmptyState';
import { PageHeader } from '../components/PageHeader';
import { WhatsAppIcon } from '../components/WhatsAppIcon';
import { apiClient } from '../services/api';
import type {
  FollowUp,
  FollowUpListResponse,
  FollowUpPriority,
  FollowUpSuggestion,
  FollowUpType,
  Lead,
} from '../types';

export const FollowupsPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const initialLeadId = searchParams.get('lead_id');

  const [followupData, setFollowupData] = useState<FollowUpListResponse>({
    items: [],
    total: 0,
    today_count: 0,
    overdue_count: 0,
    upcoming_count: 0,
    completed_count: 0,
  });
  const [suggestions, setSuggestions] = useState<FollowUpSuggestion[]>([]);
  const [dismissedSuggestions, setDismissedSuggestions] = useState<Record<string, boolean>>({});
  const [leads, setLeads] = useState<Lead[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  // Filters & Search
  const [dateFilter, setDateFilter] = useState<'all' | 'today' | 'upcoming' | 'overdue'>('all');
  const [priorityFilter, setPriorityFilter] = useState<string>('all');
  const [statusFilter, setStatusFilter] = useState<string>('pending');
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [viewMode, setViewMode] = useState<'list' | 'calendar'>('list');

  // Modals state
  const [createModalOpen, setCreateModalOpen] = useState<boolean>(false);
  const [rescheduleModalOpen, setRescheduleModalOpen] = useState<boolean>(false);
  const [activeFollowup, setActiveFollowup] = useState<FollowUp | null>(null);
  const [completeModalOpen, setCompleteModalOpen] = useState<boolean>(false);
  const [completionNotes, setCompletionNotes] = useState<string>('');
  const [rescheduleDate, setRescheduleDate] = useState<string>('');
  const [rescheduleTime, setRescheduleTime] = useState<string>('10:00');
  const [rescheduleReason, setRescheduleReason] = useState<string>('');

  // New task form state
  const [newTitle, setNewTitle] = useState<string>('');
  const [newLeadId, setNewLeadId] = useState<string>(initialLeadId || '');
  const [newType, setNewType] = useState<FollowUpType>('call');
  const [newDate, setNewDate] = useState<string>(new Date().toISOString().slice(0, 10));
  const [newTime, setNewTime] = useState<string>('10:00');
  const [newPriority, setNewPriority] = useState<FollowUpPriority>('medium');
  const [newDescription, setNewDescription] = useState<string>('');
  const [submitting, setSubmitting] = useState<boolean>(false);

  const loadFollowups = async () => {
    setLoading(true);
    setError(null);
    try {
      const [fData, sData, leadList] = await Promise.all([
        apiClient.getFollowups({
          date_filter: dateFilter !== 'all' ? dateFilter : undefined,
          status: statusFilter !== 'all' ? statusFilter : undefined,
          priority: priorityFilter !== 'all' ? priorityFilter : undefined,
          search: searchQuery.trim() || undefined,
          lead_id: initialLeadId ? Number(initialLeadId) : undefined,
        }),
        apiClient.getFollowupSuggestions(),
        apiClient.getLeads(),
      ]);
      setFollowupData(fData);
      setSuggestions(sData);
      setLeads(leadList);
      if (!newLeadId && leadList.length > 0) {
        setNewLeadId(String(leadList[0].id));
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load follow-up tasks.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadFollowups();
  }, [dateFilter, statusFilter, priorityFilter, searchQuery]);

  const handleCreateTask = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newLeadId || !newTitle.trim()) return;

    setSubmitting(true);
    try {
      await apiClient.createFollowup({
        lead_id: Number(newLeadId),
        title: newTitle.trim(),
        followup_type: newType,
        scheduled_date: newDate,
        scheduled_time: newTime,
        priority: newPriority,
        description: newDescription.trim() || undefined,
      });
      setCreateModalOpen(false);
      setNewTitle('');
      setNewDescription('');
      await loadFollowups();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create follow-up task.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleAcceptSuggestion = async (sug: FollowUpSuggestion) => {
    try {
      await apiClient.createFollowup({
        lead_id: sug.lead_id,
        title: sug.suggested_title,
        followup_type: (sug.suggested_type as FollowUpType) || 'call',
        scheduled_date: sug.suggested_date,
        scheduled_time: sug.suggested_time,
        priority: (sug.suggested_priority as FollowUpPriority) || 'high',
        description: sug.reason,
      });
      setDismissedSuggestions((prev) => ({ ...prev, [sug.id]: true }));
      await loadFollowups();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not accept suggestion.');
    }
  };

  const handleComplete = async () => {
    if (!activeFollowup) return;
    try {
      await apiClient.completeFollowup(activeFollowup.id, completionNotes.trim() || undefined);
      setCompleteModalOpen(false);
      setActiveFollowup(null);
      setCompletionNotes('');
      await loadFollowups();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to complete task.');
    }
  };

  const handleReschedule = async () => {
    if (!activeFollowup || !rescheduleDate) return;
    try {
      await apiClient.rescheduleFollowup(activeFollowup.id, {
        scheduled_date: rescheduleDate,
        scheduled_time: rescheduleTime,
        reason: rescheduleReason.trim() || undefined,
      });
      setRescheduleModalOpen(false);
      setActiveFollowup(null);
      setRescheduleDate('');
      setRescheduleReason('');
      await loadFollowups();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to reschedule task.');
    }
  };

  const activeSuggestions = suggestions.filter((s) => !dismissedSuggestions[s.id]);

  const getTypeIcon = (type: string) => {
    switch (type) {
      case 'call':
        return <PhoneCall className="h-4 w-4 text-emerald-600" />;
      case 'whatsapp':
        return <WhatsAppIcon className="h-4 w-4 text-green-600" />;
      case 'meeting':
      case 'site_visit':
        return <Users className="h-4 w-4 text-propnexa-600" />;
      case 'email':
        return <Video className="h-4 w-4 text-blue-600" />;
      default:
        return <Clock className="h-4 w-4 text-slate-500" />;
    }
  };

  const getPriorityBadge = (priority: string) => {
    switch (priority) {
      case 'urgent':
        return 'bg-rose-100 text-rose-700 border-rose-200';
      case 'high':
        return 'bg-amber-100 text-amber-800 border-amber-200';
      case 'medium':
        return 'bg-blue-50 text-blue-700 border-blue-200';
      default:
        return 'bg-slate-100 text-slate-600 border-slate-200';
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Sales Task & Follow-up Workspace"
        description="Prioritize daily outreach, manage customer touchpoints, and leverage AI follow-up recommendations to maximize closing velocity."
        actions={
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => void loadFollowups()}
              disabled={loading}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 shadow-xs"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
              Refresh
            </button>
            <button
              type="button"
              onClick={() => setCreateModalOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-xl bg-propnexa-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-propnexa-700 shadow-xs transition-colors"
            >
              <Plus className="h-4 w-4" />
              New Follow-up
            </button>
          </div>
        }
      />

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <AlertCircle className="h-4 w-4 text-rose-600 shrink-0" />
            <span>{error}</span>
          </div>
          <button
            type="button"
            onClick={() => setError(null)}
            className="text-rose-500 hover:text-rose-800 text-xs font-bold"
          >
            Dismiss
          </button>
        </div>
      )}

      {/* Metrics Overview Cards */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <div
          onClick={() => setDateFilter('today')}
          className={`cursor-pointer rounded-2xl border p-4 transition-all ${
            dateFilter === 'today'
              ? 'border-propnexa-500 bg-propnexa-50/50 ring-2 ring-propnexa-200'
              : 'border-slate-200 bg-white hover:border-slate-300'
          }`}
        >
          <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
            <span>Due Today</span>
            <Clock className="h-4 w-4 text-amber-500" />
          </div>
          <p className="mt-2 text-2xl font-bold text-slate-900">{followupData.today_count}</p>
          <p className="mt-0.5 text-[11px] text-slate-400">Scheduled for today</p>
        </div>

        <div
          onClick={() => setDateFilter('overdue')}
          className={`cursor-pointer rounded-2xl border p-4 transition-all ${
            dateFilter === 'overdue'
              ? 'border-rose-500 bg-rose-50/50 ring-2 ring-rose-200'
              : 'border-slate-200 bg-white hover:border-slate-300'
          }`}
        >
          <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
            <span>Overdue</span>
            <AlertCircle className="h-4 w-4 text-rose-500" />
          </div>
          <p className="mt-2 text-2xl font-bold text-rose-600">{followupData.overdue_count}</p>
          <p className="mt-0.5 text-[11px] text-slate-400">Requires immediate attention</p>
        </div>

        <div
          onClick={() => setDateFilter('upcoming')}
          className={`cursor-pointer rounded-2xl border p-4 transition-all ${
            dateFilter === 'upcoming'
              ? 'border-blue-500 bg-blue-50/50 ring-2 ring-blue-200'
              : 'border-slate-200 bg-white hover:border-slate-300'
          }`}
        >
          <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
            <span>Upcoming</span>
            <Calendar className="h-4 w-4 text-blue-500" />
          </div>
          <p className="mt-2 text-2xl font-bold text-slate-900">{followupData.upcoming_count}</p>
          <p className="mt-0.5 text-[11px] text-slate-400">Next 7 days pipeline</p>
        </div>

        <div
          onClick={() => {
            setDateFilter('all');
            setStatusFilter('completed');
          }}
          className={`cursor-pointer rounded-2xl border p-4 transition-all ${
            statusFilter === 'completed'
              ? 'border-emerald-500 bg-emerald-50/50 ring-2 ring-emerald-200'
              : 'border-slate-200 bg-white hover:border-slate-300'
          }`}
        >
          <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
            <span>Completed</span>
            <CheckCircle2 className="h-4 w-4 text-emerald-500" />
          </div>
          <p className="mt-2 text-2xl font-bold text-emerald-700">{followupData.completed_count}</p>
          <p className="mt-0.5 text-[11px] text-slate-400">Successfully closed actions</p>
        </div>
      </div>

      {/* Smart Follow-up Suggestions Tray */}
      {activeSuggestions.length > 0 && (
        <div className="rounded-2xl border border-propnexa-200/80 bg-gradient-to-r from-propnexa-50/60 to-indigo-50/30 p-4 shadow-xs">
          <div className="flex items-center justify-between mb-3">
            <div className="flex items-center gap-2">
              <Sparkles className="h-4 w-4 text-propnexa-600" />
              <h3 className="text-xs font-bold uppercase tracking-wider text-propnexa-900">
                AI Smart Follow-up Suggestions ({activeSuggestions.length})
              </h3>
            </div>
            <span className="text-[11px] text-slate-500">Derived from CRM intent & activity history</span>
          </div>

          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {activeSuggestions.slice(0, 3).map((sug) => (
              <div
                key={sug.id}
                className="flex flex-col justify-between rounded-xl border border-white/80 bg-white/95 p-3.5 shadow-xs transition-shadow hover:shadow-md"
              >
                <div>
                  <div className="flex items-center justify-between gap-2 mb-1.5">
                    <span className="font-semibold text-xs text-slate-900 truncate">
                      {sug.lead_name}
                    </span>
                    <span
                      className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-bold ${
                        sug.lead_temperature === 'hot'
                          ? 'bg-rose-100 text-rose-700'
                          : 'bg-amber-100 text-amber-800'
                      }`}
                    >
                      <Flame className="h-2.5 w-2.5" />
                      {sug.lead_temperature.toUpperCase()}
                    </span>
                  </div>
                  <p className="text-xs font-medium text-slate-800 line-clamp-1">{sug.suggested_title}</p>
                  <p className="mt-1 text-[11px] text-slate-500 line-clamp-2 leading-relaxed">
                    {sug.reason}
                  </p>
                </div>

                <div className="mt-3 flex items-center justify-between border-t border-slate-100 pt-2.5">
                  <span className="text-[11px] text-slate-400 capitalize">
                    {sug.suggested_type} · {sug.suggested_time}
                  </span>
                  <div className="flex items-center gap-1.5">
                    <button
                      type="button"
                      onClick={() =>
                        setDismissedSuggestions((prev) => ({ ...prev, [sug.id]: true }))
                      }
                      className="rounded-lg px-2 py-1 text-[11px] font-medium text-slate-400 hover:text-slate-600 hover:bg-slate-100 transition-colors"
                    >
                      Dismiss
                    </button>
                    <button
                      type="button"
                      onClick={() => handleAcceptSuggestion(sug)}
                      className="inline-flex items-center gap-1 rounded-lg bg-propnexa-600 px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-propnexa-700 transition-colors shadow-xs"
                    >
                      <Zap className="h-3 w-3" />
                      Accept
                    </button>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Filter and Search Bar */}
      <div className="flex flex-col gap-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-xs sm:flex-row sm:items-center sm:justify-between">
        <div className="flex flex-1 items-center gap-2">
          <div className="relative flex-1 max-w-sm">
            <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
            <input
              type="text"
              placeholder="Search by buyer name, phone, or title..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full rounded-xl border border-slate-200 py-2 pl-9 pr-3 text-xs focus:border-propnexa-500 focus:outline-hidden"
            />
          </div>

          <div className="flex items-center gap-1.5 overflow-x-auto">
            <select
              value={dateFilter}
              onChange={(e) => setDateFilter(e.target.value as any)}
              className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 focus:border-propnexa-500 focus:outline-hidden"
            >
              <option value="all">All Dates</option>
              <option value="today">Today</option>
              <option value="upcoming">Upcoming</option>
              <option value="overdue">Overdue</option>
            </select>

            <select
              value={priorityFilter}
              onChange={(e) => setPriorityFilter(e.target.value)}
              className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 focus:border-propnexa-500 focus:outline-hidden"
            >
              <option value="all">All Priorities</option>
              <option value="urgent">Urgent</option>
              <option value="high">High</option>
              <option value="medium">Medium</option>
              <option value="low">Low</option>
            </select>

            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 focus:border-propnexa-500 focus:outline-hidden"
            >
              <option value="all">All Statuses</option>
              <option value="pending">Pending</option>
              <option value="completed">Completed</option>
              <option value="cancelled">Cancelled</option>
            </select>
          </div>
        </div>

        <div className="flex items-center gap-1 border-t sm:border-t-0 pt-2 sm:pt-0">
          <button
            type="button"
            onClick={() => setViewMode('list')}
            className={`rounded-lg px-2.5 py-1.5 text-xs font-medium transition-colors ${
              viewMode === 'list'
                ? 'bg-slate-900 text-white'
                : 'text-slate-600 hover:bg-slate-100'
            }`}
          >
            List View
          </button>
          <button
            type="button"
            onClick={() => setViewMode('calendar')}
            className={`rounded-lg px-2.5 py-1.5 text-xs font-medium transition-colors ${
              viewMode === 'calendar'
                ? 'bg-slate-900 text-white'
                : 'text-slate-600 hover:bg-slate-100'
            }`}
          >
            Calendar View
          </button>
        </div>
      </div>

      {/* Task List Content */}
      {followupData.items.length === 0 ? (
        <EmptyState
          icon={Clock}
          title="No follow-up tasks match this view"
          description="Create a new task, accept an AI recommendation, or adjust your filter parameters."
          action={
            <button
              type="button"
              onClick={() => setCreateModalOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-xl bg-propnexa-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-propnexa-700 shadow-xs"
            >
              <Plus className="h-4 w-4" />
              Create Follow-up
            </button>
          }
        />
      ) : (
        <div className="space-y-3">
          {followupData.items.map((fu) => (
            <div
              key={fu.id}
              className={`flex flex-col sm:flex-row sm:items-center justify-between gap-4 rounded-2xl border p-4 transition-all bg-white shadow-xs hover:border-slate-300 ${
                fu.status === 'completed' ? 'opacity-70 bg-slate-50/50' : ''
              }`}
            >
              <div className="flex items-start gap-3.5 min-w-0">
                <button
                  type="button"
                  onClick={() => {
                    setActiveFollowup(fu);
                    setCompleteModalOpen(true);
                  }}
                  disabled={fu.status === 'completed'}
                  className={`mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-lg border transition-colors ${
                    fu.status === 'completed'
                      ? 'border-emerald-500 bg-emerald-500 text-white'
                      : 'border-slate-300 hover:border-emerald-500 hover:bg-emerald-50 text-transparent hover:text-emerald-600'
                  }`}
                  title={fu.status === 'completed' ? 'Completed' : 'Click to mark complete'}
                >
                  <CheckCircle2 className="h-4 w-4" />
                </button>

                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2 mb-1">
                    <span className="flex items-center gap-1.5 rounded-md bg-slate-100 px-2 py-0.5 text-[11px] font-semibold text-slate-700 capitalize">
                      {getTypeIcon(fu.followup_type)}
                      {fu.followup_type}
                    </span>
                    <span
                      className={`rounded-md border px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider ${getPriorityBadge(
                        fu.priority
                      )}`}
                    >
                      {fu.priority}
                    </span>
                    <span className="text-xs font-semibold text-slate-800">
                      {fu.lead_name || `Lead #${fu.lead_id}`}
                    </span>
                    {fu.lead_phone && (
                      <span className="text-xs text-slate-400">({fu.lead_phone})</span>
                    )}
                  </div>

                  <h4
                    className={`font-semibold text-sm text-slate-900 ${
                      fu.status === 'completed' ? 'line-through text-slate-400' : ''
                    }`}
                  >
                    {fu.title}
                  </h4>
                  {fu.description && (
                    <p className="mt-1 text-xs text-slate-500 line-clamp-2 leading-relaxed">
                      {fu.description}
                    </p>
                  )}
                  {fu.completion_notes && (
                    <p className="mt-1 text-xs text-emerald-700 bg-emerald-50/60 rounded px-2 py-1">
                      <strong>Completion Note:</strong> {fu.completion_notes}
                    </p>
                  )}
                </div>
              </div>

              <div className="flex items-center justify-between sm:justify-end gap-3 border-t sm:border-t-0 pt-3 sm:pt-0 shrink-0">
                <div className="text-left sm:text-right">
                  <div className="flex items-center gap-1 text-xs font-bold text-slate-700">
                    <Clock className="h-3.5 w-3.5 text-slate-400" />
                    <span>{fu.scheduled_date}</span>
                    <span className="text-slate-400">at</span>
                    <span>{fu.scheduled_time}</span>
                  </div>
                  {fu.assigned_rep_name && (
                    <p className="text-[11px] text-slate-400">Rep: {fu.assigned_rep_name}</p>
                  )}
                </div>

                {fu.status !== 'completed' && (
                  <div className="flex items-center gap-1.5">
                    <button
                      type="button"
                      onClick={() => {
                        setActiveFollowup(fu);
                        setRescheduleDate(fu.scheduled_date);
                        setRescheduleTime(fu.scheduled_time);
                        setRescheduleModalOpen(true);
                      }}
                      className="rounded-xl border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-600 hover:bg-slate-50 transition-colors shadow-xs"
                    >
                      Reschedule
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        setActiveFollowup(fu);
                        setCompleteModalOpen(true);
                      }}
                      className="rounded-xl bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700 transition-colors shadow-xs"
                    >
                      Complete
                    </button>
                  </div>
                )}
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Create Task Modal */}
      {createModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div className="fixed inset-0 bg-slate-900/60 backdrop-blur-xs" onClick={() => setCreateModalOpen(false)} />
          <div className="relative w-full max-w-lg rounded-2xl bg-white p-6 shadow-2xl z-10 animate-in fade-in zoom-in-95">
            <div className="flex items-center justify-between pb-4 border-b border-slate-100">
              <h3 className="font-bold text-base text-slate-900">Schedule New Follow-up</h3>
              <button
                type="button"
                onClick={() => setCreateModalOpen(false)}
                className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 text-slate-600"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <form onSubmit={handleCreateTask} className="mt-4 space-y-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Select Buyer Lead *</label>
                <select
                  value={newLeadId}
                  onChange={(e) => setNewLeadId(e.target.value)}
                  required
                  className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs focus:border-propnexa-500 focus:outline-hidden"
                >
                  <option value="">-- Choose Buyer --</option>
                  {leads.map((l) => (
                    <option key={l.id} value={l.id}>
                      {l.full_name || l.name} ({l.preferred_city || 'Buyer'} · {l.lead_temperature?.toUpperCase()})
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Task Title *</label>
                <input
                  type="text"
                  placeholder="e.g. Call to discuss 3 BHK floor plans and pricing"
                  value={newTitle}
                  onChange={(e) => setNewTitle(e.target.value)}
                  required
                  className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs focus:border-propnexa-500 focus:outline-hidden"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Follow-up Type</label>
                  <select
                    value={newType}
                    onChange={(e) => setNewType(e.target.value as FollowUpType)}
                    className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs focus:border-propnexa-500 focus:outline-hidden"
                  >
                    <option value="call">Phone Call</option>
                    <option value="whatsapp">WhatsApp</option>
                    <option value="meeting">In-Person Meeting</option>
                    <option value="site_visit">Site Visit</option>
                    <option value="email">Email</option>
                    <option value="general">General</option>
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Priority</label>
                  <select
                    value={newPriority}
                    onChange={(e) => setNewPriority(e.target.value as FollowUpPriority)}
                    className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs focus:border-propnexa-500 focus:outline-hidden"
                  >
                    <option value="low">Low</option>
                    <option value="medium">Medium</option>
                    <option value="high">High</option>
                    <option value="urgent">Urgent</option>
                  </select>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Scheduled Date *</label>
                  <input
                    type="date"
                    value={newDate}
                    onChange={(e) => setNewDate(e.target.value)}
                    required
                    className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs focus:border-propnexa-500 focus:outline-hidden"
                  />
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Scheduled Time *</label>
                  <input
                    type="time"
                    value={newTime}
                    onChange={(e) => setNewTime(e.target.value)}
                    required
                    className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs focus:border-propnexa-500 focus:outline-hidden"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Notes / Briefing</label>
                <textarea
                  rows={3}
                  placeholder="Additional context, properties discussed, or customer questions..."
                  value={newDescription}
                  onChange={(e) => setNewDescription(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs focus:border-propnexa-500 focus:outline-hidden"
                />
              </div>

              <div className="flex items-center justify-end gap-2 pt-2 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => setCreateModalOpen(false)}
                  className="rounded-xl border border-slate-200 px-4 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={submitting}
                  className="rounded-xl bg-propnexa-600 px-4 py-2 text-xs font-semibold text-white hover:bg-propnexa-700 disabled:opacity-50"
                >
                  {submitting ? 'Creating...' : 'Schedule Task'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Complete Task Modal */}
      {completeModalOpen && activeFollowup && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div className="fixed inset-0 bg-slate-900/60 backdrop-blur-xs" onClick={() => setCompleteModalOpen(false)} />
          <div className="relative w-full max-w-md rounded-2xl bg-white p-6 shadow-2xl z-10 animate-in fade-in zoom-in-95">
            <h3 className="font-bold text-base text-slate-900">Mark Task as Completed</h3>
            <p className="mt-1 text-xs text-slate-500">
              Task: <span className="font-semibold text-slate-700">{activeFollowup.title}</span>
            </p>

            <div className="mt-4">
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Completion Notes / Call Outcome
              </label>
              <textarea
                rows={3}
                placeholder="What did the buyer say? Next steps agreed?"
                value={completionNotes}
                onChange={(e) => setCompletionNotes(e.target.value)}
                className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs focus:border-propnexa-500 focus:outline-hidden"
              />
            </div>

            <div className="mt-4 flex items-center justify-end gap-2 border-t border-slate-100 pt-3">
              <button
                type="button"
                onClick={() => setCompleteModalOpen(false)}
                className="rounded-xl border border-slate-200 px-4 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-50"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={handleComplete}
                className="rounded-xl bg-emerald-600 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-700"
              >
                Confirm Completion
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Reschedule Modal */}
      {rescheduleModalOpen && activeFollowup && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div className="fixed inset-0 bg-slate-900/60 backdrop-blur-xs" onClick={() => setRescheduleModalOpen(false)} />
          <div className="relative w-full max-w-md rounded-2xl bg-white p-6 shadow-2xl z-10 animate-in fade-in zoom-in-95">
            <h3 className="font-bold text-base text-slate-900">Reschedule Follow-up</h3>
            <p className="mt-1 text-xs text-slate-500">{activeFollowup.title}</p>

            <div className="mt-4 space-y-3">
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">New Date *</label>
                  <input
                    type="date"
                    value={rescheduleDate}
                    onChange={(e) => setRescheduleDate(e.target.value)}
                    required
                    className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs focus:border-propnexa-500 focus:outline-hidden"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">New Time *</label>
                  <input
                    type="time"
                    value={rescheduleTime}
                    onChange={(e) => setRescheduleTime(e.target.value)}
                    required
                    className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs focus:border-propnexa-500 focus:outline-hidden"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Reason for Rescheduling</label>
                <input
                  type="text"
                  placeholder="e.g. Buyer in meetings, requested evening slot"
                  value={rescheduleReason}
                  onChange={(e) => setRescheduleReason(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs focus:border-propnexa-500 focus:outline-hidden"
                />
              </div>
            </div>

            <div className="mt-4 flex items-center justify-end gap-2 border-t border-slate-100 pt-3">
              <button
                type="button"
                onClick={() => setRescheduleModalOpen(false)}
                className="rounded-xl border border-slate-200 px-4 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-50"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={handleReschedule}
                className="rounded-xl bg-propnexa-600 px-4 py-2 text-xs font-semibold text-white hover:bg-propnexa-700"
              >
                Save New Time
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
