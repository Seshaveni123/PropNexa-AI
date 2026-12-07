import React, { useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  ArrowRight,
  CheckCircle2,
  Clock,
  Flame,
  LayoutGrid,
  Loader2,
  Plus,
  RefreshCw,
  Search,
  Sparkles,
  Table as TableIcon,
  Trash2,
  UserCheck,
  UserPlus,
  Users,
  X,
} from 'lucide-react';
import { Card } from '../components/Card';
import { LeadAssignModal } from '../components/LeadAssignModal';
import { LeadFormModal } from '../components/LeadFormModal';
import { PageHeader } from '../components/PageHeader';
import { WhatsAppIcon } from '../components/WhatsAppIcon';
import { apiClient } from '../services/api';
import { useAuth } from '../contexts/AuthContext';
import type { Lead, LeadSummary } from '../types';

const STATUS_OPTIONS: { value: string; label: string }[] = [
  { value: 'all', label: 'All Stages' },
  { value: 'new', label: 'New Inquiry' },
  { value: 'contacted', label: 'Contacted' },
  { value: 'qualified', label: 'Qualified Buyer' },
  { value: 'site_visit', label: 'Site Visit' },
  { value: 'negotiation', label: 'Negotiation' },
  { value: 'converted', label: 'Converted' },
  { value: 'lost', label: 'Lost' },
];

const TEMPERATURE_OPTIONS: { value: string; label: string }[] = [
  { value: 'all', label: 'All Temperatures' },
  { value: 'hot', label: '🔥 Hot' },
  { value: 'warm', label: '☀️ Warm' },
  { value: 'cold', label: '❄️ Cold' },
];

const PROPERTY_TYPES = ['All Types', 'Apartment', 'Villa', 'Plot', 'Commercial', 'Penthouse'];
const CITIES = ['All Cities', 'Bengaluru', 'Mumbai', 'Pune', 'Hyderabad', 'Gurugram', 'Chennai'];

