import React, { useEffect, useRef, useState } from 'react';
import { Link, NavLink, useLocation, useNavigate } from 'react-router-dom';
import {
  BarChart3,
  Bell,
  BookOpen,
  Bot,
  Brain,
  Building2,
  CalendarClock,
  CheckCheck,
  ChevronLeft,
  ChevronRight,
  ClipboardCheck,
  ExternalLink,
  Globe,
  Link2,
  LogOut,
  Mail,
  Menu,
  MessageSquareText,
  RefreshCw,
  Settings,
  Sparkles,
  UserCheck,
  Users,
  Users2,
  X,
  Zap,
  LayoutDashboard,
} from 'lucide-react';
import { PropNexaLogo } from './PropNexaLogo';
import { useAuth, type UserRole } from '../contexts/AuthContext';
import { apiClient } from '../services/api';
import type { NotificationItem, SystemHealth } from '../types';

interface AppShellProps {
  children: React.ReactNode;
  health: SystemHealth;
  checkingHealth: boolean;
  onRefreshHealth: () => void;
}

interface NavItem {
  label: string;
  to: string;
  icon: React.ComponentType<{ className?: string }>;
  group: 'Workspace' | 'Sales & AI' | 'Operations' | 'Administration';
}

const NAV_ITEMS: NavItem[] = [
  { label: 'Overview', to: '/admin/overview', icon: LayoutDashboard, group: 'Workspace' },
  { label: 'Properties', to: '/admin/properties', icon: Building2, group: 'Workspace' },
  { label: 'Property Approvals', to: '/admin/approvals', icon: ClipboardCheck, group: 'Workspace' },
  { label: 'Registered Users', to: '/admin/users', icon: UserCheck, group: 'Workspace' },
  { label: 'Leads', to: '/admin/leads', icon: Users, group: 'Sales & AI' },
  { label: 'Lead Intelligence', to: '/admin/lead-intelligence', icon: Brain, group: 'Sales & AI' },
  { label: 'AI Workspace', to: '/admin/ai-workspace', icon: Bot, group: 'Sales & AI' },
  { label: 'Conversations', to: '/admin/conversations', icon: MessageSquareText, group: 'Sales & AI' },
  { label: 'Communications', to: '/admin/communications', icon: Mail, group: 'Sales & AI' },
  { label: 'Follow-ups', to: '/admin/followups', icon: Zap, group: 'Operations' },
  { label: 'Site Visits & Bookings', to: '/admin/bookings', icon: CalendarClock, group: 'Operations' },
  { label: 'Knowledge Base', to: '/admin/knowledge-base', icon: BookOpen, group: 'Operations' },
  { label: 'Analytics', to: '/admin/analytics', icon: BarChart3, group: 'Administration' },
  { label: 'Integrations', to: '/admin/integrations', icon: Link2, group: 'Administration' },
  { label: 'Team', to: '/admin/team', icon: Users2, group: 'Administration' },
  { label: 'Settings', to: '/admin/settings', icon: Settings, group: 'Administration' },
];

const GROUPS: Array<{ key: NavItem['group']; label: string }> = [
  { key: 'Workspace', label: 'Workspace' },
  { key: 'Sales & AI', label: 'Sales & AI' },
  { key: 'Operations', label: 'Operations' },
  { key: 'Administration', label: 'Administration' },
];

function formatRoleLabel(role?: UserRole): string {
  if (role === 'admin') return 'Admin';
  if (role === 'sales_manager') return 'Sales Manager';
  return 'Sales Rep';
}

