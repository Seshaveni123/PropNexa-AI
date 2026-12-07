import React, { useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Flame,
  MessageSquareText,
  RefreshCw,
  Sparkles,
  UserCheck,
  Users,
} from 'lucide-react';
import { Card } from '../components/Card';
import { EmptyState } from '../components/EmptyState';
import { PageHeader } from '../components/PageHeader';
import { apiClient } from '../services/api';
import type { ConversationSession, Lead } from '../types';

interface HandoffCandidate {
  session: ConversationSession;
  lead?: Lead;
  reason: string;
  priority: 'urgent' | 'high';
}

export const HandoffPage: React.FC = () => {
  const navigate = useNavigate();
  const [sessions, setSessions] = useState<ConversationSession[]>([]);
  const [leads, setLeads] = useState<Lead[]>([]);
  const [claimedIds, setClaimedIds] = useState<Record<string, boolean>>({});
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = async () => {
    setLoading(true);
    setError(null);
    try {
      const [sessionList, leadList] = await Promise.all([
        apiClient.getConversations(),
        apiClient.getLeads(),
      ]);
      setSessions(sessionList);
      setLeads(leadList);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Unable to load handoff queue.'
      );
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadData();
  }, []);

  const candidates = useMemo<HandoffCandidate[]>(() => {
    const leadMap = new Map<number, Lead>();
    leads.forEach((l) => leadMap.set(l.id, l));

    const results: HandoffCandidate[] = [];
    for (const session of sessions) {
      const lead = session.lead_id ? leadMap.get(session.lead_id) : undefined;
      const sentiment = (session.sentiment || lead?.sentiment || '').toLowerCase();
      const score = lead?.lead_score ?? 0;
      const category = (lead?.lead_category || '').toUpperCase();

      if (sentiment === 'negative') {
        results.push({
          session,
          lead,
          reason: 'Negative sentiment detected — human empathy recommended',
          priority: 'urgent',
        });
      } else if (category === 'HOT' || score >= 75) {
        results.push({
          session,
          lead,
          reason: `High purchase intent (Score ${score}, ${category}) — ready to close`,
          priority: 'high',
        });
      }
    }
    return results;
  }, [sessions, leads]);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Live Handoff"
        description="Monitor active AI conversations and seamlessly take over when a prospect shows high intent or needs human assistance."
        eyebrow="Sales Intelligence"
        actions={
          <button
            type="button"
            onClick={() => void loadData()}
            disabled={loading}
            className="inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-xs font-medium text-slate-700 shadow-sm hover:bg-slate-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
            Refresh Queue
          </button>
        }
      />

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <Card className="p-4">
          <p className="text-xs font-medium text-slate-500">Active Sessions</p>
          <p className="mt-1 font-display text-2xl font-bold text-slate-900">
            {sessions.length}
          </p>
        </Card>
        <Card className="p-4">
          <p className="text-xs font-medium text-slate-500">Handoff Queue</p>
          <p className="mt-1 font-display text-2xl font-bold text-propnexa-600">
            {candidates.length}
          </p>
        </Card>
        <Card className="p-4">
          <p className="text-xs font-medium text-slate-500">Claimed by Rep</p>
          <p className="mt-1 font-display text-2xl font-bold text-emerald-600">
            {Object.values(claimedIds).filter(Boolean).length}
          </p>
        </Card>
      </div>

      {error ? (
        <EmptyState
          icon={AlertTriangle}
          tone="warning"
          title="Unable to load handoff queue"
          description={error}
        />
      ) : candidates.length === 0 && !loading ? (
        <EmptyState
          icon={Users}
          title="No active handoff requests"
          description="When an AI conversation detects high purchase intent (HOT / score 75+) or negative sentiment, it will appear here automatically."
          action={
            <button
              type="button"
              onClick={() => navigate('/admin/conversations')}
              className="btn-secondary text-xs"
            >
              Browse All Conversations
            </button>
          }
        />
      ) : (
        <div className="space-y-3">
          {candidates.map(({ session, lead, reason, priority }) => {
            const isClaimed = !!claimedIds[session.session_id];
            return (
              <Card key={session.session_id} className="p-5">
                <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
                  <div className="space-y-1.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <span
                        className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                          priority === 'urgent'
                            ? 'bg-rose-50 text-rose-700 border border-rose-200'
                            : 'bg-amber-50 text-amber-700 border border-amber-200'
                        }`}
                      >
                        {priority === 'urgent' ? (
                          <AlertTriangle className="h-3 w-3" />
                        ) : (
                          <Flame className="h-3 w-3" />
                        )}
                        {priority === 'urgent' ? 'Urgent Escalation' : 'Hot Lead Ready'}
                      </span>
                      <span className="font-mono text-xs text-slate-500">
                        {session.session_id}
                      </span>
                      <span className="rounded bg-slate-100 px-2 py-0.5 text-[11px] font-medium uppercase text-slate-600">
                        {session.channel}
                      </span>
                    </div>
                    <p className="text-sm font-semibold text-slate-900">
                      {lead?.name || 'Unidentified Prospect'}
                      {lead?.company ? ` · ${lead.company}` : ''}
                    </p>
                    <p className="text-xs text-slate-600">{reason}</p>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    {lead && (
                      <button
                        type="button"
                        onClick={() => navigate(`/admin/lead-details/${lead.id}`)}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
                      >
                        <UserCheck className="h-3.5 w-3.5" />
                        Lead Dossier
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={() => navigate('/admin/conversations')}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
                    >
                      <MessageSquareText className="h-3.5 w-3.5" />
                      Transcript
                    </button>
                    <button
                      type="button"
                      onClick={() =>
                        setClaimedIds((prev) => ({
                          ...prev,
                          [session.session_id]: !prev[session.session_id],
                        }))
                      }
                      className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold transition-colors ${
                        isClaimed
                          ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                          : 'bg-propnexa-600 text-white hover:bg-propnexa-700'
                      }`}
                    >
                      {isClaimed ? (
                        <>
                          <CheckCircle2 className="h-3.5 w-3.5" />
                          Claimed by You
                        </>
                      ) : (
                        <>
                          <Sparkles className="h-3.5 w-3.5" />
                          Claim Handoff
                          <ArrowRight className="h-3 w-3" />
                        </>
                      )}
                    </button>
                  </div>
                </div>
              </Card>
            );
          })}
        </div>
      )}

      <Card className="p-5">
        <h3 className="mb-3 text-sm font-semibold text-slate-900">
          How Live Handoff Works
        </h3>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          {[
            {
              step: '1',
              title: 'AI detects trigger',
              desc: 'High intent (HOT / score 75+) or negative sentiment detected automatically',
            },
            {
              step: '2',
              title: 'Context preserved',
              desc: 'Full transcript, objections, and lead score appear in the handoff queue',
            },
            {
              step: '3',
              title: 'Seamless takeover',
              desc: 'Claim the session and jump straight into the Lead Dossier or transcript',
            },
          ].map((s) => (
            <div key={s.step} className="flex items-start gap-3">
              <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-gradient-propnexa text-xs font-bold text-white">
                {s.step}
              </div>
              <div>
                <p className="text-xs font-semibold text-slate-900">{s.title}</p>
                <p className="mt-0.5 text-xs text-slate-500">{s.desc}</p>
              </div>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
};
