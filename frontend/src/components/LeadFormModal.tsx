import React, { useEffect, useState } from 'react';
import { AlertCircle, Loader2, Sparkles, X } from 'lucide-react';
import { apiClient } from '../services/api';
import type { AuthUser } from '../contexts/AuthContext';
import type { Lead, LeadPayload, LeadStatus, LeadTemperature } from '../types';

interface LeadFormModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSaved: (lead: Lead) => void;
  initialLead?: Lead | null;
}

const PROPERTY_TYPES = ['Apartment', 'Villa', 'Plot', 'Commercial', 'Penthouse'];
const BHK_OPTIONS = ['1 BHK', '2 BHK', '3 BHK', '4+ BHK', 'Commercial Space'];
const CITIES = [
  'Bengaluru',
  'Mumbai',
  'Pune',
  'Hyderabad',
  'Gurugram',
  'Chennai',
  'Delhi NCR',
  'Kolkata',
  'Other',
];
const LEAD_SOURCES = [
  { value: 'website', label: 'Agency Website' },
  { value: 'referral', label: 'Client Referral' },
  { value: 'social_media', label: 'Social Media / Meta' },
  { value: 'advertisement', label: 'Digital Advertisement' },
  { value: 'walk_in', label: 'Walk-in Inquiry' },
  { value: 'call', label: 'Direct Phone Call' },
  { value: 'manual_entry', label: 'Manual Entry' },
];
const STATUS_OPTIONS: { value: LeadStatus; label: string }[] = [
  { value: 'new', label: 'New Inquiry' },
  { value: 'contacted', label: 'Contacted' },
  { value: 'qualified', label: 'Qualified Buyer' },
  { value: 'site_visit', label: 'Site Visit Scheduled' },
  { value: 'negotiation', label: 'In Negotiation' },
  { value: 'converted', label: 'Converted / Closed' },
  { value: 'lost', label: 'Lost / Dropped' },
];
const TEMPERATURE_OPTIONS: { value: LeadTemperature; label: string; desc: string }[] = [
  { value: 'hot', label: '🔥 Hot', desc: 'Ready to buy within 30-60 days' },
  { value: 'warm', label: '☀️ Warm', desc: 'Exploring options (2-4 months)' },
  { value: 'cold', label: '❄️ Cold', desc: 'Long-term / casual inquiry' },
];

function formatInrHelper(amount: number | undefined): string {
  if (!amount || isNaN(amount)) return '';
  if (amount >= 10000000) {
    const cr = amount / 10000000;
    return `≈ ₹${cr.toFixed(2)} Cr`;
  }
  if (amount >= 100000) {
    const l = amount / 100000;
    return `≈ ₹${l.toFixed(2)} Lakhs`;
  }
  return `≈ ₹${amount.toLocaleString('en-IN')}`;
}

