'use client';
import { useEffect } from 'react';
import { useRouter } from 'next/navigation';
import { useAuthStore } from '@/lib/store';
import Navbar from '@/components/layout/Navbar';

export default function StudentLayout({ children }: { children: React.ReactNode }) {
  const { user } = useAuthStore();
  const router = useRouter();

  useEffect(() => {
    if (!user) {
      router.push('/login');
      return;
    }
    if (user.role !== 'student') {
      router.push('/teacher/dashboard');
    }
  }, [user, router]);

  if (!user || user.role === 'teacher') return null;

  return (
    <div className="min-h-screen bg-slate-50">
      <Navbar />
      <main className="pt-20 max-w-7xl mx-auto px-4 sm:px-6 pb-8">
        {children}
      </main>
    </div>
  );
}
