import React, { useEffect, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import {
  AlertCircle,
  ArrowRight,
  Building2,
  CheckCircle2,
  Clock,
  Eye,
  EyeOff,
  KeyRound,
  Loader2,
  Lock,
  Mail,
  ShieldCheck,
  User,
} from 'lucide-react';
import { PropNexaLogo } from '../components/PropNexaLogo';
import { useAuth } from '../contexts/AuthContext';
import { apiClient } from '../services/api';

export const LoginPage: React.FC = () => {
  const navigate = useNavigate();
  const location = useLocation();
  const { login, loading, error, clearError, sessionNotice, clearSessionNotice } = useAuth();

  const signupSuccessMessage =
    (location.state as { successMessage?: string } | null)?.successMessage || null;
  const [successNotice, setSuccessNotice] = useState<string | null>(signupSuccessMessage);

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPw, setShowPw] = useState(false);
  const [fieldErrors, setFieldErrors] = useState<{ email?: string; password?: string }>({});

  // Forgot password toggle for User accounts
  const [showForgot, setShowForgot] = useState(false);
  const [forgotEmail, setForgotEmail] = useState('');
  const [forgotStatus, setForgotStatus] = useState<string | null>(null);
  const [forgotLoading, setForgotLoading] = useState(false);

  useEffect(() => {
    document.title = 'User Login | PropNexa';
    return () => {
      clearError();
    };
  }, [clearError]);

  const validate = () => {
    const errs: { email?: string; password?: string } = {};
    if (!email.trim()) errs.email = 'Email address is required.';
    else if (!/\S+@\S+\.\S+/.test(email)) errs.email = 'Enter a valid email address.';
    if (!password) errs.password = 'Password is required.';
    setFieldErrors(errs);
    return Object.keys(errs).length === 0;
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    clearError();
    clearSessionNotice();
    setSuccessNotice(null);
    if (!validate()) return;
    try {
      await login(email.trim(), password, 'user');
      const from = (location.state as { from?: string } | null)?.from;
      if (from && (from.startsWith('/user') || from.startsWith('/properties/') || from.startsWith('/post-property'))) {
        navigate(from, { replace: true });
      } else {
        navigate('/user/overview', { replace: true });
      }
    } catch {
      // Error surfaced via AuthContext
    }
  };

  const handleForgotSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!forgotEmail.trim()) return;
    setForgotLoading(true);
    setForgotStatus(null);
    try {
      const res = await apiClient.forgotPassword(forgotEmail.trim());
      setForgotStatus(res.message);
    } catch (err) {
      setForgotStatus(err instanceof Error ? err.message : 'Unable to request password recovery.');
    } finally {
      setForgotLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col lg:flex-row">
      {/* Left showcase */}
      <div className="hidden lg:flex lg:w-[46%] bg-gradient-to-br from-slate-950 via-slate-900 to-propnexa-950 relative overflow-hidden flex-col justify-between p-12 text-white">
        <div className="pointer-events-none absolute inset-0">
          <div className="absolute -top-24 -right-24 h-96 w-96 rounded-full bg-propnexa-500/20 blur-3xl" />
          <div className="absolute -bottom-24 -left-16 h-80 w-80 rounded-full bg-amber-500/10 blur-3xl" />
        </div>

        <div className="relative z-10 flex items-center justify-between">
          <Link to="/" className="hover:opacity-90 transition">
            <PropNexaLogo size="lg" light />
          </Link>
          <Link
            to="/"
            className="rounded-full border border-white/15 bg-white/10 px-3.5 py-1.5 text-xs font-medium tracking-wide text-propnexa-100 hover:bg-white/15 transition"
          >
            Back to Marketplace
          </Link>
        </div>

        <div className="relative z-10 max-w-lg space-y-6">
          <div className="inline-flex items-center gap-2 rounded-full border border-propnexa-400/30 bg-propnexa-500/10 px-3 py-1 text-xs font-medium text-propnexa-200">
            <User className="h-3.5 w-3.5" />
            User Portal · Buyers, Renters &amp; Property Owners
          </div>
          <h1 className="font-display text-4xl font-bold leading-tight tracking-tight">
            One Place to Discover, Book Visits &amp; List Your Property.
          </h1>
          <p className="text-sm leading-relaxed text-slate-300">
            Sign in to explore all 158+ verified &amp; sample listings, save homes, track site visit bookings, message our advisors, or submit properties for Sale or Rent.
          </p>

          <div className="grid grid-cols-1 gap-3 pt-2">
            {[
              {
                title: 'Customer & Property Owner Portal',
                desc: 'Dedicated dashboard for saved homes, enquiries, site visit tracking, and Sell/Rent listings.',
              },
              {
                title: 'Separate Agency Admin Portal',
                desc: 'Agency staff and administrators sign in separately via /admin/login.',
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
          © {new Date().getFullYear()} PropNexa · Public Real Estate Marketplace
        </p>
      </div>

      {/* Right login card with two clear portal choices */}
      <div className="flex flex-1 flex-col justify-center px-6 py-10 sm:px-12 lg:px-16">
        <div className="mx-auto w-full max-w-md space-y-5">
          <div className="flex items-center justify-between lg:hidden">
            <PropNexaLogo size="md" />
            <Link to="/" className="text-xs font-medium text-slate-500 hover:text-slate-800">
              Back to home
            </Link>
          </div>

          {/* Two Clearly Separated Login Options */}
          <div className="grid grid-cols-2 gap-2.5 rounded-2xl border border-slate-200 bg-white p-1.5 shadow-xs">
            <div className="flex items-center justify-center gap-2 rounded-xl bg-propnexa-600 px-3 py-2.5 text-xs font-bold text-white shadow-xs">
              <User className="h-4 w-4" />
              User Login
            </div>
            <Link
              to="/admin/login"
              className="flex items-center justify-center gap-2 rounded-xl px-3 py-2.5 text-xs font-bold text-slate-700 hover:bg-slate-100 transition"
            >
              <Building2 className="h-4 w-4 text-slate-500" />
              Admin Login
            </Link>
          </div>

          <div className="rounded-2xl border border-slate-200/90 bg-white p-8 shadow-elevated">
            <div className="mb-6">
              <h2 className="font-display text-2xl font-bold text-slate-900">
                User Portal Sign In
              </h2>
              <p className="mt-1 text-xs text-slate-500">
                For home buyers, customers, and property owners. Agency Admins use{' '}
                <Link to="/admin/login" className="font-semibold text-slate-800 underline">
                  Admin Login
                </Link>
                .
              </p>
            </div>

            {successNotice && (
              <div className="mb-5 flex items-start gap-2.5 rounded-xl border border-emerald-200 bg-emerald-50 px-3.5 py-3 text-xs font-medium text-emerald-800">
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />
                <span>{successNotice}</span>
              </div>
            )}

            {sessionNotice && (
              <div className="mb-5 flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50 px-3.5 py-3 text-xs text-amber-900">
                <Clock className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
                <span>{sessionNotice}</span>
              </div>
            )}

            {error && (
              <div className="mb-5 flex items-start gap-2.5 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-3 text-xs text-rose-800">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
                <span>{error}</span>
              </div>
            )}

            {!showForgot ? (
              <form onSubmit={(e) => void handleSubmit(e)} noValidate className="space-y-4">
                <div>
                  <label
                    htmlFor="login-email"
                    className="mb-1.5 block text-xs font-semibold text-slate-700"
                  >
                    Email Address
                  </label>
                  <div className="relative">
                    <Mail className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                    <input
                      id="login-email"
                      type="email"
                      autoComplete="email"
                      value={email}
                      onChange={(e) => {
                        setEmail(e.target.value);
                        setFieldErrors((f) => ({ ...f, email: undefined }));
                        clearError();
                      }}
                      placeholder="you@example.com"
                      className={`w-full rounded-xl border bg-slate-50/70 py-2.5 pl-10 pr-3.5 text-sm text-slate-900 placeholder-slate-400 transition focus:bg-white focus:outline-none focus:ring-2 ${
                        fieldErrors.email
                          ? 'border-rose-400 focus:ring-rose-500/20'
                          : 'border-slate-200 focus:border-propnexa-600 focus:ring-propnexa-500/20'
                      }`}
                    />
                  </div>
                  {fieldErrors.email && (
                    <p className="mt-1 text-xs text-rose-600">{fieldErrors.email}</p>
                  )}
                </div>

                <div>
                  <div className="mb-1.5 flex items-center justify-between">
                    <label
                      htmlFor="login-password"
                      className="block text-xs font-semibold text-slate-700"
                    >
                      Password
                    </label>
                    <button
                      type="button"
                      onClick={() => {
                        setShowForgot(true);
                        setForgotEmail(email);
                        setForgotStatus(null);
                      }}
                      className="text-[11px] font-semibold text-propnexa-600 hover:text-propnexa-700"
                    >
                      Forgot password?
                    </button>
                  </div>
                  <div className="relative">
                    <Lock className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                    <input
                      id="login-password"
                      type={showPw ? 'text' : 'password'}
                      autoComplete="current-password"
                      value={password}
                      onChange={(e) => {
                        setPassword(e.target.value);
                        setFieldErrors((f) => ({ ...f, password: undefined }));
                        clearError();
                      }}
                      placeholder="Enter your password"
                      className={`w-full rounded-xl border bg-slate-50/70 py-2.5 pl-10 pr-10 text-sm text-slate-900 placeholder-slate-400 transition focus:bg-white focus:outline-none focus:ring-2 ${
                        fieldErrors.password
                          ? 'border-rose-400 focus:ring-rose-500/20'
                          : 'border-slate-200 focus:border-propnexa-600 focus:ring-propnexa-500/20'
                      }`}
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
                  className="mt-2 inline-flex w-full items-center justify-center gap-2 rounded-xl bg-propnexa-600 px-4 py-2.5 text-sm font-semibold text-white shadow-glow-sm transition hover:bg-propnexa-700 disabled:cursor-not-allowed disabled:opacity-60"
                >
                  {loading ? (
                    <>
                      <Loader2 className="h-4 w-4 animate-spin" />
                      Signing in...
                    </>
                  ) : (
                    <>
                      Sign In to User Portal
                      <ArrowRight className="h-4 w-4" />
                    </>
                  )}
                </button>
              </form>
            ) : (
              <form onSubmit={(e) => void handleForgotSubmit(e)} className="space-y-4">
                <div className="flex items-center gap-2 text-xs font-bold text-slate-800">
                  <KeyRound className="h-4 w-4 text-propnexa-600" />
                  Recover User Account Password
                </div>
                <input
                  type="email"
                  required
                  value={forgotEmail}
                  onChange={(e) => setForgotEmail(e.target.value)}
                  placeholder="Enter your registered email address"
                  className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-xs"
                />
                {forgotStatus && (
                  <p className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs text-slate-700">
                    {forgotStatus}
                  </p>
                )}
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => setShowForgot(false)}
                    className="rounded-xl border border-slate-200 px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                  >
                    Back to Sign In
                  </button>
                  <button
                    type="submit"
                    disabled={forgotLoading}
                    className="flex-1 rounded-xl bg-propnexa-600 px-4 py-2 text-xs font-semibold text-white hover:bg-propnexa-700 disabled:opacity-50"
                  >
                    {forgotLoading ? 'Checking...' : 'Request Recovery'}
                  </button>
                </div>
              </form>
            )}

            <div className="mt-6 border-t border-slate-100 pt-5 space-y-2 text-center text-xs text-slate-500">
              <div>
                New customer or property owner?{' '}
                <Link
                  to="/signup"
                  className="font-semibold text-propnexa-600 hover:text-propnexa-700"
                >
                  Create a User account
                </Link>
              </div>
              <div>
                <Link to="/" className="font-medium text-slate-500 hover:text-slate-800">
                  Browse properties without signing in →
                </Link>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
