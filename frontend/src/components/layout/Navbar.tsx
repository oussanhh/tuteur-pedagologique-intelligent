'use client';
import Link from 'next/link';
import { usePathname, useRouter } from 'next/navigation';
import { useAuthStore } from '@/lib/store';
import Button from '@/components/ui/Button';
import {
  BookOpen, LayoutDashboard, MessageSquare, TrendingUp,
  LogOut, ChevronDown, GraduationCap, Users, Upload, Bell, FileText,
} from 'lucide-react';
import { useState, useEffect } from 'react';
import { cn } from '@/lib/utils';
import { notificationsApi, type NotificationItem } from '@/lib/api';

const STUDENT_LINKS = [
  { href: '/dashboard', label: 'Tableau de bord', icon: LayoutDashboard },
  { href: '/courses', label: 'Mes cours', icon: BookOpen },
  { href: '/exercises', label: 'Exercices', icon: GraduationCap },
  { href: '/assignments', label: 'Devoirs', icon: FileText },
  { href: '/assistant', label: 'Assistant', icon: MessageSquare },
  { href: '/progress', label: 'Progression', icon: TrendingUp },
];

const TEACHER_LINKS = [
  { href: '/teacher/dashboard', label: 'Tableau de bord', icon: LayoutDashboard },
  { href: '/teacher/assignments', label: 'Devoirs', icon: FileText },
  { href: '/teacher/courses', label: 'Mes cours', icon: BookOpen },
];

