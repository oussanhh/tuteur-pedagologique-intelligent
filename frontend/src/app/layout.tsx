import type { Metadata, Viewport } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: 'Tuteur Pédagogique Intelligent',
  description: 'Tuteur IA pour les mathématiques — expliquer, pratiquer, progresser.',
  manifest: '/manifest.json',
  appleWebApp: { capable: true, title: 'Tuteur IA', statusBarStyle: 'default' },
};

export const viewport: Viewport = {
  themeColor: '#0B0B0C',
  width: 'device-width',
  initialScale: 1,
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="fr">
      <body>{children}</body>
    </html>
  );
}
