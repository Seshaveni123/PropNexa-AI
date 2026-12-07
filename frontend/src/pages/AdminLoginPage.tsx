import React, { useEffect, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import {
  AlertCircle,
  ArrowRight,
  Building2,
  Eye,
  EyeOff,
  Loader2,
  Lock,
  Mail,
  ShieldAlert,
  ShieldCheck,
} from 'lucide-react';
import { PropNexaLogo } from '../components/PropNexaLogo';
import { useAuth } from '../contexts/AuthContext';

export const AdminLoginPage: React.FC = () => {
  const navigate = useNavigate();
  const location = useLocation();
  const { login, loading, error, clearError, sessionNotice, clearSessionNotice } = useAuth();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPw, setShowPw] = useState(false);
  const [fieldErrors, setFieldErrors] = useState<{ email?: string; password?: string }>({});

  useEffect(() => {
    document.title = 'Admin Portal Login | PropNexa';
    return () => {
      clearError();
    };
  }, [clearError]);

  const validate = () => {
    const errs: { email?: string; password?: string } = {};
    if (!email.trim()) errs.email = 'Agency email is required.';
    else if (!/\S+@\S+\.\S+/.test(email)) errs.email = 'Enter a valid email address.';
    if (!password) errs.password = 'Password is required.';
    setFieldErrors(errs);
    return Object.keys(errs).length === 0;
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    clearError();
    clearSessionNotice();
    if (!validate()) return;
    try {
      await login(email.trim(), password, 'admin');
      const from = (location.state as { from?: string } | null)?.from;
      if (from && from.startsWith('/admin') && from !== '/admin/login') {
        navigate(from, { replace: true });
      } else {
        navigate('/admin/overview', { replace: true });
      }
    } catch {
      // Error surfaced via AuthContext
    }
  };

  return (
    <div className="min-h-screen bg-slate-950 flex flex-col lg:flex-row text-white">
      {/* Left Private Agency Branding */}
      <div className="hidden lg:flex lg:w-[46%] bg-gradient-to-br from-slate-950 via-slate-900 to-emerald-950 relative overflow-hidden flex-col justify-between p-12 border-r border-slate-800/80">
        <div className="pointer-events-none absolute inset-0">
          <div className="absolute -top-24 -right-24 h-96 w-96 rounded-full bg-propnexa-500/20 blur-3xl" />
          <div className="absolute -bottom-24 -left-16 h-80 w-80 rounded-full bg-amber-500/10 blur-3xl" />
        </div>

        <div className="relative z-10 flex items-center justify-between">
          <Link to="/" className="hover:opacity-90 transition">
            <PropNexaLogo size="lg" light />
          </Link>
          <span className="rounded-full border border-amber-400/30 bg-amber-500/10 px-3 py-1 text-[11px] font-bold tracking-wide text-amber-300">
            Private Agency Portal
          </span>
        </div>

        <div className="relative z-10 max-w-lg space-y-6">
          <div className="inline-flex items-center gap-2 rounded-full border border-propnexa-400/30 bg-propnexa-500/10 px-3 py-1 text-xs font-medium text-propnexa-200">
            <Building2 className="h-3.5 w-3.5" />
            PropNexa Realty · Agency Command Center
          </div>
          <h1 className="font-display text-4xl font-bold leading-tight tracking-tight">
            Private Agency Operations, CRM &amp; Listing Approvals
          </h1>
          <p className="text-sm leading-relaxed text-slate-300">
            Manage all property inventory, review owner Sell &amp; Rent submissions, handle
            site visit booking requests, and track buyer CRM intelligence in one secure hub.
          </p>

          <div className="grid grid-cols-1 gap-3 pt-2">
            {[
              {
                title: 'Authorized Agency Accounts Only',
                desc: 'Backend RBAC rejects non-agency User accounts from signing into the Admin Portal.',
              },
              {
                title: 'End-to-End Customer Activity Sync',
                desc: 'Every user enquiry, booking request, and property submission flows into your CRM.',
              },
            ].map((item) => (
              <div
                key={item.title}
                className="flex items-start gap-3 rounded-xl border border-white/10 bg-white/5 p-3.5 backdrop-blur-sm"
              >
                <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-propnexa-400" />
                <div>
                  <p className="text-xs font-semibold text-white">{item.title}</p>
                  <p className="mt-0.5 text-xs text-slate-400">{item.desc}</p>
                </div>
              </div>
            ))}
          </div>
        </div>

        <p className="relative z-10 text-xs text-slate-400">
          © {new Date().getFullYear()} PropNexa Realty · Restricted Agency Administration
        </p>
      </div>

      {/* Right Admin Sign-In Form */}
      <div className="flex flex-1 flex-col justify-center bg-slate-50 px-6 py-10 sm:px-12 lg:px-16 text-slate-900">
        <div className="mx-auto w-full max-w-md">
          <div className="mb-8 flex items-center justify-between lg:hidden">
            <Link to="/"><PropNexaLogo size="md" /></Link>
            <Link to="/login" className="text-xs font-semibold text-propnexa-700">
              User Login
            </Link>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-8 shadow-elevated">
            <div className="mb-5 inline-flex items-center gap-2 rounded-full border border-slate-200 bg-slate-100 px-3 py-1 text-[11px] font-bold text-slate-700">
              <ShieldAlert className="h-3.5 w-3.5 text-propnexa-700" />
              AGENCY ADMIN AUTHENTICATION
            </div>

            <div className="mb-6">
              <h2 className="font-display text-2xl font-bold text-slate-900">
                Admin Portal Sign In
              </h2>
              <p className="mt-1 text-xs text-slate-500">
                Authorized PropNexa agency administrators and staff only. Public signup is disabled for Admin accounts.
              </p>
            </div>

            {sessionNotice && (
              <div className="mb-5 flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50 px-3.5 py-3 text-xs text-amber-900">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
                <span>{sessionNotice}</span>
              </div>
            )}

            {error && (
              <div className="mb-5 flex items-start gap-2.5 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-3 text-xs text-rose-800">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
                <span>{error}</span>
              </div>
            )}

            <form onSubmit={(e) => void handleSubmit(e)} noValidate className="space-y-4">
              <div>
                <label
                  htmlFor="admin-email"
                  className="mb-1.5 block text-xs font-semibold text-slate-700"
                >
                  Agency Admin Email
                </label>
                <div className="relative">
                  <Mail className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                  <input
                    id="admin-email"
                    type="email"
                    autoComplete="email"
                    value={email}
                    onChange={(e) => {
                      setEmail(e.target.value);
                      setFieldErrors((f) => ({ ...f, email: undefined }));
                      clearError();
                    }}
                    placeholder="admin@propnexa.ai"
                    className="w-full rounded-xl border border-slate-200 bg-slate-50/70 py-2.5 pl-10 pr-3.5 text-sm text-slate-900 placeholder-slate-400 focus:border-propnexa-600 focus:bg-white focus:outline-none"
                  />
                </div>
                {fieldErrors.email && (
                  <p className="mt-1 text-xs text-rose-600">{fieldErrors.email}</p>
                )}
              </div>

              <div>
                <label
                  htmlFor="admin-password"
                  className="mb-1.5 block text-xs font-semibold text-slate-700"
                >
                  Password
                </label>
                <div className="relative">
                  <Lock className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                  <input
                    id="admin-password"
                    type={showPw ? 'text' : 'password'}
                    autoComplete="current-password"
                    value={password}
                    onChange={(e) => {
                      setPassword(e.target.value);
                      setFieldErrors((f) => ({ ...f, password: undefined }));
                      clearError();
                    }}
                    placeholder="Enter your admin password"
                    className="w-full rounded-xl border border-slate-200 bg-slate-50/70 py-2.5 pl-10 pr-10 text-sm text-slate-900 placeholder-slate-400 focus:border-propnexa-600 focus:bg-white focus:outline-none"
                  />
                  <button
                    type="button"
                    aria-label={showPw ? 'Hide password' : 'Show password'}
                    onClick={() => setShowPw((v) => !v)}
                    className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-700"
                  >
                    {showPw ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                </div>
                {fieldErrors.password && (
                  <p className="mt-1 text-xs text-rose-600">{fieldErrors.password}</p>
                )}
              </div>

              <button
                type="submit"
                disabled={loading}
                className="mt-2 inline-flex w-full items-center justify-center gap-2 rounded-xl bg-slate-950 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-slate-800 disabled:opacity-60"
              >
                {loading ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    Verifying Admin Access...
                  </>
                ) : (
                  <>
                    Sign In to Admin Portal
                    <ArrowRight className="h-4 w-4" />
                  </>
                )}
              </button>
            </form>

            <div className="mt-6 border-t border-slate-100 pt-5 flex items-center justify-between text-xs text-slate-500">
              <Link to="/login" className="font-semibold text-propnexa-600 hover:text-propnexa-700">
                ← Buyer / User Login
              </Link>
              <Link to="/" className="font-medium text-slate-500 hover:text-slate-800">
                Public Homepage
              </Link>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