export default function Navbar() {
  const { user, logout } = useAuthStore();
  const router = useRouter();
  const pathname = usePathname();
  const [menuOpen, setMenuOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);

  const loadNotifications = () => {
    notificationsApi.list().then((data) => {
      setNotifications(data.notifications || []);
      setUnreadCount(data.unread_count || 0);
    }).catch(() => {});
  };

  useEffect(() => {
    if (user) {
      loadNotifications();
    }
  }, [user]);

  const handleMarkAllRead = async () => {
    try {
      await notificationsApi.markAllRead();
      setUnreadCount(0);
      setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })));
    } catch {}
  };

  if (!user) return null;

  const links = user.role === 'teacher' ? TEACHER_LINKS : STUDENT_LINKS;

  const handleLogout = () => {
    logout();
    router.push('/');
  };

  return (
    <nav className="fixed top-0 left-0 right-0 z-50 bg-slate-950/95 backdrop-blur border-b border-slate-100 shadow-sm">
      <div className="max-w-7xl mx-auto px-4 sm:px-6">
        <div className="flex items-center justify-between h-16">
          {/* Logo */}
          <Link href={user.role === 'teacher' ? '/teacher/dashboard' : '/dashboard'}
            className="flex items-center gap-2.5 font-bold text-slate-900">
            <div className="w-8 h-8 rounded-xl bg-violet-600 flex items-center justify-center">
              <GraduationCap className="w-5 h-5 text-slate-950" />
            </div>
            <span className="hidden sm:block">Tuteur IA</span>
          </Link>

          {/* Navigation centrale */}
          <div className="hidden md:flex items-center gap-1">
            {links.map(({ href, label, icon: Icon }) => (
              <Link
                key={href}
                href={href}
                className={cn(
                  'flex items-center gap-2 px-3 py-2 rounded-lg text-sm font-medium transition-colors',
                  pathname === href || pathname.startsWith(href + '/')
                    ? 'bg-violet-50 text-violet-700'
                    : 'text-slate-600 hover:bg-slate-50 hover:text-slate-900'
                )}
              >
                <Icon className="w-4 h-4" />
                {label}
              </Link>
            ))}
          </div>

          {/* Menu utilisateur & Notifications */}
          <div className="flex items-center gap-3">
            {/* Cloche de notifications */}
            <div className="relative">
              <button
                onClick={() => {
                  setNotifOpen(!notifOpen);
                  if (menuOpen) setMenuOpen(false);
                }}
                className="relative p-2 rounded-xl text-slate-300 hover:text-white hover:bg-slate-800 transition-colors"
                title="Notifications"
              >
                <Bell className="w-5 h-5" />
                {unreadCount > 0 && (
                  <span className="absolute top-1 right-1 w-4 h-4 bg-lime-500 text-slate-950 font-bold text-[10px] rounded-full flex items-center justify-center">
                    {unreadCount > 9 ? '9+' : unreadCount}
                  </span>
                )}
              </button>

              {notifOpen && (
                <div className="absolute right-0 mt-2 w-80 bg-slate-900 border border-slate-800 rounded-2xl shadow-xl py-2 z-50 animate-fade-in">
                  <div className="px-4 py-2 border-b border-slate-800 flex items-center justify-between">
                    <span className="font-bold text-sm text-slate-100">Notifications</span>
                    {unreadCount > 0 && (
                      <button
                        onClick={handleMarkAllRead}
                        className="text-xs text-lime-400 hover:underline font-medium"
                      >
                        Tout marquer comme lu
                      </button>
                    )}
                  </div>
                  <div className="max-h-72 overflow-y-auto divide-y divide-slate-800/60">
                    {notifications.length === 0 ? (
                      <p className="text-xs text-slate-400 py-6 text-center">Aucune notification.</p>
                    ) : (
                      notifications.slice(0, 10).map((n) => (
                        <div
                          key={n.id}
                          className={`p-3 text-xs transition-colors ${
                            n.is_read ? 'opacity-70' : 'bg-slate-800/40'
                          }`}
                        >
                          <div className="flex items-start gap-2">
                            <span className="text-base">{n.icon}</span>
                            <div className="space-y-0.5 min-w-0">
                              <p className="font-semibold text-slate-200">{n.title}</p>
                              <p className="text-slate-400 line-clamp-2">{n.body}</p>
                              <span className="text-[10px] text-slate-500">
                                {new Date(n.created_at).toLocaleDateString('fr-FR', {
                                  hour: '2-digit',
                                  minute: '2-digit',
                                })}
                              </span>
                            </div>
                          </div>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              )}
            </div>

            {user.is_demo && (
              <span className="hidden sm:inline text-xs bg-violet-100 text-violet-700 px-2 py-1 rounded-full font-medium">
                Compte démo
              </span>
            )}
            <div className="relative">
              <button
                onClick={() => setMenuOpen(!menuOpen)}
                className="flex items-center gap-2 px-3 py-2 rounded-xl hover:bg-slate-50 transition-colors"
              >
                <div className="w-8 h-8 rounded-full bg-violet-600 flex items-center justify-center text-slate-950 text-sm font-bold">
                  {user.display_name[0]?.toUpperCase()}
                </div>
                <span className="hidden sm:block text-sm font-medium text-slate-700">{user.display_name}</span>
                <ChevronDown className="w-4 h-4 text-slate-400" />
              </button>

              {menuOpen && (
                <div className="absolute right-0 mt-2 w-48 bg-slate-100 rounded-xl shadow-lg border border-slate-100 py-1 z-50">
                  <div className="px-4 py-2 border-b border-slate-100">
                    <p className="text-xs text-slate-500">{user.email}</p>
                    <p className="text-xs font-medium text-violet-600 mt-0.5">
                      {user.role === 'teacher' ? '👩‍🏫 Enseignant' : '🎓 Élève'}
                    </p>
                  </div>
                  <button
                    onClick={handleLogout}
                    className="w-full flex items-center gap-2 px-4 py-2 text-sm text-red-600 hover:bg-red-50 transition-colors"
                  >
                    <LogOut className="w-4 h-4" />
                    Se déconnecter
                  </button>
                </div>
              )}
            </div>
          </div>
        </div>

        {/* Mobile nav */}
        <div className="md:hidden flex gap-1 pb-2 overflow-x-auto">
          {links.map(({ href, label, icon: Icon }) => (
            <Link
              key={href}
              href={href}
              className={cn(
                'flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium whitespace-nowrap transition-colors',
                pathname === href ? 'bg-violet-50 text-violet-700' : 'text-slate-600'
              )}
            >
              <Icon className="w-3.5 h-3.5" />
              {label}
            </Link>
          ))}
        </div>
      </div>
    </nav>
  );
}