export const LeadsPage: React.FC = () => {
  const navigate = useNavigate();
  const { user } = useAuth();
  const isAdminOrManager = user?.role === 'admin' || user?.role === 'sales_manager';

  const [leads, setLeads] = useState<Lead[]>([]);
  const [summary, setSummary] = useState<LeadSummary | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [seeding, setSeeding] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [toastMessage, setToastMessage] = useState<string | null>(null);

  // Filters
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [statusFilter, setStatusFilter] = useState<string>('all');
  const [tempFilter, setTempFilter] = useState<string>('all');
  const [typeFilter, setTypeFilter] = useState<string>('All Types');
  const [cityFilter, setCityFilter] = useState<string>('All Cities');
  const [viewMode, setViewMode] = useState<'table' | 'cards'>('table');

  // Modals
  const [isFormModalOpen, setIsFormModalOpen] = useState(false);
  const [editingLead, setEditingLead] = useState<Lead | null>(null);
  const [assigningLead, setAssigningLead] = useState<Lead | null>(null);
  const [deletingLead, setDeletingLead] = useState<Lead | null>(null);
  const [deleting, setDeleting] = useState(false);

  const showToast = (msg: string) => {
    setToastMessage(msg);
    setTimeout(() => setToastMessage(null), 4000);
  };

  const loadData = async () => {
    setLoading(true);
    setError(null);
    try {
      const [leadsRes, sumRes] = await Promise.all([
        apiClient.getLeads(),
        apiClient.getLeadsSummary().catch(() => null),
      ]);
      setLeads(leadsRes);
      setSummary(sumRes);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load leads.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadData();
  }, []);

  const handleSeedDemo = async () => {
    setSeeding(true);
    try {
      const seeded = await apiClient.seedDemoLeads();
      showToast(`Loaded ${seeded.length} demonstration buyer inquiries.`);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to seed demo leads.');
    } finally {
      setSeeding(false);
    }
  };

  const handleStatusChange = async (leadId: number, newStatus: string) => {
    try {
      const updated = await apiClient.updateLeadStatus(leadId, newStatus);
      setLeads((prev) => prev.map((l) => (l.id === leadId ? updated : l)));
      showToast(`Stage updated to ${newStatus.replace('_', ' ')}.`);
      void apiClient.getLeadsSummary().then(setSummary).catch(() => null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to update status.');
    }
  };

  const handleDeleteLead = async () => {
    if (!deletingLead) return;
    setDeleting(true);
    try {
      await apiClient.deleteLead(deletingLead.id);
      setLeads((prev) => prev.filter((l) => l.id !== deletingLead.id));
      showToast(`Lead '${deletingLead.full_name || deletingLead.name}' deleted.`);
      setDeletingLead(null);
      void apiClient.getLeadsSummary().then(setSummary).catch(() => null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to delete lead.');
    } finally {
      setDeleting(false);
    }
  };

  const filteredLeads = useMemo(() => {
    return leads.filter((lead) => {
      if (searchQuery.trim()) {
        const q = searchQuery.toLowerCase();
        const matchesName = (lead.full_name || lead.name || '').toLowerCase().includes(q);
        const matchesEmail = (lead.email || '').toLowerCase().includes(q);
        const matchesPhone = (lead.phone_number || lead.phone || '').toLowerCase().includes(q);
        const matchesLoc = (lead.preferred_locality || '').toLowerCase().includes(q);
        const matchesCity = (lead.preferred_city || '').toLowerCase().includes(q);
        if (!matchesName && !matchesEmail && !matchesPhone && !matchesLoc && !matchesCity) {
          return false;
        }
      }

      if (statusFilter !== 'all' && (lead.lead_status || '').toLowerCase() !== statusFilter) {
        return false;
      }

      if (tempFilter !== 'all' && (lead.lead_temperature || '').toLowerCase() !== tempFilter) {
        return false;
      }

      if (
        typeFilter !== 'All Types' &&
        (lead.preferred_property_type || '').toLowerCase() !== typeFilter.toLowerCase()
      ) {
        return false;
      }

      if (
        cityFilter !== 'All Cities' &&
        (lead.preferred_city || '').toLowerCase() !== cityFilter.toLowerCase()
      ) {
        return false;
      }

      return true;
    });
  }, [leads, searchQuery, statusFilter, tempFilter, typeFilter, cityFilter]);

  const clearFilters = () => {
    setSearchQuery('');
    setStatusFilter('all');
    setTempFilter('all');
    setTypeFilter('All Types');
    setCityFilter('All Cities');
  };

  const hasActiveFilters =
    searchQuery ||
    statusFilter !== 'all' ||
    tempFilter !== 'all' ||
    typeFilter !== 'All Types' ||
    cityFilter !== 'All Cities';

  return (
    <div className="space-y-6">
      {/* Toast Notification */}
      {toastMessage && (
        <div className="fixed bottom-5 right-5 z-50 flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs font-semibold text-emerald-900 shadow-xl animate-in slide-in-from-bottom">
          <CheckCircle2 className="h-4 w-4 text-emerald-600" />
          <span>{toastMessage}</span>
        </div>
      )}

      {/* Page Header */}
      <PageHeader
        eyebrow="Sales & Property Intelligence"
        title="Buyer Leads & CRM"
        description="Track property buyer inquiries, qualification velocity, and sales pipeline across your agency."
        actions={
          <div className="flex flex-wrap items-center gap-2.5">
            <button
              type="button"
              onClick={() => void loadData()}
              disabled={loading}
              className="inline-flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 shadow-card hover:bg-slate-50 disabled:opacity-50"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
              Refresh
            </button>
            {isAdminOrManager && (
              <button
                type="button"
                onClick={() => void handleSeedDemo()}
                disabled={seeding || loading}
                className="inline-flex items-center gap-2 rounded-xl border border-purple-200 bg-purple-50 px-3.5 py-2 text-xs font-semibold text-purple-700 shadow-card hover:bg-purple-100 disabled:opacity-50"
              >
                <Sparkles className="h-3.5 w-3.5 text-purple-600" />
                {seeding ? 'Loading Demo...' : 'Load Demo Inquiries'}
              </button>
            )}
            <button
              type="button"
              onClick={() => {
                setEditingLead(null);
                setIsFormModalOpen(true);
              }}
              className="inline-flex items-center gap-2 rounded-xl bg-propnexa-600 px-4 py-2 text-xs font-semibold text-white shadow-sm hover:bg-propnexa-700"
            >
              <Plus className="h-4 w-4" />
              Add Buyer Lead
            </button>
          </div>
        }
      />

      {error && (
        <div className="flex items-center justify-between rounded-xl border border-red-200 bg-red-50 p-4 text-xs font-medium text-red-800">
          <span>{error}</span>
          <button
            type="button"
            onClick={() => void loadData()}
            className="text-xs font-bold underline hover:no-underline"
          >
            Retry
          </button>
        </div>
      )}

      {/* KPI Metrics Grid */}
      <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 xl:grid-cols-5">
        <Card className="flex flex-col justify-between p-4">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-semibold text-slate-500">Total Leads</span>
            <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-propnexa-50 text-propnexa-600">
              <Users className="h-4 w-4" />
            </span>
          </div>
          <div className="mt-2">
            <div className="text-xl font-bold text-slate-900">
              {summary ? summary.total_leads : leads.length}
            </div>
            <p className="mt-0.5 text-[10px] text-slate-500">
              {summary
                ? `${summary.verified_leads} verified · ${summary.demo_leads} demo`
                : 'Agency Pipeline'}
            </p>
          </div>
        </Card>

        <Card className="flex flex-col justify-between p-4">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-semibold text-slate-500">New Inquiries</span>
            <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-blue-50 text-blue-600">
              <Clock className="h-4 w-4" />
            </span>
          </div>
          <div className="mt-2">
            <div className="text-xl font-bold text-slate-900">
              {summary ? summary.new_leads : leads.filter((l) => l.lead_status === 'new').length}
            </div>
            <p className="mt-0.5 text-[10px] text-blue-600">Awaiting contact</p>
          </div>
        </Card>

        <Card className="flex flex-col justify-between p-4">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-semibold text-slate-500">Qualified Buyers</span>
            <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-emerald-50 text-emerald-600">
              <UserCheck className="h-4 w-4" />
            </span>
          </div>
          <div className="mt-2">
            <div className="text-xl font-bold text-slate-900">
              {summary
                ? summary.qualified_leads
                : leads.filter((l) => l.lead_status === 'qualified').length}
            </div>
            <p className="mt-0.5 text-[10px] text-emerald-600">High intent verified</p>
          </div>
        </Card>

        <Card className="flex flex-col justify-between p-4">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-semibold text-slate-500">Hot Prospects</span>
            <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-rose-50 text-rose-600">
              <Flame className="h-4 w-4" />
            </span>
          </div>
          <div className="mt-2">
            <div className="text-xl font-bold text-slate-900">
              {summary
                ? summary.hot_leads
                : leads.filter((l) => (l.lead_temperature || '').toLowerCase() === 'hot').length}
            </div>
            <p className="mt-0.5 text-[10px] text-rose-600">Active decision makers</p>
          </div>
        </Card>

        <Card className="flex flex-col justify-between p-4">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-semibold text-slate-500">Converted</span>
            <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-teal-50 text-teal-600">
              <CheckCircle2 className="h-4 w-4" />
            </span>
          </div>
          <div className="mt-2">
            <div className="text-xl font-bold text-slate-900">
              {summary
                ? summary.converted_leads
                : leads.filter((l) => l.lead_status === 'converted').length}
            </div>
            <p className="mt-0.5 text-[10px] text-teal-600">Deals booked / closed</p>
          </div>
        </Card>
      </div>

      {/* Filter and Search Bar */}
      <Card className="p-4">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          {/* Search Input */}
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search by buyer name, phone, email, locality..."
              className="w-full rounded-xl border border-slate-200 bg-slate-50/50 py-2 pl-9 pr-3 text-xs text-slate-900 placeholder:text-slate-400 focus:border-propnexa-500 focus:bg-white focus:outline-none focus:ring-1 focus:ring-propnexa-500"
            />
          </div>

          {/* Filter Dropdowns */}
          <div className="flex flex-wrap items-center gap-2">
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 focus:border-propnexa-500 focus:outline-none"
            >
              {STATUS_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>

            <select
              value={tempFilter}
              onChange={(e) => setTempFilter(e.target.value)}
              className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 focus:border-propnexa-500 focus:outline-none"
            >
              {TEMPERATURE_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>

            <select
              value={typeFilter}
              onChange={(e) => setTypeFilter(e.target.value)}
              className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 focus:border-propnexa-500 focus:outline-none"
            >
              {PROPERTY_TYPES.map((t) => (
                <option key={t} value={t}>
                  {t}
                </option>
              ))}
            </select>

            <select
              value={cityFilter}
              onChange={(e) => setCityFilter(e.target.value)}
              className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 focus:border-propnexa-500 focus:outline-none"
            >
              {CITIES.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>

            {hasActiveFilters && (
              <button
                type="button"
                onClick={clearFilters}
                className="inline-flex items-center gap-1 rounded-xl border border-slate-200 px-2.5 py-2 text-xs font-medium text-slate-600 hover:bg-slate-100"
              >
                <X className="h-3 w-3" />
                Reset
              </button>
            )}

            {/* View Mode Toggle */}
            <div className="ml-auto flex items-center rounded-xl border border-slate-200 bg-slate-50 p-1">
              <button
                type="button"
                onClick={() => setViewMode('table')}
                className={`rounded-lg p-1.5 text-xs ${
                  viewMode === 'table'
                    ? 'bg-white text-propnexa-700 shadow-sm'
                    : 'text-slate-500 hover:text-slate-900'
                }`}
                title="Table View"
              >
                <TableIcon className="h-4 w-4" />
              </button>
              <button
                type="button"
                onClick={() => setViewMode('cards')}
                className={`rounded-lg p-1.5 text-xs ${
                  viewMode === 'cards'
                    ? 'bg-white text-propnexa-700 shadow-sm'
                    : 'text-slate-500 hover:text-slate-900'
                }`}
                title="Card View"
              >
                <LayoutGrid className="h-4 w-4" />
              </button>
            </div>
          </div>
        </div>
      </Card>

      {/* Main Content Area */}
      {loading ? (
        <Card className="flex h-64 items-center justify-center">
          <div className="flex items-center gap-2 text-xs font-medium text-slate-500">
            <Loader2 className="h-4 w-4 animate-spin text-propnexa-600" />
            <span>Loading buyer leads...</span>
          </div>
        </Card>
      ) : filteredLeads.length === 0 ? (
        <Card className="flex flex-col items-center justify-center py-16 text-center">
          <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-propnexa-50 text-propnexa-600">
            <Users className="h-6 w-6" />
          </div>
          <h3 className="mt-4 text-sm font-bold text-slate-900">No buyer leads match criteria</h3>
          <p className="mt-1 max-w-sm text-xs text-slate-500">
            {leads.length === 0
              ? 'Your agency CRM is currently empty. Add your first buyer lead or load the demonstration inquiries.'
              : 'Try adjusting your search keywords or clearing active filters.'}
          </p>
          <div className="mt-5 flex gap-2.5">
            {leads.length === 0 && isAdminOrManager && (
              <button
                type="button"
                onClick={() => void handleSeedDemo()}
                disabled={seeding}
                className="inline-flex items-center gap-2 rounded-xl border border-purple-200 bg-purple-50 px-4 py-2 text-xs font-semibold text-purple-700 hover:bg-purple-100"
              >
                <Sparkles className="h-3.5 w-3.5" />
                {seeding ? 'Loading Demo...' : 'Load Demo Inquiries'}
              </button>
            )}
            <button
              type="button"
              onClick={() => {
                setEditingLead(null);
                setIsFormModalOpen(true);
              }}
              className="inline-flex items-center gap-2 rounded-xl bg-propnexa-600 px-4 py-2 text-xs font-semibold text-white hover:bg-propnexa-700"
            >
              <Plus className="h-3.5 w-3.5" />
              Add Buyer Lead
            </button>
          </div>
        </Card>
      ) : viewMode === 'table' ? (
        /* TABLE VIEW */
        <Card className="overflow-hidden p-0">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-100 bg-slate-50/75 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="px-4 py-3">Buyer & Contact</th>
                  <th className="px-4 py-3">Requirements</th>
                  <th className="px-4 py-3">Budget Range</th>
                  <th className="px-4 py-3">Stage</th>
                  <th className="px-4 py-3">Temperature</th>
                  <th className="px-4 py-3">Assigned Rep</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {filteredLeads.map((lead) => {
                  const phoneVal = lead.phone_number || lead.phone;
                  const whatsappVal = lead.whatsapp_number || phoneVal;
                  const cleanPhone = whatsappVal ? whatsappVal.replace(/[^\d]/g, '') : '';

                  return (
                    <tr key={lead.id} className="hover:bg-slate-50/60 transition-colors">
                      {/* Name & Contact */}
                      <td className="px-4 py-3">
                        <div className="flex items-start gap-2.5">
                          <div>
                            <div className="flex items-center gap-1.5">
                              <span
                                onClick={() => navigate(`/admin/lead-details/${lead.id}`)}
                                className="font-semibold text-slate-900 hover:text-propnexa-600 cursor-pointer"
                              >
                                {lead.full_name || lead.name || `Lead #${lead.id}`}
                              </span>
                              {lead.is_demo && (
                                <span className="rounded bg-purple-100 px-1.5 py-0.2 text-[9px] font-bold uppercase text-purple-700">
                                  Demo
                                </span>
                              )}
                            </div>
                            <div className="mt-0.5 flex flex-wrap items-center gap-2 text-[11px] text-slate-500">
                              {phoneVal && <span>{phoneVal}</span>}
                              {lead.email && (
                                <>
                                  <span>·</span>
                                  <span className="truncate max-w-[140px]">{lead.email}</span>
                                </>
                              )}
                            </div>
                          </div>
                        </div>
                      </td>

                      {/* Requirements */}
                      <td className="px-4 py-3">
                        <div className="font-medium text-slate-800">
                          {lead.preferred_bhk || 'Any BHK'} · {lead.preferred_property_type || 'Apartment'}
                        </div>
                        <div className="text-[11px] text-slate-500">
                          {lead.preferred_locality ? `${lead.preferred_locality}, ` : ''}
                          {lead.preferred_city || 'Bengaluru'}
                        </div>
                      </td>

                      {/* Budget */}
                      <td className="px-4 py-3">
                        <span className="font-semibold text-propnexa-900">
                          {lead.budget || 'Budget Unspecified'}
                        </span>
                        <div className="text-[10px] text-slate-400 capitalize">
                          {lead.purpose || 'buy'} · {lead.lead_source || 'website'}
                        </div>
                      </td>

                      {/* Stage (Interactive Select) */}
                      <td className="px-4 py-3">
                        <select
                          value={(lead.lead_status || 'new').toLowerCase()}
                          onChange={(e) => handleStatusChange(lead.id, e.target.value)}
                          className={`rounded-lg border px-2 py-1 text-[11px] font-semibold focus:outline-none ${
                            lead.lead_status === 'converted'
                              ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
                              : lead.lead_status === 'site_visit'
                              ? 'border-amber-200 bg-amber-50 text-amber-800'
                              : lead.lead_status === 'qualified'
                              ? 'border-blue-200 bg-blue-50 text-blue-800'
                              : lead.lead_status === 'negotiation'
                              ? 'border-purple-200 bg-purple-50 text-purple-800'
                              : 'border-slate-200 bg-slate-50 text-slate-700'
                          }`}
                        >
                          {STATUS_OPTIONS.filter((s) => s.value !== 'all').map((st) => (
                            <option key={st.value} value={st.value}>
                              {st.label}
                            </option>
                          ))}
                        </select>
                      </td>

                      {/* Temperature Badge */}
                      <td className="px-4 py-3">
                        <span
                          className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-bold ${
                            (lead.lead_temperature || '').toLowerCase() === 'hot'
                              ? 'bg-rose-50 text-rose-700 border border-rose-200'
                              : (lead.lead_temperature || '').toLowerCase() === 'cold'
                              ? 'bg-sky-50 text-sky-700 border border-sky-200'
                              : 'bg-amber-50 text-amber-700 border border-amber-200'
                          }`}
                        >
                          {(lead.lead_temperature || '').toLowerCase() === 'hot'
                            ? '🔥 Hot'
                            : (lead.lead_temperature || '').toLowerCase() === 'cold'
                            ? '❄️ Cold'
                            : '☀️ Warm'}
                        </span>
                      </td>

                      {/* Assigned Rep */}
                      <td className="px-4 py-3">
                        {lead.assigned_rep_name ? (
                          <div className="flex items-center gap-1.5">
                            <span className="flex h-5 w-5 items-center justify-center rounded-full bg-propnexa-100 text-[10px] font-bold text-propnexa-700">
                              {lead.assigned_rep_name.charAt(0)}
                            </span>
                            <span className="text-slate-800">{lead.assigned_rep_name}</span>
                            {isAdminOrManager && (
                              <button
                                type="button"
                                onClick={() => setAssigningLead(lead)}
                                className="text-[10px] text-propnexa-600 hover:underline"
                                title="Reassign"
                              >
                                Edit
                              </button>
                            )}
                          </div>
                        ) : (
                          <button
                            type="button"
                            onClick={() => setAssigningLead(lead)}
                            className="inline-flex items-center gap-1 rounded-lg border border-dashed border-slate-300 px-2 py-1 text-[10px] font-medium text-slate-500 hover:border-propnexa-500 hover:text-propnexa-600"
                          >
                            <UserPlus className="h-3 w-3" />
                            Assign Rep
                          </button>
                        )}
                      </td>

                      {/* Actions */}
                      <td className="px-4 py-3 text-right">
                        <div className="flex items-center justify-end gap-1.5">
                          {cleanPhone && (
                            <a
                              href={`https://wa.me/${cleanPhone}`}
                              target="_blank"
                              rel="noreferrer"
                              className="rounded-lg p-1.5 text-emerald-600 hover:bg-emerald-50"
                              title="Chat on WhatsApp"
                            >
                              <WhatsAppIcon className="h-3.5 w-3.5" />
                            </a>
                          )}
                          <button
                            type="button"
                            onClick={() => navigate(`/admin/lead-details/${lead.id}`)}
                            className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-propnexa-600"
                            title="View Dossier & Timeline"
                          >
                            <ArrowRight className="h-3.5 w-3.5" />
                          </button>
                          <button
                            type="button"
                            onClick={() => {
                              setEditingLead(lead);
                              setIsFormModalOpen(true);
                            }}
                            className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-slate-800"
                            title="Edit Requirements"
                          >
                            <svg className="h-3.5 w-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z" />
                            </svg>
                          </button>
                          {isAdminOrManager && (
                            <button
                              type="button"
                              onClick={() => setDeletingLead(lead)}
                              className="rounded-lg p-1.5 text-slate-400 hover:bg-red-50 hover:text-red-600"
                              title="Delete Lead"
                            >
                              <Trash2 className="h-3.5 w-3.5" />
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </Card>
      ) : (
        /* CARDS / GRID VIEW */
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {filteredLeads.map((lead) => {
            const phoneVal = lead.phone_number || lead.phone;
            const whatsappVal = lead.whatsapp_number || phoneVal;
            const cleanPhone = whatsappVal ? whatsappVal.replace(/[^\d]/g, '') : '';

            return (
              <Card key={lead.id} className="flex flex-col justify-between p-4">
                <div>
                  <div className="flex items-start justify-between">
                    <div>
                      <div className="flex items-center gap-1.5">
                        <span
                          onClick={() => navigate(`/admin/lead-details/${lead.id}`)}
                          className="font-bold text-slate-900 hover:text-propnexa-600 cursor-pointer"
                        >
                          {lead.full_name || lead.name || `Lead #${lead.id}`}
                        </span>
                        {lead.is_demo && (
                          <span className="rounded bg-purple-100 px-1.5 py-0.2 text-[9px] font-bold uppercase text-purple-700">
                            Demo
                          </span>
                        )}
                      </div>
                      <p className="mt-0.5 text-xs text-slate-500">
                        {lead.preferred_bhk} · {lead.preferred_property_type}
                      </p>
                    </div>

                    <span
                      className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-bold ${
                        (lead.lead_temperature || '').toLowerCase() === 'hot'
                          ? 'bg-rose-50 text-rose-700 border border-rose-200'
                          : (lead.lead_temperature || '').toLowerCase() === 'cold'
                          ? 'bg-sky-50 text-sky-700 border border-sky-200'
                          : 'bg-amber-50 text-amber-700 border border-amber-200'
                      }`}
                    >
                      {(lead.lead_temperature || '').toLowerCase() === 'hot'
                        ? '🔥 Hot'
                        : (lead.lead_temperature || '').toLowerCase() === 'cold'
                        ? '❄️ Cold'
                        : '☀️ Warm'}
                    </span>
                  </div>

                  <div className="mt-3 rounded-xl border border-slate-100 bg-slate-50/70 p-2.5">
                    <div className="text-[11px] font-semibold text-propnexa-900">
                      {lead.budget || 'Budget Unspecified'}
                    </div>
                    <div className="mt-0.5 text-[10px] text-slate-500">
                      {lead.preferred_locality ? `${lead.preferred_locality}, ` : ''}
                      {lead.preferred_city || 'Bengaluru'}
                    </div>
                  </div>

                  {lead.notes && (
                    <p className="mt-2 text-[11px] italic text-slate-500 line-clamp-2">
                      "{lead.notes}"
                    </p>
                  )}
                </div>

                <div className="mt-4 flex items-center justify-between border-t border-slate-100 pt-3">
                  <div className="text-[11px] font-medium text-slate-600">
                    {lead.assigned_rep_name ? (
                      <span>Rep: {lead.assigned_rep_name}</span>
                    ) : (
                      <span className="text-slate-400">Unassigned</span>
                    )}
                  </div>

                  <div className="flex items-center gap-1">
                    {cleanPhone && (
                      <a
                        href={`https://wa.me/${cleanPhone}`}
                        target="_blank"
                        rel="noreferrer"
                        className="rounded-lg p-1.5 text-emerald-600 hover:bg-emerald-50"
                        title="Chat on WhatsApp"
                      >
                        <WhatsAppIcon className="h-4 w-4" />
                      </a>
                    )}
                    <button
                      type="button"
                      onClick={() => navigate(`/admin/lead-details/${lead.id}`)}
                      className="inline-flex items-center gap-1 rounded-lg bg-slate-900 px-2.5 py-1 text-xs font-semibold text-white hover:bg-slate-800"
                    >
                      <span>Dossier</span>
                      <ArrowRight className="h-3 w-3" />
                    </button>
                  </div>
                </div>
              </Card>
            );
          })}
        </div>
      )}

      {/* Delete Confirmation Modal */}
      {deletingLead && (
        <div className="fixed inset-0 z-50 flex items-center justify-center overflow-y-auto bg-slate-950/60 p-4 backdrop-blur-sm animate-in fade-in">
          <div className="w-full max-w-sm rounded-2xl border border-slate-200 bg-white p-5 shadow-2xl">
            <h3 className="text-sm font-bold text-slate-900">Delete Buyer Lead</h3>
            <p className="mt-1 text-xs text-slate-500">
              Are you sure you want to delete '{deletingLead.full_name || deletingLead.name}'? All
              activity timeline logs and linked appointments will be removed.
            </p>
            <div className="mt-4 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setDeletingLead(null)}
                className="rounded-xl border border-slate-200 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={() => void handleDeleteLead()}
                disabled={deleting}
                className="inline-flex items-center gap-1 rounded-xl bg-red-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-red-700 disabled:opacity-50"
              >
                {deleting && <Loader2 className="h-3 w-3 animate-spin" />}
                Delete
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Add / Edit Modal */}
      <LeadFormModal
        isOpen={isFormModalOpen}
        onClose={() => {
          setIsFormModalOpen(false);
          setEditingLead(null);
        }}
        onSaved={(saved) => {
          setLeads((prev) => {
            const exists = prev.some((l) => l.id === saved.id);
            if (exists) {
              return prev.map((l) => (l.id === saved.id ? saved : l));
            }
            return [saved, ...prev];
          });
          showToast(`Saved lead '${saved.full_name || saved.name}'.`);
          void apiClient.getLeadsSummary().then(setSummary).catch(() => null);
        }}
        initialLead={editingLead}
      />

      {/* Assign Rep Modal */}
      <LeadAssignModal
        isOpen={Boolean(assigningLead)}
        lead={assigningLead}
        onClose={() => setAssigningLead(null)}
        onAssigned={(updated) => {
          setLeads((prev) => prev.map((l) => (l.id === updated.id ? updated : l)));
          showToast(`Assigned to ${updated.assigned_rep_name || 'unassigned'}.`);
          setAssigningLead(null);
        }}
      />
    </div>
  );
};