export const LeadFormModal: React.FC<LeadFormModalProps> = ({
  isOpen,
  onClose,
  onSaved,
  initialLead,
}) => {
  const isEdit = Boolean(initialLead);

  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [phone, setPhone] = useState('');
  const [whatsapp, setWhatsapp] = useState('');
  const [budgetMin, setBudgetMin] = useState<string>('');
  const [budgetMax, setBudgetMax] = useState<string>('');
  const [preferredCity, setPreferredCity] = useState('Bengaluru');
  const [preferredLocality, setPreferredLocality] = useState('');
  const [preferredPropertyType, setPreferredPropertyType] = useState('Apartment');
  const [preferredBhk, setPreferredBhk] = useState('3 BHK');
  const [preferredAreaMin, setPreferredAreaMin] = useState<string>('');
  const [preferredAreaMax, setPreferredAreaMax] = useState<string>('');
  const [purpose, setPurpose] = useState<'buy' | 'invest'>('buy');
  const [leadSource, setLeadSource] = useState('website');
  const [leadStatus, setLeadStatus] = useState<LeadStatus>('new');
  const [leadTemperature, setLeadTemperature] = useState<LeadTemperature>('warm');
  const [assignedRepId, setAssignedRepId] = useState<string>('');
  const [notes, setNotes] = useState('');

  const [agencyUsers, setAgencyUsers] = useState<AuthUser[]>([]);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (isOpen) {
      void apiClient
        .getAgencyUsers()
        .then((users) => setAgencyUsers(users))
        .catch(() => setAgencyUsers([]));
    }
  }, [isOpen]);

  useEffect(() => {
    if (initialLead) {
      setFullName(initialLead.full_name || initialLead.name || '');
      setEmail(initialLead.email || '');
      setPhone(initialLead.phone_number || initialLead.phone || '');
      setWhatsapp(initialLead.whatsapp_number || initialLead.phone_number || initialLead.phone || '');
      setBudgetMin(initialLead.budget_min ? String(initialLead.budget_min) : '');
      setBudgetMax(initialLead.budget_max ? String(initialLead.budget_max) : '');
      setPreferredCity(initialLead.preferred_city || 'Bengaluru');
      setPreferredLocality(initialLead.preferred_locality || '');
      setPreferredPropertyType(initialLead.preferred_property_type || 'Apartment');
      setPreferredBhk(initialLead.preferred_bhk || '3 BHK');
      setPreferredAreaMin(initialLead.preferred_area_min ? String(initialLead.preferred_area_min) : '');
      setPreferredAreaMax(initialLead.preferred_area_max ? String(initialLead.preferred_area_max) : '');
      setPurpose((initialLead.purpose as any) || 'buy');
      setLeadSource(initialLead.lead_source || 'website');
      setLeadStatus((initialLead.lead_status as any) || 'new');
      setLeadTemperature((initialLead.lead_temperature as any) || 'warm');
      setAssignedRepId(initialLead.assigned_rep_id ? String(initialLead.assigned_rep_id) : '');
      setNotes(initialLead.notes || '');
    } else {
      setFullName('');
      setEmail('');
      setPhone('');
      setWhatsapp('');
      setBudgetMin('');
      setBudgetMax('');
      setPreferredCity('Bengaluru');
      setPreferredLocality('');
      setPreferredPropertyType('Apartment');
      setPreferredBhk('3 BHK');
      setPreferredAreaMin('');
      setPreferredAreaMax('');
      setPurpose('buy');
      setLeadSource('website');
      setLeadStatus('new');
      setLeadTemperature('warm');
      setAssignedRepId('');
      setNotes('');
    }
    setError(null);
  }, [initialLead, isOpen]);

  if (!isOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!fullName.trim()) {
      setError('Buyer name is required.');
      return;
    }

    const bMin = budgetMin ? parseFloat(budgetMin) : undefined;
    const bMax = budgetMax ? parseFloat(budgetMax) : undefined;
    if (bMin && bMax && bMin > bMax) {
      setError('Minimum budget cannot exceed maximum budget.');
      return;
    }

    const aMin = preferredAreaMin ? parseFloat(preferredAreaMin) : undefined;
    const aMax = preferredAreaMax ? parseFloat(preferredAreaMax) : undefined;
    if (aMin && aMax && aMin > aMax) {
      setError('Minimum area cannot exceed maximum area.');
      return;
    }

    setSaving(true);
    setError(null);

    const payload: LeadPayload = {
      full_name: fullName.trim(),
      name: fullName.trim(),
      email: email.trim() || undefined,
      phone_number: phone.trim() || undefined,
      phone: phone.trim() || undefined,
      whatsapp_number: whatsapp.trim() || undefined,
      budget_min: bMin,
      budget_max: bMax,
      preferred_city: preferredCity,
      preferred_locality: preferredLocality.trim() || undefined,
      preferred_property_type: preferredPropertyType,
      preferred_bhk: preferredBhk,
      preferred_area_min: aMin,
      preferred_area_max: aMax,
      purpose,
      lead_source: leadSource,
      lead_status: leadStatus,
      lead_temperature: leadTemperature,
      assigned_rep_id: assignedRepId ? parseInt(assignedRepId, 10) : null,
      notes: notes.trim() || undefined,
    };

    try {
      let saved: Lead;
      if (isEdit && initialLead) {
        saved = await apiClient.updateLead(initialLead.id, payload);
      } else {
        saved = await apiClient.createLead(payload);
      }
      onSaved(saved);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save buyer lead.');
    } finally {
      setSaving(false);
    }
  };

  const copyPhoneToWhatsapp = () => {
    if (phone && !whatsapp) {
      setWhatsapp(phone);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center overflow-y-auto bg-slate-950/60 p-4 backdrop-blur-sm animate-in fade-in">
      <div className="relative max-h-[92vh] w-full max-w-3xl overflow-y-auto rounded-2xl border border-slate-200 bg-white p-6 shadow-2xl">
        {/* Header */}
        <div className="flex items-center justify-between border-b border-slate-100 pb-4">
          <div>
            <div className="flex items-center gap-2">
              <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-propnexa-50 text-propnexa-600">
                <Sparkles className="h-4 w-4" />
              </span>
              <h2 className="text-lg font-bold text-slate-900">
                {isEdit ? 'Edit Buyer Lead Dossier' : 'New Real Estate Lead'}
              </h2>
            </div>
            <p className="mt-0.5 text-xs text-slate-500">
              Capture buyer requirements, budget thresholds, and sales qualification attributes.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {error && (
          <div className="mt-4 flex items-center gap-2 rounded-xl border border-red-200 bg-red-50 p-3 text-xs font-medium text-red-800">
            <AlertCircle className="h-4 w-4 shrink-0 text-red-600" />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-5 space-y-5">
          {/* Section 1: Contact Details */}
          <div>
            <h3 className="text-xs font-bold uppercase tracking-wider text-slate-400">
              1. Prospect Contact Info
            </h3>
            <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div className="sm:col-span-2">
                <label className="block text-xs font-medium text-slate-700">
                  Full Name / Household Name <span className="text-red-500">*</span>
                </label>
                <input
                  type="text"
                  required
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder="e.g. Anand & Sunita Kulkarni"
                  className="mt-1 block w-full rounded-xl border border-slate-200 px-3 py-2 text-xs text-slate-900 placeholder:text-slate-400 focus:border-propnexa-500 focus:outline-none focus:ring-1 focus:ring-propnexa-500"
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-700">Email Address</label>
                <input
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="buyer@domain.com"
                  className="mt-1 block w-full rounded-xl border border-slate-200 px-3 py-2 text-xs text-slate-900 placeholder:text-slate-400 focus:border-propnexa-500 focus:outline-none focus:ring-1 focus:ring-propnexa-500"
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-700">Phone Number</label>
                <input
                  type="text"
                  value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                  onBlur={copyPhoneToWhatsapp}
                  placeholder="+91 98450 12345"
                  className="mt-1 block w-full rounded-xl border border-slate-200 px-3 py-2 text-xs text-slate-900 placeholder:text-slate-400 focus:border-propnexa-500 focus:outline-none focus:ring-1 focus:ring-propnexa-500"
                />
              </div>

              <div>
                <div className="flex items-center justify-between">
                  <label className="block text-xs font-medium text-slate-700">WhatsApp Number</label>
                  {phone && !whatsapp && (
                    <button
                      type="button"
                      onClick={copyPhoneToWhatsapp}
                      className="text-[11px] font-medium text-propnexa-600 hover:underline"
                    >
                      Use Phone
                    </button>
                  )}
                </div>
                <input
                  type="text"
                  value={whatsapp}
                  onChange={(e) => setWhatsapp(e.target.value)}
                  placeholder="+91 98450 12345"
                  className="mt-1 block w-full rounded-xl border border-slate-200 px-3 py-2 text-xs text-slate-900 placeholder:text-slate-400 focus:border-propnexa-500 focus:outline-none focus:ring-1 focus:ring-propnexa-500"
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-700">Inquiry Purpose</label>
                <div className="mt-1 grid grid-cols-2 gap-2">
                  <button
                    type="button"
                    onClick={() => setPurpose('buy')}
                    className={`rounded-xl border py-2 text-xs font-medium ${
                      purpose === 'buy'
                        ? 'border-propnexa-600 bg-propnexa-50 text-propnexa-900 ring-1 ring-propnexa-600'
                        : 'border-slate-200 text-slate-600 hover:bg-slate-50'
                    }`}
                  >
                    🏡 End-Use (Buy)
                  </button>
                  <button
                    type="button"
                    onClick={() => setPurpose('invest')}
                    className={`rounded-xl border py-2 text-xs font-medium ${
                      purpose === 'invest'
                        ? 'border-propnexa-600 bg-propnexa-50 text-propnexa-900 ring-1 ring-propnexa-600'
                        : 'border-slate-200 text-slate-600 hover:bg-slate-50'
                    }`}
                  >
                    📈 Investment
                  </button>
                </div>
              </div>
            </div>
          </div>

          {/* Section 2: Property Requirements & Budget */}
          <div className="border-t border-slate-100 pt-4">
            <h3 className="text-xs font-bold uppercase tracking-wider text-slate-400">
              2. Real Estate Requirements & Budget (INR)
            </h3>
            <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-3">
              <div>
                <label className="block text-xs font-medium text-slate-700">Min Budget (₹)</label>
                <input
                  type="number"
                  min="0"
                  step="50000"
                  value={budgetMin}
                  onChange={(e) => setBudgetMin(e.target.value)}
                  placeholder="e.g. 15000000"
                  className="mt-1 block w-full rounded-xl border border-slate-200 px-3 py-2 text-xs text-slate-900 placeholder:text-slate-400 focus:border-propnexa-500 focus:outline-none focus:ring-1 focus:ring-propnexa-500"
                />
                <span className="mt-0.5 block text-[10px] font-medium text-propnexa-700">
                  {formatInrHelper(budgetMin ? parseFloat(budgetMin) : undefined)}
                </span>
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-700">Max Budget (₹)</label>
                <input
                  type="number"
                  min="0"
                  step="50000"
                  value={budgetMax}
                  onChange={(e) => setBudgetMax(e.target.value)}
                  placeholder="e.g. 22000000"
                  className="mt-1 block w-full rounded-xl border border-slate-200 px-3 py-2 text-xs text-slate-900 placeholder:text-slate-400 focus:border-propnexa-500 focus:outline-none focus:ring-1 focus:ring-propnexa-500"
                />
                <span className="mt-0.5 block text-[10px] font-medium text-propnexa-700">
                  {formatInrHelper(budgetMax ? parseFloat(budgetMax) : undefined)}
                </span>
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-700">Property Type</label>
                <select
                  value={preferredPropertyType}
                  onChange={(e) => setPreferredPropertyType(e.target.value)}
                  className="mt-1 block w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs text-slate-900 focus:border-propnexa-500 focus:outline-none focus:ring-1 focus:ring-propnexa-500"
                >
                  {PROPERTY_TYPES.map((t) => (
                    <option key={t} value={t}>
                      {t}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-700">BHK Preference</label>
                <select
                  value={preferredBhk}
                  onChange={(e) => setPreferredBhk(e.target.value)}
                  className="mt-1 block w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs text-slate-900 focus:border-propnexa-500 focus:outline-none focus:ring-1 focus:ring-propnexa-500"
                >
                  {BHK_OPTIONS.map((b) => (
                    <option key={b} value={b}>
                      {b}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-700">Target City</label>
                <select
                  value={preferredCity}
                  onChange={(e) => setPreferredCity(e.target.value)}
                  className="mt-1 block w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs text-slate-900 focus:border-propnexa-500 focus:outline-none focus:ring-1 focus:ring-propnexa-500"
                >
                  {CITIES.map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-700">Target Locality</label>
                <input
                  type="text"
                  value={preferredLocality}
                  onChange={(e) => setPreferredLocality(e.target.value)}
                  placeholder="e.g. Sarjapur / Whitefield"
                  className="mt-1 block w-full rounded-xl border border-slate-200 px-3 py-2 text-xs text-slate-900 placeholder:text-slate-400 focus:border-propnexa-500 focus:outline-none focus:ring-1 focus:ring-propnexa-500"
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-700">Min Area (Sq.Ft)</label>
                <input
                  type="number"
                  min="0"
                  value={preferredAreaMin}
                  onChange={(e) => setPreferredAreaMin(e.target.value)}
                  placeholder="1400"
                  className="mt-1 block w-full rounded-xl border border-slate-200 px-3 py-2 text-xs text-slate-900 placeholder:text-slate-400 focus:border-propnexa-500 focus:outline-none focus:ring-1 focus:ring-propnexa-500"
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-700">Max Area (Sq.Ft)</label>
                <input
                  type="number"
                  min="0"
                  value={preferredAreaMax}
                  onChange={(e) => setPreferredAreaMax(e.target.value)}
                  placeholder="2100"
                  className="mt-1 block w-full rounded-xl border border-slate-200 px-3 py-2 text-xs text-slate-900 placeholder:text-slate-400 focus:border-propnexa-500 focus:outline-none focus:ring-1 focus:ring-propnexa-500"
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-700">Lead Source</label>
                <select
                  value={leadSource}
                  onChange={(e) => setLeadSource(e.target.value)}
                  className="mt-1 block w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs text-slate-900 focus:border-propnexa-500 focus:outline-none focus:ring-1 focus:ring-propnexa-500"
                >
                  {LEAD_SOURCES.map((s) => (
                    <option key={s.value} value={s.value}>
                      {s.label}
                    </option>
                  ))}
                </select>
              </div>
            </div>
          </div>

          {/* Section 3: Pipeline & Assignment */}
          <div className="border-t border-slate-100 pt-4">
            <h3 className="text-xs font-bold uppercase tracking-wider text-slate-400">
              3. Sales Pipeline & Assignment
            </h3>
            <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-3">
              <div>
                <label className="block text-xs font-medium text-slate-700">Pipeline Stage</label>
                <select
                  value={leadStatus}
                  onChange={(e) => setLeadStatus(e.target.value as LeadStatus)}
                  className="mt-1 block w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs text-slate-900 focus:border-propnexa-500 focus:outline-none focus:ring-1 focus:ring-propnexa-500"
                >
                  {STATUS_OPTIONS.map((st) => (
                    <option key={st.value} value={st.value}>
                      {st.label}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-700">Lead Temperature</label>
                <select
                  value={leadTemperature}
                  onChange={(e) => setLeadTemperature(e.target.value as LeadTemperature)}
                  className="mt-1 block w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs text-slate-900 focus:border-propnexa-500 focus:outline-none focus:ring-1 focus:ring-propnexa-500"
                >
                  {TEMPERATURE_OPTIONS.map((tmp) => (
                    <option key={tmp.value} value={tmp.value}>
                      {tmp.label} — {tmp.desc}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-700">Assign Representative</label>
                <div className="relative mt-1">
                  <select
                    value={assignedRepId}
                    onChange={(e) => setAssignedRepId(e.target.value)}
                    className="block w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs text-slate-900 focus:border-propnexa-500 focus:outline-none focus:ring-1 focus:ring-propnexa-500"
                  >
                    <option value="">-- Unassigned --</option>
                    {agencyUsers.map((u) => (
                      <option key={u.id} value={u.id}>
                        {u.name} ({u.role})
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="sm:col-span-3">
                <label className="block text-xs font-medium text-slate-700">
                  Initial Buyer Notes & Specific Criteria
                </label>
                <textarea
                  rows={2}
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  placeholder="e.g. Higher floor preferred, ready to book with home loan approval in place."
                  className="mt-1 block w-full rounded-xl border border-slate-200 px-3 py-2 text-xs text-slate-900 placeholder:text-slate-400 focus:border-propnexa-500 focus:outline-none focus:ring-1 focus:ring-propnexa-500"
                />
              </div>
            </div>
          </div>

          {/* Form Actions */}
          <div className="flex items-center justify-end gap-2.5 border-t border-slate-100 pt-4">
            <button
              type="button"
              onClick={onClose}
              disabled={saving}
              className="rounded-xl border border-slate-200 bg-white px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={saving}
              className="inline-flex items-center gap-2 rounded-xl bg-propnexa-600 px-5 py-2 text-xs font-semibold text-white shadow-sm hover:bg-propnexa-700 disabled:opacity-50"
            >
              {saving ? (
                <>
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  <span>Saving...</span>
                </>
              ) : (
                <span>{isEdit ? 'Update Lead' : 'Create Buyer Lead'}</span>
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
