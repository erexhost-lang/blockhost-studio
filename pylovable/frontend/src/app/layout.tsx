import type { Metadata } from 'next';
import { Inter } from 'next/font/google';
import './globals.css';
import Navbar from '@/components/Navbar';
import Footer from '@/components/Footer';
import Script from 'next/script';

const inter = Inter({
  subsets: ['latin'],
  variable: '--font-inter',
  display: 'swap',
});

export const metadata: Metadata = {
  title: 'Blockhost Studio — The full-stack AI app builder',
  description:
    'Describe your app and Blockhost Studio builds it: an AI agent that writes, verifies, and deploys full-stack applications inside isolated sandboxes. Free with your own API key.',
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className={`dark ${inter.variable}`}>
      <body className="min-h-screen bg-zinc-950 font-sans text-zinc-100 selection:bg-pink-500/30 selection:text-pink-200">
        <Navbar />
        <main>{children}</main>
        <Footer />
        {/* Google Identity Services SDK */}
        <Script src="https://accounts.google.com/gsi/client" strategy="afterInteractive" />
      </body>
    </html>
  );
}
