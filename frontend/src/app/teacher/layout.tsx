'use client';
import { useEffect } from 'react';
import { useRouter } from 'next/navigation';
import { useAuthStore } from '@/lib/store';
import Navbar from '@/components/layout/Navbar';

export default function TeacherLayout({ children }: { children: React.ReactNode }) {
  const { user } = useAuthStore();
  const router = useRouter();

  useEffect(() => {
    if (!user) {
      router.push('/login');
      return;
    }
    if (user.role === 'student') {
      router.push('/dashboard');
    }
  }, [user, router]);

  if (!user || user.role === 'student') return null;

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar />
      <main className="pt-20 max-w-7xl mx-auto px-4 sm:px-6 pb-8">
        {children}
      </main>
    </div>
  );
}
