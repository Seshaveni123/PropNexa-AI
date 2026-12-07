import React, { useEffect, useState } from 'react';
import { AlertCircle, Loader2, UserCheck, X } from 'lucide-react';
import { apiClient } from '../services/api';
import type { AuthUser } from '../contexts/AuthContext';
import type { Lead } from '../types';

interface LeadAssignModalProps {
  isOpen: boolean;
  lead: Lead | null;
  onClose: () => void;
  onAssigned: (updatedLead: Lead) => void;
}

export const LeadAssignModal: React.FC<LeadAssignModalProps> = ({
  isOpen,
  lead,
  onClose,
  onAssigned,
}) => {
  const [agencyUsers, setAgencyUsers] = useState<AuthUser[]>([]);
  const [selectedRepId, setSelectedRepId] = useState<string>('');
  const [notes, setNotes] = useState<string>('');
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (isOpen) {
      void apiClient
        .getAgencyUsers()
        .then((users) => setAgencyUsers(users))
        .catch(() => setAgencyUsers([]));
      setSelectedRepId(lead?.assigned_rep_id ? String(lead.assigned_rep_id) : '');
      setNotes('');
      setError(null);
    }
  }, [isOpen, lead]);

  if (!isOpen || !lead) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);

    const repId = selectedRepId ? parseInt(selectedRepId, 10) : null;
    try {
      const updated = await apiClient.assignLead(lead.id, repId, notes.trim() || undefined);
      onAssigned(updated);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to assign representative.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center overflow-y-auto bg-slate-950/60 p-4 backdrop-blur-sm animate-in fade-in">
      <div className="relative w-full max-w-md rounded-2xl border border-slate-200 bg-white p-6 shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-100 pb-3">
          <div className="flex items-center gap-2">
            <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-propnexa-50 text-propnexa-600">
              <UserCheck className="h-4 w-4" />
            </span>
            <h2 className="text-sm font-bold text-slate-900">Assign Sales Representative</h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1 text-slate-400 hover:bg-slate-100"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {error && (
          <div className="mt-3 flex items-center gap-2 rounded-xl border border-red-200 bg-red-50 p-2.5 text-xs text-red-700">
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-4 space-y-4">
          <div className="rounded-xl border border-slate-100 bg-slate-50 p-3 text-xs">
            <p className="font-semibold text-slate-800">
              {lead.full_name || lead.name || `Lead #${lead.id}`}
            </p>
            <p className="mt-0.5 text-slate-500">
              {lead.preferred_bhk} · {lead.preferred_property_type} · {lead.preferred_city}
            </p>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700">Select Sales Rep</label>
            <select
              value={selectedRepId}
              onChange={(e) => setSelectedRepId(e.target.value)}
              className="mt-1 block w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs text-slate-900 focus:border-propnexa-500 focus:outline-none focus:ring-1 focus:ring-propnexa-500"
            >
              <option value="">-- Unassign Lead --</option>
              {agencyUsers.map((u) => (
                <option key={u.id} value={u.id}>
                  {u.name} ({u.role}) — {u.email}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700">Assignment Note (optional)</label>
            <textarea
              rows={2}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="e.g. Assigned for follow-up and site visit coordination."
              className="mt-1 block w-full rounded-xl border border-slate-200 px-3 py-2 text-xs text-slate-900 placeholder:text-slate-400 focus:border-propnexa-500 focus:outline-none focus:ring-1 focus:ring-propnexa-500"
            />
          </div>

          <div className="flex items-center justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={onClose}
              disabled={saving}
              className="rounded-xl border border-slate-200 px-3.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={saving}
              className="inline-flex items-center gap-1.5 rounded-xl bg-propnexa-600 px-4 py-1.5 text-xs font-semibold text-white shadow-sm hover:bg-propnexa-700 disabled:opacity-50"
            >
              {saving ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : null}
              Confirm Assignment
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
