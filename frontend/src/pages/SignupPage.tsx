import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  Eye,
  EyeOff,
  Loader2,
  Lock,
  Mail,
  User,
} from 'lucide-react';
import { PropNexaLogo } from '../components/PropNexaLogo';
import { useAuth, type SignupData } from '../contexts/AuthContext';

export const SignupPage: React.FC = () => {
  const navigate = useNavigate();
  const { signup, loading, error, clearError } = useAuth();

  const [form, setForm] = useState<
    Omit<SignupData, 'company'> & { confirmPassword: string; acceptTerms: boolean }
  >({
    name: '',
    email: '',
    password: '',
    confirmPassword: '',
    acceptTerms: false,
  });
  const [showPw, setShowPw] = useState(false);
  const [showConfirmPw, setShowConfirmPw] = useState(false);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<
    Partial<Record<keyof typeof form, string>>
  >({});

  useEffect(() => {
    return () => {
      clearError();
    };
  }, [clearError]);

  const set = (key: keyof typeof form, value: string | boolean) => {
    setForm((f) => ({ ...f, [key]: value }));
    clearError();
    setFieldErrors((e) => ({ ...e, [key]: undefined }));
  };

  const validate = () => {
    const errs: Partial<Record<keyof typeof form, string>> = {};
    if (form.name.trim().length < 2) errs.name = 'Full name must be at least 2 characters.';
    if (!form.email.trim()) errs.email = 'Email address is required.';
    else if (!/\S+@\S+\.\S+/.test(form.email)) errs.email = 'Enter a valid email address.';
    if (!form.password) errs.password = 'Password is required.';
    else if (form.password.length < 8)
      errs.password = 'Password must be at least 8 characters.';
    if (!form.confirmPassword) errs.confirmPassword = 'Please confirm your password.';
    else if (form.password !== form.confirmPassword)
      errs.confirmPassword = 'Passwords do not match.';
    if (!form.acceptTerms) errs.acceptTerms = 'You must accept the PropNexa Terms.';
    setFieldErrors(errs);
    return Object.keys(errs).length === 0;
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    clearError();
    if (!validate()) return;
    try {
      const msg = await signup({
        name: form.name.trim(),
        email: form.email.trim(),
        password: form.password,
      });
      setSuccessMsg(msg);
      navigate('/login', {
        replace: true,
        state: { successMessage: msg },
      });
    } catch {
      // Error surfaced via AuthContext; keep user on signup page
    }
  };

  const passwordStrength = (() => {
    if (!form.password) return 0;
    let s = 0;
    if (form.password.length >= 8) s++;
    if (/[A-Z]/.test(form.password)) s++;
    if (/[0-9]/.test(form.password)) s++;
    if (/[^A-Za-z0-9]/.test(form.password)) s++;
    return s;
  })();

  const strengthLabel = ['', 'Weak', 'Fair', 'Good', 'Strong'][passwordStrength];
  const strengthColor = [
    '',
    'bg-rose-500',
    'bg-amber-500',
    'bg-sky-500',
    'bg-emerald-500',
  ][passwordStrength];

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col lg:flex-row">
      {/* Left panel */}
      <div className="hidden lg:flex lg:w-[44%] bg-gradient-to-br from-slate-950 via-slate-900 to-propnexa-950 relative overflow-hidden flex-col justify-between p-12 text-white">
        <div className="pointer-events-none absolute inset-0">
          <div className="absolute top-16 right-8 h-80 w-80 rounded-full bg-propnexa-500/20 blur-3xl" />
          <div className="absolute bottom-12 left-8 h-64 w-64 rounded-full bg-amber-500/10 blur-3xl" />
        </div>
        <div className="relative z-10 flex items-center justify-between">
          <Link to="/" className="hover:opacity-90 transition">
            <PropNexaLogo size="lg" light />
          </Link>
          <Link
            to="/"
            className="rounded-full border border-white/15 bg-white/10 px-3.5 py-1.5 text-xs font-medium text-propnexa-100 hover:bg-white/15 transition"
          >
            Back to Marketplace
          </Link>
        </div>
        <div className="relative z-10 max-w-md space-y-5">
          <h1 className="font-display text-3xl font-bold leading-tight">
            Your Personalized Home Search &amp; Visit Tracker
          </h1>
          <p className="text-sm leading-relaxed text-slate-300">
            Create your free PropNexa Buyer account to shortlist homes, save searches,
            schedule verified site visits, and chat with our AI property advisor.
          </p>
          <div className="space-y-3 pt-2 text-xs text-slate-300">
            <div className="flex items-center gap-2.5">
              <CheckCircle2 className="h-4 w-4 text-propnexa-400" />
              <span>Save favourite properties &amp; custom search filters</span>
            </div>
            <div className="flex items-center gap-2.5">
              <CheckCircle2 className="h-4 w-4 text-propnexa-400" />
              <span>Track property enquiries, site visits &amp; owner listings</span>
            </div>
            <div className="flex items-center gap-2.5">
              <CheckCircle2 className="h-4 w-4 text-propnexa-400" />
              <span>AI Assistant &amp; Voice Agent matched to verified homes</span>
            </div>
          </div>
        </div>
        <p className="relative z-10 text-xs text-slate-400">
          © {new Date().getFullYear()} PropNexa · Public Buyer Marketplace
        </p>
      </div>

      {/* Right signup card */}
      <div className="flex flex-1 items-center justify-center px-6 py-10 sm:px-12">
        <div className="w-full max-w-md">
          <div className="mb-6 flex items-center justify-between lg:hidden">
            <Link to="/"><PropNexaLogo size="md" /></Link>
            <Link to="/login" className="text-xs font-semibold text-propnexa-600">
              Sign in
            </Link>
          </div>

          <div className="rounded-2xl border border-slate-200/90 bg-white p-8 shadow-elevated">
            <h2 className="font-display text-2xl font-bold text-slate-900">
              Create User Account
            </h2>
            <p className="mt-1 text-sm text-slate-500">
              For buyers, customers, and property owners — you&apos;ll sign in right after creating your account.
            </p>

            {successMsg && (
              <div className="mt-5 flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-xs font-medium text-emerald-800">
                <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600" />
                <span>{successMsg}</span>
              </div>
            )}

            {error && (
              <div className="mt-5 flex items-start gap-2.5 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-3 text-xs text-rose-800">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
                <span>{error}</span>
              </div>
            )}

            <form
              onSubmit={(e) => void handleSubmit(e)}
              noValidate
              className="mt-6 space-y-4"
            >
              <div>
                <label
                  htmlFor="signup-name"
                  className="mb-1.5 block text-xs font-semibold text-slate-700"
                >
                  Full Name
                </label>
                <div className="relative">
                  <User className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                  <input
                    id="signup-name"
                    type="text"
                    value={form.name}
                    onChange={(e) => set('name', e.target.value)}
                    placeholder="Ananya Sharma"
                    className={`w-full rounded-xl border bg-slate-50/70 py-2.5 pl-10 pr-3.5 text-sm text-slate-900 placeholder-slate-400 focus:bg-white focus:outline-none focus:ring-2 ${
                      fieldErrors.name
                        ? 'border-rose-400 focus:ring-rose-500/20'
                        : 'border-slate-200 focus:border-propnexa-600 focus:ring-propnexa-500/20'
                    }`}
                  />
                </div>
                {fieldErrors.name && (
                  <p className="mt-1 text-xs text-rose-600">{fieldErrors.name}</p>
                )}
              </div>

              <div>
                <label
                  htmlFor="signup-email"
                  className="mb-1.5 block text-xs font-semibold text-slate-700"
                >
                  Email Address
                </label>
                <div className="relative">
                  <Mail className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                  <input
                    id="signup-email"
                    type="email"
                    autoComplete="email"
                    value={form.email}
                    onChange={(e) => set('email', e.target.value)}
                    placeholder="ananya@example.com"
                    className={`w-full rounded-xl border bg-slate-50/70 py-2.5 pl-10 pr-3.5 text-sm text-slate-900 placeholder-slate-400 focus:bg-white focus:outline-none focus:ring-2 ${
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
                <label
                  htmlFor="signup-password"
                  className="mb-1.5 block text-xs font-semibold text-slate-700"
                >
                  Password
                </label>
                <div className="relative">
                  <Lock className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                  <input
                    id="signup-password"
                    type={showPw ? 'text' : 'password'}
                    autoComplete="new-password"
                    value={form.password}
                    onChange={(e) => set('password', e.target.value)}
                    placeholder="Minimum 8 characters"
                    className={`w-full rounded-xl border bg-slate-50/70 py-2.5 pl-10 pr-10 text-sm text-slate-900 placeholder-slate-400 focus:bg-white focus:outline-none focus:ring-2 ${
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
                {form.password && (
                  <div className="mt-2 flex items-center gap-2">
                    <div className="flex flex-1 gap-1">
                      {[1, 2, 3, 4].map((step) => (
                        <div
                          key={step}
                          className={`h-1.5 flex-1 rounded-full ${
                            passwordStrength >= step ? strengthColor : 'bg-slate-200'
                          }`}
                        />
                      ))}
                    </div>
                    <span className="text-[11px] font-medium text-slate-500">
                      {strengthLabel}
                    </span>
                  </div>
                )}
                {fieldErrors.password && (
                  <p className="mt-1 text-xs text-rose-600">{fieldErrors.password}</p>
                )}
              </div>

              <div>
                <label
                  htmlFor="signup-confirm"
                  className="mb-1.5 block text-xs font-semibold text-slate-700"
                >
                  Confirm Password
                </label>
                <div className="relative">
                  <Lock className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                  <input
                    id="signup-confirm"
                    type={showConfirmPw ? 'text' : 'password'}
                    autoComplete="new-password"
                    value={form.confirmPassword}
                    onChange={(e) => set('confirmPassword', e.target.value)}
                    placeholder="Re-enter your password"
                    className={`w-full rounded-xl border bg-slate-50/70 py-2.5 pl-10 pr-10 text-sm text-slate-900 placeholder-slate-400 focus:bg-white focus:outline-none focus:ring-2 ${
                      fieldErrors.confirmPassword
                        ? 'border-rose-400 focus:ring-rose-500/20'
                        : 'border-slate-200 focus:border-propnexa-600 focus:ring-propnexa-500/20'
                    }`}
                  />
                  <button
                    type="button"
                    aria-label={showConfirmPw ? 'Hide confirm password' : 'Show confirm password'}
                    onClick={() => setShowConfirmPw((v) => !v)}
                    className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-700"
                  >
                    {showConfirmPw ? (
                      <EyeOff className="h-4 w-4" />
                    ) : (
                      <Eye className="h-4 w-4" />
                    )}
                  </button>
                </div>
                {fieldErrors.confirmPassword && (
                  <p className="mt-1 text-xs text-rose-600">
                    {fieldErrors.confirmPassword}
                  </p>
                )}
              </div>

              <div>
                <label className="flex cursor-pointer items-start gap-2.5 text-xs text-slate-600">
                  <input
                    type="checkbox"
                    checked={form.acceptTerms}
                    onChange={(e) => set('acceptTerms', e.target.checked)}
                    className="mt-0.5 h-4 w-4 rounded border-slate-300 text-propnexa-600 focus:ring-propnexa-500"
                  />
                  <span>
                    I agree to the PropNexa Terms of Use and Privacy Policy.
                  </span>
                </label>
                {fieldErrors.acceptTerms && (
                  <p className="mt-1 text-xs text-rose-600">{fieldErrors.acceptTerms}</p>
                )}
              </div>

              <button
                type="submit"
                disabled={loading}
                className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-propnexa-600 px-4 py-2.5 text-sm font-semibold text-white shadow-glow-sm transition hover:bg-propnexa-700 disabled:cursor-not-allowed disabled:opacity-60"
              >
                {loading ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    Creating user account...
                  </>
                ) : (
                  <>
                    Create User Account
                    <ArrowRight className="h-4 w-4" />
                  </>
                )}
              </button>
            </form>

            <div className="mt-6 border-t border-slate-100 pt-5 space-y-2 text-center text-xs text-slate-500">
              <div>
                Already have an account?{' '}
                <Link
                  to="/login"
                  className="font-semibold text-propnexa-600 hover:text-propnexa-700"
                >
                  User Login
                </Link>
              </div>
              <p className="text-[11px] text-slate-400">
                Public registration creates a User account (Buyers, Customers &amp; Property Owners).
                Agency Admin?{' '}
                <Link to="/admin/login" className="font-semibold text-slate-600 hover:text-slate-900">
                  Sign in at Admin Portal
                </Link>
              </p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
