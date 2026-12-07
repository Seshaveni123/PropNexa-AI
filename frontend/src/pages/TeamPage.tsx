import React, { useEffect, useState } from 'react';
import { AlertCircle, CheckCircle2, RefreshCw, Shield, Users2 } from 'lucide-react';
import { Card } from '../components/Card';
import { PageHeader } from '../components/PageHeader';
import { useAuth, type AuthUser, type UserRole } from '../contexts/AuthContext';
import { apiClient } from '../services/api';

const ROLE_OPTIONS: Array<{ value: UserRole; label: string }> = [
  { value: 'admin', label: 'Admin' },
  { value: 'sales_manager', label: 'Sales Manager' },
  { value: 'sales_rep', label: 'Sales Rep' },
];

export const TeamPage: React.FC = () => {
  const { user } = useAuth();
  const [members, setMembers] = useState<AuthUser[]>([]);
  const [loading, setLoading] = useState(false);
  const [updatingId, setUpdatingId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  const canListTeam = user?.role === 'admin' || user?.role === 'sales_manager';
  const isAdmin = user?.role === 'admin';

  const loadMembers = async () => {
    if (!canListTeam) {
      setMembers(user ? [user] : []);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const list = await apiClient.listWorkspaceUsers();
      setMembers(list);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load workspace members.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadMembers();
  }, [user?.id, user?.role]);

  const handleRoleChange = async (memberId: number, newRole: UserRole) => {
    setUpdatingId(memberId);
    setError(null);
    setStatusMsg(null);
    try {
      const updated = await apiClient.updateUserRole(memberId, newRole);
      setMembers((prev) => prev.map((m) => (m.id === memberId ? updated : m)));
      setStatusMsg(`Updated ${updated.name}'s role to ${newRole}.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to update user role.');
    } finally {
      setUpdatingId(null);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Team & Role Access"
        description="View workspace members and manage role-based permissions for Admins, Sales Managers, and Sales Reps."
        eyebrow="Administration"
        actions={
          canListTeam ? (
            <button
              type="button"
              onClick={() => void loadMembers()}
              disabled={loading}
              className="inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-xs font-medium text-slate-700 shadow-sm hover:bg-slate-50"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
              Refresh Team
            </button>
          ) : undefined
        }
      />

      {statusMsg && (
        <div className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs font-medium text-emerald-800">
          <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600" />
          <span>{statusMsg}</span>
        </div>
      )}

      {error && (
        <div className="flex items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 px-4 py-2.5 text-xs font-medium text-rose-800">
          <AlertCircle className="h-4 w-4 shrink-0 text-rose-600" />
          <span>{error}</span>
        </div>
      )}

      <Card className="p-5">
        <h3 className="mb-4 flex items-center gap-2 text-sm font-semibold text-slate-900">
          <Users2 className="h-4 w-4 text-propnexa-600" /> Workspace Members (
          {members.length})
        </h3>
        <div className="space-y-3">
          {members.map((member) => (
            <div
              key={member.id}
              className="flex flex-col justify-between gap-3 rounded-xl border border-slate-200 bg-slate-50/70 p-3.5 sm:flex-row sm:items-center"
            >
              <div className="flex items-center gap-3">
                <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-propnexa-500 to-slate-900 text-sm font-bold text-white">
                  {member.name.charAt(0).toUpperCase()}
                </div>
                <div>
                  <p className="text-sm font-semibold text-slate-900">
                    {member.name}
                    {member.id === user?.id ? ' (You)' : ''}
                  </p>
                  <p className="text-xs text-slate-500">
                    {member.email} · {member.company}
                  </p>
                </div>
              </div>

              <div className="flex items-center gap-2">
                {isAdmin && member.id !== user?.id ? (
                  <select
                    aria-label={`Role for ${member.name}`}
                    value={member.role}
                    disabled={updatingId === member.id}
                    onChange={(e) =>
                      void handleRoleChange(member.id, e.target.value as UserRole)
                    }
                    className="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-700 focus:border-propnexa-600 focus:outline-none"
                  >
                    {ROLE_OPTIONS.map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                ) : (
                  <span className="rounded-full bg-propnexa-50 px-3 py-1 text-xs font-semibold text-propnexa-700">
                    {ROLE_OPTIONS.find((r) => r.value === member.role)?.label ||
                      member.role}
                  </span>
                )}
              </div>
            </div>
          ))}
        </div>
      </Card>

      <Card className="p-5">
        <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold text-slate-900">
          <Shield className="h-4 w-4 text-propnexa-600" /> PropNexa Role Permissions
        </h3>
        <div className="space-y-2.5">
          {[
            {
              role: 'Admin',
              desc: 'Full workspace control: user role assignments, knowledge base indexing/uploads, CRM, analytics, and settings.',
              style: 'border-propnexa-200 bg-propnexa-50/70 text-propnexa-800',
            },
            {
              role: 'Sales Manager',
              desc: 'View team members, manage knowledge base indexing/uploads, oversee leads, conversations, site visits, and analytics.',
              style: 'border-amber-200 bg-amber-50/60 text-amber-900',
            },
            {
              role: 'Sales Rep',
              desc: 'Manage assigned leads, AI assistant conversations, site visits, follow-ups, and view pipeline analytics.',
              style: 'border-slate-200 bg-slate-50 text-slate-800',
            },
          ].map((r) => (
            <div
              key={r.role}
              className={`flex flex-col gap-1 rounded-xl border p-3.5 sm:flex-row sm:items-center sm:gap-4 ${r.style}`}
            >
              <span className="w-28 shrink-0 text-xs font-bold">{r.role}</span>
              <p className="text-xs text-slate-600">{r.desc}</p>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
};
