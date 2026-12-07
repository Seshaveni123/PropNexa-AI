import React, { useEffect, useMemo, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import {
  AlertCircle,
  Building2,
  Calendar,
  CalendarClock,
  CheckCircle2,
  Clock,
  Compass,
  MapPin,
  Plus,
  RefreshCw,
  Users,
  X,
} from 'lucide-react';
import { EmptyState } from '../components/EmptyState';
import { PageHeader } from '../components/PageHeader';
import { AppointmentStatusBadge } from '../components/StatusBadge';
import { apiClient } from '../services/api';
import type {
  Appointment,
  CalendarSyncStatusResponse,
  Lead,
  PropertyItem,
} from '../types';

export const AppointmentsPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const initialLeadId = searchParams.get('lead_id');

  const [appointments, setAppointments] = useState<Appointment[]>([]);
  const [leads, setLeads] = useState<Lead[]>([]);
  const [properties, setProperties] = useState<PropertyItem[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  // Calendar & Filter states
  const [viewMode, setViewMode] = useState<'calendar' | 'list'>('calendar');
  const [typeFilter, setTypeFilter] = useState<string>('all');
  const [statusFilter, setStatusFilter] = useState<string>('all');
  const [availableSlots, setAvailableSlots] = useState<string[]>([]);
  const [calStatus, setCalStatus] = useState<CalendarSyncStatusResponse | null>(null);
  const [syncingCal, setSyncingCal] = useState<boolean>(false);
  const [syncBannerMsg, setSyncBannerMsg] = useState<string | null>(null);

  // Booking Modal State
  const [bookingModalOpen, setBookingModalOpen] = useState<boolean>(false);
  const [selectedLeadId, setSelectedLeadId] = useState<string>(initialLeadId || '');
  const [selectedPropertyId, setSelectedPropertyId] = useState<string>('');
  const [appointmentType, setAppointmentType] = useState<string>('site_visit');
  const [bookDate, setBookDate] = useState<string>(new Date().toISOString().slice(0, 10));
  const [bookSlot, setBookSlot] = useState<string>('10:30');
  const [location, setLocation] = useState<string>('');
  const [topic, setTopic] = useState<string>('Property Site Visit & Walkthrough');
  const [notes, setNotes] = useState<string>('');
  const [reminderMinutes, setReminderMinutes] = useState<number>(60);
  const [submitting, setSubmitting] = useState<boolean>(false);
  const [conflictWarning, setConflictWarning] = useState<string | null>(null);

  // Reschedule & Cancel Modal State
  const [activeAppointment, setActiveAppointment] = useState<Appointment | null>(null);
  const [rescheduleModalOpen, setRescheduleModalOpen] = useState<boolean>(false);
  const [cancelModalOpen, setCancelModalOpen] = useState<boolean>(false);
  const [rescheduleDate, setRescheduleDate] = useState<string>('');
  const [rescheduleSlot, setRescheduleSlot] = useState<string>('10:30');
  const [cancelReason, setCancelReason] = useState<string>('');

  const loadData = async () => {
    setLoading(true);
    setError(null);
    try {
      const [appts, propResp, leadList, slotResp, calResp] = await Promise.all([
        apiClient.getAppointments(),
        apiClient.getProperties({ page_size: 50 }),
        apiClient.getLeads(),
        apiClient.getAvailableSlots(bookDate),
        apiClient.getCalendarSyncStatus().catch(() => null),
      ]);
      setAppointments(appts);
      setProperties(propResp.items);
      setLeads(leadList);
      setAvailableSlots(slotResp.available_slots);
      setCalStatus(calResp);
      if (!selectedLeadId && leadList.length > 0) {
        setSelectedLeadId(String(leadList[0].id));
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load appointments schedule.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadData();
  }, []);

  // Update available slots when bookDate changes
  useEffect(() => {
    if (bookDate) {
      apiClient
        .getAvailableSlots(bookDate)
        .then((res) => {
          setAvailableSlots(res.available_slots);
          if (res.available_slots.length > 0 && !res.available_slots.includes(bookSlot)) {
            setBookSlot(res.available_slots[0]);
          }
        })
        .catch(() => setAvailableSlots([]));
    }
  }, [bookDate]);

  // Handle slot booking
  const handleBookAppointment = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedLeadId || !bookDate || !bookSlot) return;

    setSubmitting(true);
    setConflictWarning(null);
    try {
      await apiClient.bookAppointment({
        lead_id: Number(selectedLeadId),
        property_id: selectedPropertyId ? Number(selectedPropertyId) : undefined,
        appointment_type: appointmentType,
        scheduled_date: bookDate,
        scheduled_time: bookSlot,
        location: location.trim() || undefined,
        topic: topic.trim() || 'Property Consultation',
        notes: notes.trim() || undefined,
        reminder_minutes_before: reminderMinutes,
      });
      setBookingModalOpen(false);
      setNotes('');
      await loadData();
    } catch (err: any) {
      if (err.message && err.message.toLowerCase().includes('already booked')) {
        setConflictWarning(err.message);
      } else {
        setError(err instanceof Error ? err.message : 'Failed to schedule appointment.');
      }
    } finally {
      setSubmitting(false);
    }
  };

  const handleCancelAppointment = async () => {
    if (!activeAppointment) return;
    try {
      await apiClient.cancelAppointment(activeAppointment.id, cancelReason.trim() || undefined);
      setCancelModalOpen(false);
      setActiveAppointment(null);
      setCancelReason('');
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to cancel appointment.');
    }
  };

  const handleRescheduleAppointment = async () => {
    if (!activeAppointment || !rescheduleDate || !rescheduleSlot) return;
    try {
      await apiClient.updateAppointment(activeAppointment.id, {
        scheduled_date: rescheduleDate,
        scheduled_time: rescheduleSlot,
        status: 'rescheduled',
      });
      setRescheduleModalOpen(false);
      setActiveAppointment(null);
      await loadData();
    } catch (err: any) {
      setError(err instanceof Error ? err.message : 'Failed to reschedule appointment.');
    }
  };

  const handleConfirmAppointment = async (appt: Appointment) => {
    try {
      await apiClient.confirmAppointment(appt.id);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to confirm booking.');
    }
  };

  const handleCompleteAppointment = async (appt: Appointment) => {
    try {
      await apiClient.completeAppointment(appt.id);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to mark site visit completed.');
    }
  };

  // Filtered appointments
  const filteredAppointments = useMemo(() => {
    return appointments.filter((a) => {
      if (typeFilter !== 'all' && a.appointment_type !== typeFilter) return false;
      if (statusFilter !== 'all' && a.status.toLowerCase() !== statusFilter.toLowerCase())
        return false;
      return true;
    });
  }, [appointments, typeFilter, statusFilter]);

  // Counts for metric cards
  const todayStr = new Date().toISOString().slice(0, 10);
  const todayCount = appointments.filter(
    (a) => a.scheduled_date === todayStr && a.status.toLowerCase() !== 'cancelled'
  ).length;
  const siteVisitsCount = appointments.filter(
    (a) => (a.appointment_type || 'site_visit') === 'site_visit'
  ).length;
  const upcomingCount = appointments.filter(
    (a) => a.scheduled_date >= todayStr && a.status.toLowerCase() !== 'cancelled'
  ).length;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Site Visits & Appointment Scheduling"
        description="Book property walkthroughs, verify representative availability without double-booking, and manage real estate buyer consultations."
        actions={
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => void loadData()}
              disabled={loading}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 shadow-xs"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
              Refresh
            </button>
            <button
              type="button"
              onClick={() => setBookingModalOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-xl bg-propnexa-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-propnexa-700 shadow-xs transition-colors"
            >
              <Plus className="h-4 w-4" />
              Book Site Visit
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

      {/* Google Calendar Sync Bar */}
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-slate-200/80 bg-slate-50/80 px-4 py-2.5 text-xs">
        <div className="flex items-center gap-2">
          <span
            className={`flex h-2 w-2 rounded-full ${
              calStatus?.connected ? 'bg-emerald-500' : 'bg-slate-400'
            }`}
          />
          <span className="font-semibold text-slate-700">
            {calStatus?.connected
              ? `Google Calendar Connected (${calStatus.account_email || calStatus.calendar_id})`
              : 'PropNexa Internal Calendar Engine'}
          </span>
          <span className="text-slate-400">·</span>
          <span className="text-slate-500">
            {calStatus?.connected
              ? `${calStatus.synced_appointments_count} synced events`
              : 'Multi-representative conflict prevention enabled'}
          </span>
        </div>
        <div className="flex items-center gap-2">
          {syncBannerMsg && (
            <span className="inline-flex items-center gap-1 text-[11px] font-medium text-emerald-700">
              <CheckCircle2 className="h-3.5 w-3.5" />
              {syncBannerMsg}
            </span>
          )}
          {calStatus?.connected ? (
            <button
              type="button"
              disabled={syncingCal}
              onClick={async () => {
                setSyncingCal(true);
                setSyncBannerMsg(null);
                try {
                  const res = await apiClient.syncGoogleCalendar();
                  setSyncBannerMsg(res.detail || `Synced ${res.synced_count} appointments.`);
                  await loadData();
                } catch (err) {
                  setError(
                    err instanceof Error ? err.message : 'Failed to sync with Google Calendar.'
                  );
                } finally {
                  setSyncingCal(false);
                }
              }}
              className="inline-flex items-center gap-1 rounded-full border border-propnexa-200 bg-white px-3 py-1 text-[11px] font-semibold text-propnexa-700 hover:bg-propnexa-50 disabled:opacity-50"
            >
              <RefreshCw className={`h-3 w-3 ${syncingCal ? 'animate-spin' : ''}`} />
              {syncingCal ? 'Syncing...' : 'Sync with Google'}
            </button>
          ) : (
            <Link
              to="/admin/integrations"
              className="rounded-full bg-white px-2.5 py-1 text-[11px] font-medium text-propnexa-700 border border-slate-200 hover:bg-slate-100"
            >
              Connect Google Calendar
            </Link>
          )}
        </div>
      </div>

      {/* Overview Stat Cards */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
          <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
            <span>Visits Today</span>
            <Clock className="h-4 w-4 text-amber-500" />
          </div>
          <p className="mt-2 text-2xl font-bold text-slate-900">{todayCount}</p>
          <p className="mt-0.5 text-[11px] text-slate-400">Scheduled for today</p>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
          <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
            <span>Upcoming</span>
            <Calendar className="h-4 w-4 text-blue-500" />
          </div>
          <p className="mt-2 text-2xl font-bold text-slate-900">{upcomingCount}</p>
          <p className="mt-0.5 text-[11px] text-slate-400">Active consultations</p>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
          <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
            <span>Site Visits</span>
            <Compass className="h-4 w-4 text-emerald-500" />
          </div>
          <p className="mt-2 text-2xl font-bold text-emerald-700">{siteVisitsCount}</p>
          <p className="mt-0.5 text-[11px] text-slate-400">On-property walkthroughs</p>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
          <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
            <span>Total Booked</span>
            <CalendarClock className="h-4 w-4 text-propnexa-600" />
          </div>
          <p className="mt-2 text-2xl font-bold text-slate-900">{appointments.length}</p>
          <p className="mt-0.5 text-[11px] text-slate-400">All-time appointments</p>
        </div>
      </div>

      {/* Filter and View Controls */}
      <div className="flex flex-col gap-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-xs sm:flex-row sm:items-center sm:justify-between">
        <div className="flex flex-wrap items-center gap-2">
          <select
            value={typeFilter}
            onChange={(e) => setTypeFilter(e.target.value)}
            className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 focus:border-propnexa-500 focus:outline-hidden"
          >
            <option value="all">All Types</option>
            <option value="site_visit">Site Visit</option>
            <option value="property_demo">Property Demo</option>
            <option value="buyer_meeting">Buyer Meeting</option>
            <option value="follow_up_call">Follow-up Call</option>
            <option value="online_consultation">Online Consultation</option>
          </select>

          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 focus:border-propnexa-500 focus:outline-hidden"
          >
            <option value="all">All Statuses</option>
            <option value="pending">Pending</option>
            <option value="scheduled">Scheduled</option>
            <option value="confirmed">Confirmed</option>
            <option value="rescheduled">Rescheduled</option>
            <option value="completed">Completed</option>
            <option value="cancelled">Cancelled</option>
          </select>
        </div>

        <div className="flex items-center gap-1">
          <button
            type="button"
            onClick={() => setViewMode('calendar')}
            className={`rounded-lg px-2.5 py-1.5 text-xs font-medium transition-colors ${
              viewMode === 'calendar'
                ? 'bg-slate-900 text-white'
                : 'text-slate-600 hover:bg-slate-100'
            }`}
          >
            Calendar Schedule
          </button>
          <button
            type="button"
            onClick={() => setViewMode('list')}
            className={`rounded-lg px-2.5 py-1.5 text-xs font-medium transition-colors ${
              viewMode === 'list'
                ? 'bg-slate-900 text-white'
                : 'text-slate-600 hover:bg-slate-100'
            }`}
          >
            List Details
          </button>
        </div>
      </div>

      {/* Appointment Display */}
      {filteredAppointments.length === 0 ? (
        <EmptyState
          icon={Compass}
          title="No site visits or appointments found"
          description="Schedule a property walkthrough or consultation with a buyer to fill your calendar."
          action={
            <button
              type="button"
              onClick={() => setBookingModalOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-xl bg-propnexa-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-propnexa-700 shadow-xs"
            >
              <Plus className="h-4 w-4" />
              Book Site Visit
            </button>
          }
        />
      ) : (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {filteredAppointments.map((appt) => (
            <div
              key={appt.id}
              className={`flex flex-col justify-between rounded-2xl border p-4 transition-all bg-white shadow-xs hover:border-slate-300 ${
                appt.status.toLowerCase() === 'cancelled' ? 'opacity-60 bg-slate-50' : ''
              }`}
            >
              <div>
                <div className="flex items-center justify-between gap-2 mb-2">
                  <span className="flex items-center gap-1.5 rounded-md bg-propnexa-50 px-2 py-0.5 text-[11px] font-bold text-propnexa-700 uppercase tracking-wider">
                    {appt.appointment_type === 'site_visit' ? (
                      <Compass className="h-3 w-3" />
                    ) : (
                      <Clock className="h-3 w-3" />
                    )}
                    {(appt.appointment_type || 'site_visit').replace('_', ' ')}
                  </span>
                  <AppointmentStatusBadge status={appt.status as any} />
                </div>

                {appt.external_sync_status && (
                  <div className="mb-1.5">
                    <span
                      className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                        appt.external_sync_status === 'synced'
                          ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                          : appt.external_sync_status === 'failed'
                          ? 'bg-rose-50 text-rose-700 border border-rose-200'
                          : 'bg-slate-100 text-slate-600'
                      }`}
                    >
                      <Calendar className="h-2.5 w-2.5" />
                      Google Calendar: {appt.external_sync_status}
                    </span>
                  </div>
                )}

                <h4 className="font-bold text-sm text-slate-900">{appt.topic}</h4>

                <div className="mt-2.5 space-y-1.5 text-xs text-slate-600">
                  <div className="flex items-center gap-1.5 font-medium text-slate-900">
                    <Users className="h-3.5 w-3.5 text-slate-400" />
                    <span>{appt.lead_name || `Lead #${appt.lead_id}`}</span>
                    {appt.lead_phone && (
                      <span className="text-slate-400 font-normal">({appt.lead_phone})</span>
                    )}
                  </div>

                  {appt.property_title && (
                    <div className="flex items-center gap-1.5 text-propnexa-700">
                      <Building2 className="h-3.5 w-3.5 text-propnexa-500" />
                      <span className="font-medium truncate">{appt.property_title}</span>
                    </div>
                  )}

                  {appt.location && (
                    <div className="flex items-center gap-1.5 text-slate-500">
                      <MapPin className="h-3.5 w-3.5 text-slate-400" />
                      <span className="truncate">{appt.location}</span>
                    </div>
                  )}

                  <div className="flex items-center gap-1.5 text-slate-500">
                    <Clock className="h-3.5 w-3.5 text-slate-400" />
                    <span className="font-semibold text-slate-800">{appt.scheduled_date}</span>
                    <span>at</span>
                    <span className="font-semibold text-slate-800">{appt.scheduled_time}</span>
                  </div>

                  {appt.assigned_rep_name && (
                    <p className="text-[11px] text-slate-400">Rep: {appt.assigned_rep_name}</p>
                  )}
                </div>

                {appt.notes && (
                  <p className="mt-2.5 rounded-lg bg-slate-50 p-2 text-[11px] text-slate-500 italic">
                    "{appt.notes}"
                  </p>
                )}
              </div>

              {appt.status.toLowerCase() !== 'cancelled' && appt.status.toLowerCase() !== 'completed' && (
                <div className="mt-4 flex flex-wrap items-center justify-end gap-2 border-t border-slate-100 pt-3">
                  {appt.status.toLowerCase() !== 'confirmed' && (
                    <button
                      type="button"
                      onClick={() => void handleConfirmAppointment(appt)}
                      className="rounded-lg bg-emerald-600 px-2.5 py-1 text-xs font-semibold text-white hover:bg-emerald-700 transition-colors"
                    >
                      Confirm
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={() => void handleCompleteAppointment(appt)}
                    className="rounded-lg border border-indigo-200 bg-indigo-50 px-2.5 py-1 text-xs font-semibold text-indigo-700 hover:bg-indigo-100 transition-colors"
                  >
                    Mark Completed
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setActiveAppointment(appt);
                      setCancelModalOpen(true);
                    }}
                    className="rounded-lg px-2.5 py-1 text-xs font-medium text-slate-500 hover:text-rose-600 hover:bg-rose-50 transition-colors"
                  >
                    Cancel
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setActiveAppointment(appt);
                      setRescheduleDate(appt.scheduled_date);
                      setRescheduleSlot(appt.scheduled_time);
                      setRescheduleModalOpen(true);
                    }}
                    className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-50 transition-colors shadow-xs"
                  >
                    Reschedule
                  </button>
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {/* Book Appointment Modal */}
      {bookingModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div
            className="fixed inset-0 bg-slate-900/60 backdrop-blur-xs"
            onClick={() => setBookingModalOpen(false)}
          />
          <div className="relative w-full max-w-lg rounded-2xl bg-white p-6 shadow-2xl z-10 animate-in fade-in zoom-in-95 max-h-[90vh] overflow-y-auto">
            <div className="flex items-center justify-between pb-4 border-b border-slate-100">
              <div>
                <h3 className="font-bold text-base text-slate-900">Schedule Property Site Visit</h3>
                <p className="text-xs text-slate-500">Select buyer, property, and conflict-checked time slot</p>
              </div>
              <button
                type="button"
                onClick={() => setBookingModalOpen(false)}
                className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 text-slate-600"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            {conflictWarning && (
              <div className="mt-3 rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800 flex items-center gap-2">
                <AlertCircle className="h-4 w-4 text-amber-600 shrink-0" />
                <span>{conflictWarning}</span>
              </div>
            )}

            <form onSubmit={handleBookAppointment} className="mt-4 space-y-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Buyer Lead *
                </label>
                <select
                  value={selectedLeadId}
                  onChange={(e) => setSelectedLeadId(e.target.value)}
                  required
                  className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs focus:border-propnexa-500 focus:outline-hidden"
                >
                  <option value="">-- Select Buyer Lead --</option>
                  {leads.map((l) => (
                    <option key={l.id} value={l.id}>
                      {l.full_name || l.name} ({l.preferred_city || 'Buyer'} · {l.lead_temperature?.toUpperCase()})
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Property Catalog Listing (Optional)
                </label>
                <select
                  value={selectedPropertyId}
                  onChange={(e) => {
                    setSelectedPropertyId(e.target.value);
                    const prop = properties.find((p) => p.id === Number(e.target.value));
                    if (prop) {
                      setLocation(`${prop.project_name}, ${prop.locality}, ${prop.city}`);
                      setTopic(`Site Visit: ${prop.property_title}`);
                    }
                  }}
                  className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs focus:border-propnexa-500 focus:outline-hidden"
                >
                  <option value="">-- Select Property (or general meeting) --</option>
                  {properties.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.property_title} ({p.locality}, {p.city} · {p.bhk})
                    </option>
                  ))}
                </select>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Appointment Type
                  </label>
                  <select
                    value={appointmentType}
                    onChange={(e) => setAppointmentType(e.target.value)}
                    className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs focus:border-propnexa-500 focus:outline-hidden"
                  >
                    <option value="site_visit">Site Visit</option>
                    <option value="property_demo">Property Demo</option>
                    <option value="buyer_meeting">Buyer Meeting</option>
                    <option value="online_consultation">Online Consultation</option>
                    <option value="follow_up_call">Follow-up Call</option>
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Scheduled Date *
                  </label>
                  <input
                    type="date"
                    value={bookDate}
                    onChange={(e) => setBookDate(e.target.value)}
                    required
                    className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs focus:border-propnexa-500 focus:outline-hidden"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Available Time Slots ({availableSlots.length} available) *
                </label>
                <div className="grid grid-cols-5 gap-2">
                  {['09:00', '10:30', '13:00', '14:30', '16:00'].map((slot) => {
                    const isAvailable = availableSlots.includes(slot);
                    return (
                      <button
                        key={slot}
                        type="button"
                        disabled={!isAvailable}
                        onClick={() => setBookSlot(slot)}
                        className={`rounded-xl border py-2 text-xs font-bold transition-all ${
                          bookSlot === slot
                            ? 'border-propnexa-600 bg-propnexa-600 text-white shadow-xs'
                            : isAvailable
                            ? 'border-slate-200 bg-white text-slate-700 hover:border-propnexa-400'
                            : 'border-slate-100 bg-slate-50 text-slate-300 cursor-not-allowed line-through'
                        }`}
                      >
                        {slot}
                      </button>
                    );
                  })}
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Meeting Location / Project Site Address
                </label>
                <input
                  type="text"
                  placeholder="e.g. Sales Gallery, Whitefield Main Road"
                  value={location}
                  onChange={(e) => setLocation(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs focus:border-propnexa-500 focus:outline-hidden"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Topic / Summary
                </label>
                <input
                  type="text"
                  value={topic}
                  onChange={(e) => setTopic(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs focus:border-propnexa-500 focus:outline-hidden"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Notes / Buyer Preferences
                </label>
                <textarea
                  rows={2}
                  placeholder="Specific units to inspect, parking requirements, or family members attending..."
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs focus:border-propnexa-500 focus:outline-hidden"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Automated Reminder Notification
                </label>
                <select
                  value={reminderMinutes}
                  onChange={(e) => setReminderMinutes(Number(e.target.value))}
                  className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs focus:border-propnexa-500 focus:outline-hidden"
                >
                  <option value={15}>15 minutes before</option>
                  <option value={30}>30 minutes before</option>
                  <option value={60}>1 hour before</option>
                  <option value={120}>2 hours before</option>
                  <option value={1440}>1 day before</option>
                </select>
              </div>

              <div className="flex items-center justify-end gap-2 pt-2 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => setBookingModalOpen(false)}
                  className="rounded-xl border border-slate-200 px-4 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={submitting}
                  className="rounded-xl bg-propnexa-600 px-4 py-2 text-xs font-semibold text-white hover:bg-propnexa-700 disabled:opacity-50"
                >
                  {submitting ? 'Confirming...' : 'Confirm Site Visit'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Reschedule Modal */}
      {rescheduleModalOpen && activeAppointment && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div
            className="fixed inset-0 bg-slate-900/60 backdrop-blur-xs"
            onClick={() => setRescheduleModalOpen(false)}
          />
          <div className="relative w-full max-w-md rounded-2xl bg-white p-6 shadow-2xl z-10 animate-in fade-in zoom-in-95">
            <h3 className="font-bold text-base text-slate-900">Reschedule Appointment</h3>
            <p className="mt-1 text-xs text-slate-500">{activeAppointment.topic}</p>

            <div className="mt-4 space-y-3">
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
                <select
                  value={rescheduleSlot}
                  onChange={(e) => setRescheduleSlot(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs focus:border-propnexa-500 focus:outline-hidden"
                >
                  {['09:00', '10:30', '13:00', '14:30', '16:00'].map((s) => (
                    <option key={s} value={s}>
                      {s}
                    </option>
                  ))}
                </select>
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
                onClick={handleRescheduleAppointment}
                className="rounded-xl bg-propnexa-600 px-4 py-2 text-xs font-semibold text-white hover:bg-propnexa-700"
              >
                Save New Time
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Cancel Modal */}
      {cancelModalOpen && activeAppointment && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div
            className="fixed inset-0 bg-slate-900/60 backdrop-blur-xs"
            onClick={() => setCancelModalOpen(false)}
          />
          <div className="relative w-full max-w-md rounded-2xl bg-white p-6 shadow-2xl z-10 animate-in fade-in zoom-in-95">
            <h3 className="font-bold text-base text-slate-900">Cancel Appointment</h3>
            <p className="mt-1 text-xs text-slate-500">
              Are you sure you want to cancel {activeAppointment.topic}?
            </p>

            <div className="mt-4">
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Reason for Cancellation
              </label>
              <textarea
                rows={3}
                placeholder="Buyer rescheduled, financial hold, or property already sold..."
                value={cancelReason}
                onChange={(e) => setCancelReason(e.target.value)}
                className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs focus:border-propnexa-500 focus:outline-hidden"
              />
            </div>

            <div className="mt-4 flex items-center justify-end gap-2 border-t border-slate-100 pt-3">
              <button
                type="button"
                onClick={() => setCancelModalOpen(false)}
                className="rounded-xl border border-slate-200 px-4 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-50"
              >
                Back
              </button>
              <button
                type="button"
                onClick={handleCancelAppointment}
                className="rounded-xl bg-rose-600 px-4 py-2 text-xs font-semibold text-white hover:bg-rose-700"
              >
                Confirm Cancellation
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
