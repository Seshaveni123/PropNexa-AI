import React, { useState } from 'react';
import { Link, NavLink, useNavigate } from 'react-router-dom';
import {
  Bot,
  LayoutDashboard,
  LogIn,
  LogOut,
  Mail,
  Menu,
  Phone,
  PlusCircle,
  UserPlus,
  X,
} from 'lucide-react';
import { PropNexaLogo } from './PropNexaLogo';
import { useAuth } from '../contexts/AuthContext';
import type { PublicAgencyContact } from '../types';

interface PublicLayoutProps {
  children: React.ReactNode;
  agency?: PublicAgencyContact | null;
}

const PUBLIC_NAV = [
  { label: 'Home', to: '/' },
  { label: 'Buy', to: '/buy' },
  { label: 'Rent', to: '/rent' },
  { label: 'Commercial', to: '/commercial' },
  { label: 'Plots & Land', to: '/plots' },
  { label: 'New Projects', to: '/new-projects' },
  { label: 'Sell / Post Property', to: '/post-property' },
  { label: 'AI Assistant', to: '/ai-discovery' },
];

export const PublicLayout: React.FC<PublicLayoutProps> = ({ children, agency }) => {
  const { user, isAuthenticated, logout } = useAuth();
  const navigate = useNavigate();
  const [mobileOpen, setMobileOpen] = useState(false);

  const dashboardRoute =
    user?.role === 'buyer' ? '/user/overview' : '/admin/overview';
  const dashboardLabel =
    user?.role === 'buyer' ? 'User Dashboard' : 'Admin Portal';

  return (
    <div className="min-h-screen flex flex-col bg-slate-50 text-slate-900">
      {/* Top Header */}
      <header className="sticky top-0 z-40 border-b border-slate-200/80 bg-white/95 backdrop-blur-md">
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-4 py-3 sm:px-6 lg:px-8">
          <Link to="/" className="shrink-0" aria-label="PropNexa Home">
            <PropNexaLogo size="md" />
          </Link>

          {/* Desktop Navigation */}
          <nav className="hidden xl:flex items-center gap-1">
            {PUBLIC_NAV.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to === '/'}
                className={({ isActive }) =>
                  `rounded-lg px-2.5 py-1.5 text-xs font-semibold transition-colors whitespace-nowrap ${
                    isActive
                      ? 'bg-propnexa-50 text-propnexa-700'
                      : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
                  }`
                }
              >
                {item.to === '/ai-discovery' ? (
                  <span className="inline-flex items-center gap-1">
                    <Bot className="h-3.5 w-3.5 text-propnexa-600" />
                    {item.label}
                  </span>
                ) : item.to === '/post-property' ? (
                  <span className="inline-flex items-center gap-1 text-amber-700">
                    <PlusCircle className="h-3.5 w-3.5" />
                    {item.label}
                  </span>
                ) : (
                  item.label
                )}
              </NavLink>
            ))}
          </nav>

          {/* Auth / Portal Actions */}
          <div className="hidden md:flex items-center gap-2 shrink-0">
            {isAuthenticated && user ? (
              <>
                <Link
                  to={dashboardRoute}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-propnexa-600 px-3.5 py-2 text-xs font-semibold text-white shadow-xs hover:bg-propnexa-700 transition"
                >
                  <LayoutDashboard className="h-3.5 w-3.5" />
                  {dashboardLabel}
                </Link>
                <button
                  type="button"
                  onClick={() => {
                    logout();
                    navigate('/');
                  }}
                  className="inline-flex items-center gap-1 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-100"
                >
                  <LogOut className="h-3.5 w-3.5" />
                  Logout
                </button>
              </>
            ) : (
              <>
                <Link
                  to="/login"
                  className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 transition"
                >
                  <LogIn className="h-3.5 w-3.5" />
                  User Login
                </Link>
                <Link
                  to="/admin/login"
                  className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-slate-900 px-3 py-2 text-xs font-semibold text-white hover:bg-slate-800 transition"
                >
                  Admin Login
                </Link>
                <Link
                  to="/signup"
                  className="inline-flex items-center gap-1.5 rounded-xl bg-propnexa-600 px-3 py-2 text-xs font-semibold text-white shadow-xs hover:bg-propnexa-700 transition"
                >
                  <UserPlus className="h-3.5 w-3.5" />
                  Sign Up
                </Link>
              </>
            )}
          </div>

          {/* Mobile Drawer Trigger */}
          <button
            type="button"
            onClick={() => setMobileOpen((o) => !o)}
            className="xl:hidden rounded-lg p-2 text-slate-700 hover:bg-slate-100"
            aria-label="Toggle Menu"
          >
            {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>

        {/* Mobile Drawer */}
        {mobileOpen && (
          <div className="xl:hidden border-t border-slate-200 bg-white px-4 py-4 space-y-2">
            <div className="grid grid-cols-2 gap-1.5">
              {PUBLIC_NAV.map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  onClick={() => setMobileOpen(false)}
                  className={({ isActive }) =>
                    `rounded-lg px-3 py-2 text-xs font-semibold ${
                      isActive ? 'bg-propnexa-50 text-propnexa-700' : 'text-slate-700 hover:bg-slate-50'
                    }`
                  }
                >
                  {item.label}
                </NavLink>
              ))}
            </div>
            <div className="flex items-center gap-2 border-t border-slate-100 pt-3">
              {isAuthenticated && user ? (
                <>
                  <Link
                    to={dashboardRoute}
                    onClick={() => setMobileOpen(false)}
                    className="flex-1 text-center rounded-xl bg-propnexa-600 px-3 py-2 text-xs font-semibold text-white"
                  >
                    {dashboardLabel}
                  </Link>
                  <button
                    type="button"
                    onClick={() => {
                      logout();
                      setMobileOpen(false);
                      navigate('/');
                    }}
                    className="rounded-xl border border-slate-200 px-3 py-2 text-xs font-semibold text-slate-700"
                  >
                    Logout
                  </button>
                </>
              ) : (
                <>
                  <Link
                    to="/login"
                    onClick={() => setMobileOpen(false)}
                    className="flex-1 text-center rounded-xl border border-slate-200 px-3 py-2 text-xs font-semibold text-slate-700"
                  >
                    Login
                  </Link>
                  <Link
                    to="/signup"
                    onClick={() => setMobileOpen(false)}
                    className="flex-1 text-center rounded-xl bg-propnexa-600 px-3 py-2 text-xs font-semibold text-white"
                  >
                    Sign Up
                  </Link>
                </>
              )}
            </div>
          </div>
        )}
      </header>

      {/* Main Content */}
      <main className="flex-1">{children}</main>

      {/* Public Marketplace Footer */}
      <footer className="bg-slate-950 text-slate-300 border-t border-slate-800">
        <div className="mx-auto max-w-7xl px-4 py-12 sm:px-6 lg:px-8">
          <div className="grid grid-cols-1 gap-8 sm:grid-cols-2 lg:grid-cols-4">
            <div className="space-y-3">
              <PropNexaLogo size="md" light />
              <p className="text-xs leading-relaxed text-slate-400">
                {agency?.agency_name || 'PropNexa Realty'} — AI-powered property discovery, verified listings, and personalized advisory for buying, renting, and investing across India.
              </p>
              {agency?.phone && (
                <p className="flex items-center gap-2 text-xs text-slate-300">
                  <Phone className="h-3.5 w-3.5 text-propnexa-400" />
                  {agency.phone}
                </p>
              )}
              {agency?.email && (
                <p className="flex items-center gap-2 text-xs text-slate-300">
                  <Mail className="h-3.5 w-3.5 text-propnexa-400" />
                  {agency.email}
                </p>
              )}
            </div>

            <div>
              <h4 className="text-xs font-bold uppercase tracking-wider text-white mb-3">
                Explore Marketplace
              </h4>
              <ul className="space-y-2 text-xs">
                <li><Link to="/buy" className="hover:text-white">Buy Properties</Link></li>
                <li><Link to="/rent" className="hover:text-white">Rent Properties</Link></li>
                <li><Link to="/commercial" className="hover:text-white">Commercial Properties</Link></li>
                <li><Link to="/plots" className="hover:text-white">Plots & Land</Link></li>
                <li><Link to="/new-projects" className="hover:text-white">New Projects</Link></li>
              </ul>
            </div>

            <div>
              <h4 className="text-xs font-bold uppercase tracking-wider text-white mb-3">
                Services & AI
              </h4>
              <ul className="space-y-2 text-xs">
                <li><Link to="/post-property" className="hover:text-white">Post Property (Sell / Rent)</Link></li>
                <li><Link to="/ai-discovery" className="hover:text-white">AI Property Assistant</Link></li>
                <li><Link to="/ai-discovery?mode=voice" className="hover:text-white">AI Voice Agent</Link></li>
                <li><Link to="/login" className="hover:text-white">Buyer & Admin Login</Link></li>
                <li><Link to="/signup" className="hover:text-white">Create Buyer Account</Link></li>
              </ul>
            </div>

            <div>
              <h4 className="text-xs font-bold uppercase tracking-wider text-white mb-3">
                Company & Trust
              </h4>
              <ul className="space-y-2 text-xs">
                <li><a href="#how-propnexa-works" className="hover:text-white">About PropNexa</a></li>
                <li><a href="#contact-agency" className="hover:text-white">Contact Us</a></li>
                <li><span className="text-slate-400">Privacy Policy — Buyer data encrypted & strictly private</span></li>
                <li><span className="text-slate-400">Terms & Conditions — All owner submissions reviewed prior to publication</span></li>
              </ul>
            </div>
          </div>

          <div className="mt-10 border-t border-slate-800 pt-6 flex flex-col sm:flex-row items-center justify-between gap-2 text-[11px] text-slate-500">
            <span>© {new Date().getFullYear()} {agency?.agency_name || 'PropNexa Realty'}. All rights reserved.</span>
            <span>Real-time database inventory · Demo listings explicitly labelled when present.</span>
          </div>
        </div>
      </footer>
    </div>
  );
};
