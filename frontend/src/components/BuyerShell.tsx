import React, { useState } from 'react';
import { Link, NavLink, useNavigate } from 'react-router-dom';
import {
  Bot,
  Building2,
  CalendarClock,
  Heart,
  Home,
  KeyRound,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageSquare,
  Mic,
  PlusCircle,
  Settings,
  Tag,
  User,
  X,
} from 'lucide-react';
import { PropNexaLogo } from './PropNexaLogo';
import { useAuth } from '../contexts/AuthContext';

const BUYER_NAV = [
  { label: 'Overview', to: '/user/overview', icon: LayoutDashboard },
  { label: 'All Properties', to: '/user/properties', icon: Building2 },
  { label: 'Saved Properties', to: '/user/saved', icon: Heart },
  { label: 'My Enquiries', to: '/user/enquiries', icon: MessageSquare },
  { label: 'My Bookings', to: '/user/bookings', icon: CalendarClock },
  { label: 'Sell My Property', to: '/user/sell', icon: Tag },
  { label: 'Rent My Property', to: '/user/rent', icon: KeyRound },
  { label: 'My Submissions', to: '/user/submissions', icon: PlusCircle },
  { label: 'AI Assistant', to: '/user/ai-assistant', icon: Bot },
  { label: 'AI Voice Agent', to: '/user/voice-agent', icon: Mic },
  { label: 'My Profile', to: '/user/profile', icon: User },
  { label: 'Settings', to: '/user/settings', icon: Settings },
];

export const BuyerShell: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [mobileOpen, setMobileOpen] = useState(false);

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col lg:flex-row">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:flex lg:w-64 lg:flex-col lg:border-r lg:border-slate-200 lg:bg-white">
        <div className="flex items-center justify-between px-5 py-4 border-b border-slate-100">
          <Link to="/">
            <PropNexaLogo size="sm" />
          </Link>
          <span className="rounded-full bg-propnexa-50 px-2 py-0.5 text-[10px] font-bold text-propnexa-700">
            User Portal
          </span>
        </div>

        <nav className="flex-1 space-y-1 p-3 overflow-y-auto">
          {BUYER_NAV.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                className={({ isActive }) =>
                  `flex items-center gap-2.5 rounded-xl px-3 py-2.5 text-xs font-semibold transition ${
                    isActive
                      ? 'bg-propnexa-600 text-white shadow-xs'
                      : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
                  }`
                }
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span>{item.label}</span>
              </NavLink>
            );
          })}
        </nav>

        <div className="border-t border-slate-100 p-3 space-y-2">
          <Link
            to="/properties"
            className="flex items-center gap-2 rounded-xl border border-slate-200 px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            <Home className="h-4 w-4 text-propnexa-600" />
            Public Marketplace
          </Link>
          <button
            type="button"
            onClick={() => {
              logout();
              navigate('/', { replace: true });
            }}
            className="w-full flex items-center gap-2 rounded-xl px-3 py-2 text-xs font-semibold text-rose-600 hover:bg-rose-50"
          >
            <LogOut className="h-4 w-4" />
            Logout
          </button>
        </div>
      </aside>

      {/* Main Container */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="flex items-center justify-between border-b border-slate-200 bg-white px-4 py-3 lg:px-8">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileOpen(!mobileOpen)}
              className="lg:hidden rounded-lg p-1.5 text-slate-700 hover:bg-slate-100"
            >
              {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
            </button>
            <div>
              <p className="text-xs font-bold text-slate-900">
                Welcome, {user?.name || 'User'}
              </p>
              <p className="text-[11px] text-slate-500">{user?.email}</p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <Link
              to="/user/rent"
              className="hidden sm:inline-flex rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              Rent Property
            </Link>
            <Link
              to="/user/sell"
              className="rounded-xl bg-slate-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-slate-800"
            >
              Sell Property
            </Link>
          </div>
        </header>

        {mobileOpen && (
          <div className="lg:hidden border-b border-slate-200 bg-white p-3 grid grid-cols-2 gap-1.5">
            {BUYER_NAV.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                onClick={() => setMobileOpen(false)}
                className={({ isActive }) =>
                  `rounded-lg px-3 py-2 text-xs font-semibold ${
                    isActive ? 'bg-propnexa-600 text-white' : 'text-slate-700 hover:bg-slate-100'
                  }`
                }
              >
                {item.label}
              </NavLink>
            ))}
          </div>
        )}

        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-6xl w-full mx-auto">
          {children}
        </main>
      </div>
    </div>
  );
};