export const AppShell: React.FC<AppShellProps> = ({
  children,
  health,
  checkingHealth,
  onRefreshHealth,
}) => {
  const [mobileOpen, setMobileOpen] = useState(false);
  const [collapsed, setCollapsed] = useState(false);
  const [showNotifications, setShowNotifications] = useState(false);
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const notifDropdownRef = useRef<HTMLDivElement>(null);

  const location = useLocation();
  const navigate = useNavigate();
  const { user, logout } = useAuth();

  const loadNotifications = async () => {
    try {
      const res = await apiClient.getNotifications({ limit: 15 });
      setNotifications(res.items);
      setUnreadCount(res.unread_count);
    } catch {
      // Graceful fallback if unauthenticated or offline
    }
  };

  useEffect(() => {
    if (user) {
      void loadNotifications();
      // Periodically refresh notifications
      const interval = setInterval(() => {
        void loadNotifications();
      }, 45000);
      return () => clearInterval(interval);
    }
  }, [user]);

  // Click outside to close notification dropdown
  useEffect(() => {
    function handleClickOutside(event: MouseEvent) {
      if (
        notifDropdownRef.current &&
        !notifDropdownRef.current.contains(event.target as Node)
      ) {
        setShowNotifications(false);
      }
    }
    if (showNotifications) {
      document.addEventListener('mousedown', handleClickOutside);
      return () => document.removeEventListener('mousedown', handleClickOutside);
    }
  }, [showNotifications]);

  const handleNotificationClick = async (notif: NotificationItem) => {
    try {
      if (!notif.is_read) {
        await apiClient.markNotificationRead(notif.id);
        setNotifications((prev) =>
          prev.map((n) => (n.id === notif.id ? { ...n, is_read: true } : n))
        );
        setUnreadCount((prev) => Math.max(0, prev - 1));
      }
      if (notif.link_url) {
        setShowNotifications(false);
        const target =
          notif.link_url.startsWith('/admin') ||
          notif.link_url.startsWith('/user') ||
          notif.link_url.startsWith('/buyer')
            ? notif.link_url
            : `/admin${notif.link_url.startsWith('/') ? notif.link_url : `/${notif.link_url}`}`;
        navigate(target);
      }
    } catch {
      // Ignore click error
    }
  };

  const handleMarkAllRead = async () => {
    try {
      await apiClient.markAllNotificationsRead();
      setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })));
      setUnreadCount(0);
    } catch {
      // Ignore
    }
  };

  const handleScanReminders = async () => {
    try {
      await apiClient.triggerReminderCheck();
      await loadNotifications();
    } catch {
      // Ignore
    }
  };

  const currentNav =
    NAV_ITEMS.find((item) => location.pathname.startsWith(item.to)) || NAV_ITEMS[0];

  const handleLogout = () => {
    logout();
    navigate('/', { replace: true });
  };

  const healthDot =
    health.status === 'online'
      ? 'bg-emerald-500'
      : health.status === 'degraded'
      ? 'bg-amber-500'
      : 'bg-rose-500';

  const healthLabel =
    health.status === 'online'
      ? 'API Connected'
      : health.status === 'degraded'
      ? 'API Degraded'
      : 'API Offline';

  const SidebarContent = (
    <div className="flex h-full flex-col bg-slate-950 text-slate-300 select-none">
      {/* Brand header */}
      <div
        className={`flex h-16 shrink-0 items-center border-b border-slate-800/80 px-4 ${
          collapsed ? 'justify-center' : 'justify-between'
        }`}
      >
        {!collapsed ? (
          <PropNexaLogo size="sm" light />
        ) : (
          <PropNexaLogo size="sm" variant="icon" light />
        )}

        <button
          type="button"
          onClick={() => setCollapsed((c) => !c)}
          className="hidden lg:flex h-7 w-7 items-center justify-center rounded-lg text-slate-400 hover:bg-slate-800 hover:text-white transition-colors"
          title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
        >
          {collapsed ? (
            <ChevronRight className="h-4 w-4" />
          ) : (
            <ChevronLeft className="h-4 w-4" />
          )}
        </button>

        <button
          type="button"
          onClick={() => setMobileOpen(false)}
          className="lg:hidden rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-white"
          aria-label="Close navigation"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      {/* Navigation */}
      <nav className="flex-1 overflow-y-auto px-2.5 py-4 space-y-5">
        {GROUPS.map((group) => {
          const items = NAV_ITEMS.filter((i) => i.group === group.key);
          return (
            <div key={group.key}>
              {!collapsed && (
                <p className="px-3 mb-1.5 text-[10px] font-semibold uppercase tracking-widest text-slate-500">
                  {group.label}
                </p>
              )}
              <div className="space-y-0.5">
                {items.map((item) => {
                  const Icon = item.icon;
                  return (
                    <NavLink
                      key={item.to}
                      to={item.to}
                      onClick={() => setMobileOpen(false)}
                      title={collapsed ? item.label : undefined}
                      className={({ isActive }) =>
                        `group flex items-center gap-3 rounded-xl px-3 py-2 text-[13px] font-medium transition-all duration-150 ${
                          isActive
                            ? 'bg-propnexa-600/20 text-white border border-propnexa-500/40 shadow-sm'
                            : 'text-slate-400 hover:bg-slate-900 hover:text-white border border-transparent'
                        } ${collapsed ? 'justify-center px-2' : ''}`
                      }
                    >
                      {({ isActive }) => (
                        <>
                          <Icon
                            className={`h-4 w-4 shrink-0 ${
                              isActive
                                ? 'text-propnexa-400'
                                : 'text-slate-400 group-hover:text-slate-200'
                            }`}
                          />
                          {!collapsed && <span className="truncate">{item.label}</span>}
                        </>
                      )}
                    </NavLink>
                  );
                })}
              </div>
            </div>
          );
        })}
      </nav>

      {/* Bottom user card & logout */}
      <div className="border-t border-slate-800/80 p-3 space-y-2.5">
        <Link
          to="/"
          onClick={() => setMobileOpen(false)}
          className={`flex items-center gap-2 rounded-lg border border-slate-800 bg-slate-900/70 px-3 py-2 text-[11px] font-medium text-propnexa-300 hover:bg-slate-800 hover:text-white transition ${
            collapsed ? 'justify-center px-2' : ''
          }`}
          title="View Public Website"
        >
          <Globe className="h-3.5 w-3.5 shrink-0" />
          {!collapsed && <span className="truncate">View Public Website</span>}
        </Link>
        {!collapsed && (
          <div className="flex items-center gap-2 rounded-lg bg-slate-900/90 px-3 py-2 text-[11px]">
            <span className={`h-2 w-2 rounded-full ${healthDot} shrink-0`} />
            <span className="truncate font-medium text-slate-300">{healthLabel}</span>
            <button
              type="button"
              onClick={onRefreshHealth}
              disabled={checkingHealth}
              className="ml-auto text-slate-400 hover:text-white"
              title="Refresh API status"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${checkingHealth ? 'animate-spin' : ''}`} />
            </button>
          </div>
        )}

        {user && (
          <div
            className={`flex items-center gap-2.5 rounded-xl bg-slate-900/60 p-2 ${
              collapsed ? 'justify-center' : ''
            }`}
          >
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-propnexa-500 to-slate-800 text-xs font-bold text-white ring-1 ring-white/15">
              {user.name.charAt(0).toUpperCase()}
            </div>
            {!collapsed && (
              <div className="min-w-0 flex-1">
                <p className="truncate text-xs font-semibold text-white">{user.name}</p>
                <p className="truncate text-[10px] text-propnexa-300">
                  {formatRoleLabel(user.role)} · {user.company}
                </p>
              </div>
            )}
            <button
              type="button"
              onClick={handleLogout}
              title="Sign out"
              aria-label="Sign out"
              className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-rose-400 transition-colors shrink-0"
            >
              <LogOut className="h-3.5 w-3.5" />
            </button>
          </div>
        )}
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-canvas">
      {/* Desktop sidebar */}
      <aside
        className={`hidden lg:block shrink-0 border-r border-slate-200 transition-all duration-200 ${
          collapsed ? 'w-[70px]' : 'w-64'
        }`}
      >
        <div className="sticky top-0 h-screen">{SidebarContent}</div>
      </aside>

      {/* Mobile / Tablet drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-slate-950/60 backdrop-blur-xs"
            onClick={() => setMobileOpen(false)}
          />
          <aside className="relative z-10 h-full w-64 shadow-2xl">{SidebarContent}</aside>
        </div>
      )}

      {/* Main area */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between border-b border-slate-200/80 bg-white/90 px-4 backdrop-blur-md sm:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              className="rounded-lg border border-slate-200 p-2 text-slate-600 hover:bg-slate-100 lg:hidden"
              aria-label="Open navigation"
            >
              <Menu className="h-4 w-4" />
            </button>
            <div>
              <p className="text-[11px] font-semibold uppercase tracking-wider text-propnexa-600">
                PropNexa Workspace
              </p>
              <h1 className="font-display text-sm font-bold text-slate-900 sm:text-base">
                {currentNav.label}
              </h1>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <div className="hidden sm:flex items-center gap-2 rounded-full border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs">
              <span className={`h-2 w-2 rounded-full ${healthDot}`} />
              <span className="font-medium text-slate-700">{healthLabel}</span>
            </div>

            {/* In-app Notification Center Bell */}
            <div className="relative" ref={notifDropdownRef}>
              <button
                type="button"
                onClick={() => {
                  setShowNotifications((prev) => !prev);
                  if (!showNotifications) {
                    void loadNotifications();
                  }
                }}
                className="relative flex items-center justify-center rounded-lg border border-slate-200 bg-white p-2 text-slate-600 hover:bg-slate-50 hover:text-propnexa-600 transition-colors"
                title="Notifications & Reminders"
                aria-label="Notifications & Reminders"
              >
                <Bell className="h-4 w-4" />
                {unreadCount > 0 && (
                  <span className="absolute -top-1 -right-1 flex h-4 min-w-[16px] items-center justify-center rounded-full bg-rose-500 px-1 text-[10px] font-bold text-white shadow-xs">
                    {unreadCount > 9 ? '9+' : unreadCount}
                  </span>
                )}
              </button>

              {/* Notification Center Dropdown */}
              {showNotifications && (
                <div className="absolute right-0 mt-2 w-80 sm:w-96 rounded-2xl border border-slate-200 bg-white shadow-xl ring-1 ring-black/5 z-50 overflow-hidden animate-in fade-in zoom-in-95 duration-150">
                  <div className="flex items-center justify-between border-b border-slate-100 bg-slate-50/80 px-4 py-3">
                    <div className="flex items-center gap-2">
                      <Bell className="h-4 w-4 text-propnexa-600" />
                      <span className="font-semibold text-xs text-slate-900">Notifications & Alerts</span>
                      {unreadCount > 0 && (
                        <span className="rounded-full bg-propnexa-100 px-1.5 py-0.5 text-[10px] font-bold text-propnexa-700">
                          {unreadCount} new
                        </span>
                      )}
                    </div>
                    <div className="flex items-center gap-1.5">
                      <button
                        type="button"
                        onClick={handleScanReminders}
                        className="rounded p-1 text-slate-400 hover:bg-slate-200/60 hover:text-slate-700 transition-colors"
                        title="Scan upcoming reminders"
                      >
                        <RefreshCw className="h-3.5 w-3.5" />
                      </button>
                      {unreadCount > 0 && (
                        <button
                          type="button"
                          onClick={handleMarkAllRead}
                          className="flex items-center gap-1 rounded px-2 py-1 text-[11px] font-medium text-propnexa-600 hover:bg-propnexa-50 transition-colors"
                          title="Mark all as read"
                        >
                          <CheckCheck className="h-3 w-3" />
                          Mark all read
                        </button>
                      )}
                    </div>
                  </div>

                  <div className="max-h-80 overflow-y-auto divide-y divide-slate-100">
                    {notifications.length === 0 ? (
                      <div className="py-8 text-center text-xs text-slate-500">
                        <Sparkles className="mx-auto h-6 w-6 text-slate-300 mb-1" />
                        No alerts at this moment. You're all caught up!
                      </div>
                    ) : (
                      notifications.map((n) => (
                        <div
                          key={n.id}
                          onClick={() => handleNotificationClick(n)}
                          className={`flex items-start gap-3 p-3.5 text-left transition-colors cursor-pointer hover:bg-slate-50 ${
                            !n.is_read ? 'bg-propnexa-50/30' : ''
                          }`}
                        >
                          <span
                            className={`mt-1 h-2 w-2 rounded-full shrink-0 ${
                              !n.is_read ? 'bg-propnexa-600' : 'bg-transparent'
                            }`}
                          />
                          <div className="min-w-0 flex-1">
                            <div className="flex items-center justify-between gap-1 mb-0.5">
                              <span
                                className={`text-xs font-semibold truncate ${
                                  !n.is_read ? 'text-slate-900' : 'text-slate-600'
                                }`}
                              >
                                {n.title}
                              </span>
                              <span
                                className={`text-[10px] font-semibold px-1.5 py-0.5 rounded uppercase tracking-wider shrink-0 ${
                                  n.priority === 'urgent'
                                    ? 'bg-rose-100 text-rose-700'
                                    : n.priority === 'high'
                                    ? 'bg-amber-100 text-amber-800'
                                    : 'bg-slate-100 text-slate-600'
                                }`}
                              >
                                {n.priority}
                              </span>
                            </div>
                            <p className="text-[11px] text-slate-600 line-clamp-2 leading-relaxed">
                              {n.message}
                            </p>
                            <div className="mt-1.5 flex items-center gap-2 text-[10px] text-slate-400">
                              <span className="capitalize">{n.category}</span>
                              <span>·</span>
                              <span>{new Date(n.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</span>
                              {n.link_url && (
                                <span className="ml-auto inline-flex items-center gap-0.5 text-propnexa-600 font-medium hover:underline">
                                  Open <ExternalLink className="h-2.5 w-2.5" />
                                </span>
                              )}
                            </div>
                          </div>
                        </div>
                      ))
                    )}
                  </div>

                  <div className="border-t border-slate-100 bg-slate-50 p-2 text-center text-[11px] text-slate-500">
                    Real estate task alerts & site visit reminders
                  </div>
                </div>
              )}
            </div>

            {user && (
              <div className="hidden md:flex items-center gap-2 rounded-full border border-slate-200 bg-white px-3 py-1 text-xs">
                <span className="font-semibold text-slate-800">{user.name}</span>
                <span className="rounded-full bg-propnexa-50 px-2 py-0.5 text-[10px] font-semibold text-propnexa-700">
                  {formatRoleLabel(user.role)}
                </span>
              </div>
            )}
            <button
              type="button"
              onClick={handleLogout}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 hover:text-rose-600 transition-colors"
            >
              <LogOut className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Logout</span>
            </button>
          </div>
        </header>

        <main className="flex-1 px-4 py-6 sm:px-6 lg:px-8">
          <div className="mx-auto max-w-7xl">{children}</div>
        </main>
      </div>
    </div>
  );
};
