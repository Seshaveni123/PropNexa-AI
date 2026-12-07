import React, { useEffect, useState } from 'react';
import {
  Activity,
  Building2,
  CalendarClock,
  Eye,
  Heart,
  Loader2,
  Mail,
  MessageSquare,
  RefreshCw,
  Search,
  UserCheck,
  Users,
  X,
} from 'lucide-react';
import { Card } from '../components/Card';
import { EmptyState } from '../components/EmptyState';
import { PageHeader } from '../components/PageHeader';
import { apiClient } from '../services/api';
import type { RegisteredCustomerDetail, RegisteredCustomerItem } from '../types';

export const RegisteredUsersPage: React.FC = () => {
  const [customers, setCustomers] = useState<RegisteredCustomerItem[]>([]);
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [detailLoading, setDetailLoading] = useState(false);
  const [selectedDetail, setSelectedDetail] = useState<RegisteredCustomerDetail | null>(null);

  const loadCustomers = async (query = search) => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiClient.getAdminCustomers(query.trim() || undefined);
      setCustomers(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load registered users.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadCustomers('');
  }, []);

  const openCustomerDetail = async (userId: number) => {
    setDetailLoading(true);
    try {
      const detail = await apiClient.getAdminCustomerDetail(userId);
      setSelectedDetail(detail);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load customer activity.');
    } finally {
      setDetailLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Customer Directory"
        title="Registered Users"
        description="Inspect registered PropNexa buyers and property owners along with their enquiries, bookings, saved listings, and Sell/Rent submissions."
        actions={
          <button
            type="button"
            onClick={() => void loadCustomers()}
            disabled={loading}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 shadow-xs"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
        }
      />

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs font-medium text-rose-800">
          {error}
        </div>
      )}

      {/* Search bar & summary */}
      <Card className="p-4">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            void loadCustomers(search);
          }}
          className="flex flex-col gap-3 sm:flex-row sm:items-center"
        >
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search registered users by name or email..."
              className="w-full rounded-xl border border-slate-200 bg-slate-50 py-2 pl-9 pr-3 text-xs focus:border-propnexa-500 focus:bg-white focus:outline-none"
            />
          </div>
          <button
            type="submit"
            className="rounded-xl bg-propnexa-600 px-4 py-2 text-xs font-semibold text-white hover:bg-propnexa-700"
          >
            Search Users
          </button>
        </form>
      </Card>

      {loading ? (
        <div className="flex h-48 items-center justify-center">
          <Loader2 className="h-6 w-6 animate-spin text-propnexa-600" />
        </div>
      ) : customers.length === 0 ? (
        <EmptyState
          icon={Users}
          title="No registered users found"
          description="Buyers and property owners who register on the public PropNexa portal appear here."
        />
      ) : (
        <Card className="overflow-hidden p-0">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200 bg-slate-50/90 text-[11px] font-bold uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="px-4 py-3">Customer</th>
                  <th className="px-4 py-3">Registered On</th>
                  <th className="px-4 py-3 text-center">Saved</th>
                  <th className="px-4 py-3 text-center">Enquiries</th>
                  <th className="px-4 py-3 text-center">Bookings</th>
                  <th className="px-4 py-3 text-center">Submissions</th>
                  <th className="px-4 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {customers.map((c) => (
                  <tr key={c.id} className="hover:bg-slate-50/80 transition-colors">
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-2.5">
                        <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-propnexa-50 text-xs font-bold text-propnexa-700">
                          {c.name.charAt(0).toUpperCase()}
                        </div>
                        <div>
                          <p className="font-bold text-slate-900">{c.name}</p>
                          <p className="text-[11px] text-slate-500">{c.email}</p>
                        </div>
                      </div>
                    </td>
                    <td className="px-4 py-3 text-slate-600">
                      {new Date(c.registration_date).toLocaleDateString()}
                    </td>
                    <td className="px-4 py-3 text-center font-semibold text-slate-800">
                      {c.saved_count}
                    </td>
                    <td className="px-4 py-3 text-center font-semibold text-slate-800">
                      {c.enquiries_count}
                    </td>
                    <td className="px-4 py-3 text-center font-semibold text-slate-800">
                      {c.bookings_count}
                    </td>
                    <td className="px-4 py-3 text-center font-semibold text-slate-800">
                      {c.submissions_count}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <button
                        type="button"
                        onClick={() => void openCustomerDetail(c.id)}
                        className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-[11px] font-semibold text-slate-700 hover:bg-slate-50"
                      >
                        <Eye className="h-3.5 w-3.5 text-propnexa-600" />
                        Inspect Activity
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      {/* Detail Loader Overlay */}
      {detailLoading && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40">
          <div className="rounded-2xl bg-white p-6 shadow-xl flex items-center gap-2 text-xs font-semibold text-slate-700">
            <Loader2 className="h-4 w-4 animate-spin text-propnexa-600" />
            Loading customer activity...
          </div>
        </div>
      )}

      {/* Customer Activity Drawer Modal */}
      {selectedDetail && (
        <div className="fixed inset-0 z-50 flex items-center justify-end bg-slate-900/50 backdrop-blur-xs">
          <div className="h-full w-full max-w-2xl overflow-y-auto bg-white p-6 shadow-2xl space-y-6">
            <div className="flex items-start justify-between border-b border-slate-100 pb-4">
              <div>
                <div className="inline-flex items-center gap-1.5 rounded-full bg-propnexa-50 px-2.5 py-0.5 text-[10px] font-bold uppercase text-propnexa-700">
                  <UserCheck className="h-3 w-3" />
                  Registered User #{selectedDetail.user.id}
                </div>
                <h2 className="mt-1.5 font-display text-lg font-extrabold text-slate-900">
                  {selectedDetail.user.name}
                </h2>
                <p className="flex items-center gap-1.5 text-xs text-slate-500">
                  <Mail className="h-3.5 w-3.5" />
                  {selectedDetail.user.email} · Joined{' '}
                  {new Date(selectedDetail.user.registration_date).toLocaleDateString()}
                </p>
              </div>
              <button
                type="button"
                onClick={() => setSelectedDetail(null)}
                className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            {/* Enquiries / Leads */}
            <div className="space-y-2.5">
              <h3 className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-slate-700">
                <MessageSquare className="h-3.5 w-3.5 text-propnexa-600" />
                Enquiries &amp; Linked CRM Leads ({selectedDetail.enquiries.length})
              </h3>
              {selectedDetail.enquiries.length === 0 ? (
                <p className="rounded-xl bg-slate-50 p-3 text-xs text-slate-500">No enquiries recorded.</p>
              ) : (
                <div className="space-y-2">
                  {selectedDetail.enquiries.map((lead) => (
                    <div key={lead.id} className="rounded-xl border border-slate-200 p-3 text-xs space-y-1">
                      <div className="flex items-center justify-between font-bold text-slate-900">
                        <span>{lead.interested_property_title || 'General Enquiry'}</span>
                        <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[10px] uppercase">
                          {lead.lead_status} · {lead.enquiry_type}
                        </span>
                      </div>
                      {(lead.preferred_city || lead.budget) && (
                        <p className="text-[11px] text-slate-500">
                          {lead.preferred_city ? `City: ${lead.preferred_city}` : ''}{' '}
                          {lead.budget ? `· Budget: ${lead.budget}` : ''}
                        </p>
                      )}
                      {lead.notes && <p className="text-slate-600 whitespace-pre-line">{lead.notes}</p>}
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* CRM Activity Timeline */}
            {selectedDetail.activities.length > 0 && (
              <div className="space-y-2.5">
                <h3 className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-slate-700">
                  <Activity className="h-3.5 w-3.5 text-indigo-600" />
                  Activity Timeline ({selectedDetail.activities.length})
                </h3>
                <div className="space-y-2">
                  {selectedDetail.activities.map((act) => (
                    <div key={act.id} className="rounded-xl bg-slate-50 p-3 text-xs space-y-0.5">
                      <div className="flex items-center justify-between font-semibold text-slate-800">
                        <span>{act.title}</span>
                        <span className="text-[10px] text-slate-400">
                          {new Date(act.created_at).toLocaleString()}
                        </span>
                      </div>
                      {act.description && <p className="text-slate-600">{act.description}</p>}
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Site Visits & Bookings */}
            <div className="space-y-2.5">
              <h3 className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-slate-700">
                <CalendarClock className="h-3.5 w-3.5 text-emerald-600" />
                Bookings &amp; Site Visits ({selectedDetail.bookings.length})
              </h3>
              {selectedDetail.bookings.length === 0 ? (
                <p className="rounded-xl bg-slate-50 p-3 text-xs text-slate-500">No site visits booked.</p>
              ) : (
                <div className="space-y-2">
                  {selectedDetail.bookings.map((b) => (
                    <div key={b.id} className="rounded-xl border border-slate-200 p-3 text-xs flex items-center justify-between">
                      <div>
                        <p className="font-bold text-slate-900">{b.property_title || b.topic}</p>
                        <p className="text-slate-500">
                          {b.scheduled_date} at {b.scheduled_time}
                        </p>
                      </div>
                      <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[10px] font-bold uppercase text-slate-700">
                        {b.status}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Owner Property Submissions */}
            <div className="space-y-2.5">
              <h3 className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-slate-700">
                <Building2 className="h-3.5 w-3.5 text-amber-600" />
                Sell / Rent Property Submissions ({selectedDetail.submissions.length})
              </h3>
              {selectedDetail.submissions.length === 0 ? (
                <p className="rounded-xl bg-slate-50 p-3 text-xs text-slate-500">No property submissions.</p>
              ) : (
                <div className="space-y-2">
                  {selectedDetail.submissions.map((sub) => (
                    <div key={sub.id} className="rounded-xl border border-slate-200 p-3 text-xs flex items-center justify-between">
                      <div>
                        <p className="font-bold text-slate-900">{sub.property_title}</p>
                        <p className="text-slate-500">
                          {sub.locality}, {sub.city} · {sub.listing_purpose === 'rent' ? 'Rent' : 'Sale'}
                        </p>
                      </div>
                      <span className="rounded-full bg-amber-50 px-2.5 py-0.5 text-[10px] font-bold uppercase text-amber-800">
                        {sub.approval_status}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Saved Properties */}
            <div className="space-y-2.5">
              <h3 className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-slate-700">
                <Heart className="h-3.5 w-3.5 text-rose-500" />
                Saved Properties ({selectedDetail.saved_properties.length})
              </h3>
              {selectedDetail.saved_properties.length === 0 ? (
                <p className="rounded-xl bg-slate-50 p-3 text-xs text-slate-500">No saved properties.</p>
              ) : (
                <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                  {selectedDetail.saved_properties.map((sp) => (
                    <div key={sp.id} className="rounded-xl border border-slate-200 p-3 text-xs">
                      <p className="font-bold text-slate-900 truncate">{sp.property_title}</p>
                      <p className="text-slate-500">
                        {sp.locality}, {sp.city}
                      </p>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
