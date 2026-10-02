'use client';

import React, { useState, useEffect } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { apiFetch, setToken } from '@/lib/api';
import { Zap, User as UserIcon, Mail, Lock, KeyRound, AlertCircle, Loader2 } from 'lucide-react';

export default function RegisterPage() {
  const router = useRouter();
  const [step, setStep] = useState<'register' | 'verify'>('register');
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [otp, setOtp] = useState('');

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [resendStatus, setResendStatus] = useState<string | null>(null);

  // Initialize Google Sign-In SDK
  useEffect(() => {
    const initGoogleAuth = () => {
      const g = (window as any).google;
      if (g?.accounts?.id) {
        try {
          g.accounts.id.initialize({
            client_id: '264249625264-0it828liska1emqu72ebb26s6u6krnmu.apps.googleusercontent.com',
            callback: async (response: any) => {
              if (!response?.credential) return;
              setLoading(true);
              setError(null);
              try {
                const res = await apiFetch('/api/auth/google', {
                  method: 'POST',
                  body: JSON.stringify({ id_token: response.credential }),
                });
                if (res?.access_token) {
                  setToken(res.access_token);
                  router.push('/dashboard');
                }
              } catch (err: any) {
                setError(err.message || 'Google sign-up failed');
              } finally {
                setLoading(false);
              }
            },
          });

          const el = document.getElementById('google-btn-container');
          if (el) {
            g.accounts.id.renderButton(el, {
              theme: 'filled_black',
              size: 'large',
              width: 320,
              shape: 'rectangular',
              text: 'signup_with',
            });
          }
        } catch (e) {
          console.error('Google auth init error:', e);
        }
      } else {
        setTimeout(initGoogleAuth, 150);
      }
    };

    initGoogleAuth();
  }, [router]);

  const handleRegisterSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);

    try {
      const res = await apiFetch('/api/auth/register', {
        method: 'POST',
        body: JSON.stringify({ name, email, password }),
      });

      if (res?.status === 'verification_required') {
        setStep('verify');
        setResendStatus('A 6-digit verification code was sent to your email.');
      } else if (res?.access_token) {
        setToken(res.access_token);
        router.push('/dashboard');
      }
    } catch (err: any) {
      setError(err.message || 'Failed to create account.');
    } finally {
      setLoading(false);
    }
  };

  const handleVerifyOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);

    try {
      const res = await apiFetch('/api/auth/verify-email', {
        method: 'POST',
        body: JSON.stringify({ email, otp }),
      });

      if (res?.access_token) {
        setToken(res.access_token);
        router.push('/dashboard');
      }
    } catch (err: any) {
      setError(err.message || 'Invalid or expired OTP code.');
    } finally {
      setLoading(false);
    }
  };

  const handleResendOtp = async () => {
    setError(null);
    setResendStatus('Resending code...');
    try {
      await apiFetch('/api/auth/resend-verification', {
        method: 'POST',
        body: JSON.stringify({ email }),
      });
      setResendStatus('Fresh 6-digit code sent to your inbox!');
    } catch (err: any) {
      setError(err.message || 'Failed to resend verification email.');
      setResendStatus(null);
    }
  };

  return (
    <div className="min-h-[calc(100vh-4rem)] flex items-center justify-center p-4">
      <div className="w-full max-w-md bg-zinc-900 border border-zinc-800/80 rounded-2xl p-6 sm:p-8 shadow-2xl relative overflow-hidden">
        {/* Glow */}
        <div className="absolute -top-16 -right-16 w-32 h-32 bg-pink-500/10 rounded-full blur-2xl pointer-events-none" />

        {/* Card Header */}
        <div className="flex flex-col items-center text-center mb-6">
          <div className="w-12 h-12 rounded-2xl bg-gradient-to-br from-pink-500 to-rose-600 flex items-center justify-center text-white shadow-lg shadow-pink-500/30 mb-3">
            <Zap className="w-6 h-6 fill-current" />
          </div>
          <h1 className="text-2xl font-bold text-white tracking-tight">
            {step === 'register' ? 'Create your account' : 'Verify Email'}
          </h1>
          <p className="text-sm text-zinc-400 mt-1">
            {step === 'register'
              ? 'Get started with Trivia & Blockhost Cloud'
              : `Enter the 6-digit verification code sent to ${email}`}
          </p>
        </div>

        {/* Error Banner */}
        {error && (
          <div className="mb-4 p-3 rounded-xl bg-rose-950/60 border border-rose-500/30 flex items-start gap-2.5 text-rose-300 text-xs">
            <AlertCircle className="w-4 h-4 text-rose-400 shrink-0 mt-0.5" />
            <span>{error}</span>
          </div>
        )}

        {/* Resend Status Banner */}
        {resendStatus && (
          <div className="mb-4 p-3 rounded-xl bg-pink-950/50 border border-pink-500/30 text-pink-300 text-xs">
            {resendStatus}
          </div>
        )}

        {/* Step 1: Register Form */}
        {step === 'register' && (
          <div>
            {/* Google Sign-In Container */}
            <div className="flex justify-center mb-5">
              <div id="google-btn-container" className="min-h-[40px]" />
            </div>

            <div className="relative flex items-center justify-center mb-5">
              <div className="border-t border-zinc-800 w-full" />
              <span className="bg-zinc-900 px-3 text-xs text-zinc-500 uppercase tracking-wider font-mono">
                or sign up with email
              </span>
            </div>

            <form onSubmit={handleRegisterSubmit} className="space-y-4">
              <div>
                <label className="block text-xs font-medium text-zinc-300 mb-1.5">Full Name</label>
                <div className="relative">
                  <UserIcon className="w-4 h-4 text-zinc-500 absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
                  <input
                    type="text"
                    required
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    placeholder="Alex Smith"
                    className="w-full pl-10 pr-4 py-2.5 bg-zinc-950 border border-zinc-800 rounded-xl text-white text-sm placeholder:text-zinc-600 focus:outline-none focus:border-pink-500/80 transition-colors"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-medium text-zinc-300 mb-1.5">Email address</label>
                <div className="relative">
                  <Mail className="w-4 h-4 text-zinc-500 absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
                  <input
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="you@example.com"
                    className="w-full pl-10 pr-4 py-2.5 bg-zinc-950 border border-zinc-800 rounded-xl text-white text-sm placeholder:text-zinc-600 focus:outline-none focus:border-pink-500/80 transition-colors"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-medium text-zinc-300 mb-1.5">Password</label>
                <div className="relative">
                  <Lock className="w-4 h-4 text-zinc-500 absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
                  <input
                    type="password"
                    required
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="••••••••"
                    className="w-full pl-10 pr-4 py-2.5 bg-zinc-950 border border-zinc-800 rounded-xl text-white text-sm placeholder:text-zinc-600 focus:outline-none focus:border-pink-500/80 transition-colors"
                  />
                </div>
              </div>

              <button
                type="submit"
                disabled={loading}
                className="w-full flex items-center justify-center gap-2 py-3 rounded-xl bg-gradient-to-r from-pink-500 to-rose-600 hover:from-pink-400 hover:to-rose-500 text-white font-bold text-sm shadow-lg shadow-pink-500/25 transition-all disabled:opacity-50 cursor-pointer"
              >
                {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <span>Create Account</span>}
              </button>
            </form>

            <div className="text-center mt-6 text-xs text-zinc-400">
              Already have an account?{' '}
              <Link href="/login" className="text-pink-400 hover:text-pink-300 font-semibold transition-colors">
                Sign in
              </Link>
            </div>
          </div>
        )}

        {/* Step 2: OTP Verification */}
        {step === 'verify' && (
          <form onSubmit={handleVerifyOtp} className="space-y-4">
            <div>
              <label className="block text-xs font-medium text-zinc-300 mb-1.5">6-Digit Verification Code</label>
              <div className="relative">
                <KeyRound className="w-4 h-4 text-zinc-500 absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
                <input
                  type="text"
                  maxLength={6}
                  required
                  autoFocus
                  value={otp}
                  onChange={(e) => setOtp(e.target.value.replace(/\D/g, ''))}
                  placeholder="123456"
                  className="w-full pl-10 pr-4 py-2.5 bg-zinc-950 border border-zinc-800 rounded-xl text-white text-center text-lg tracking-widest font-mono placeholder:text-zinc-600 focus:outline-none focus:border-pink-500/80 transition-colors"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={loading || otp.length < 6}
              className="w-full flex items-center justify-center gap-2 py-3 rounded-xl bg-gradient-to-r from-pink-500 to-rose-600 hover:from-pink-400 hover:to-rose-500 text-white font-bold text-sm shadow-lg shadow-pink-500/25 transition-all disabled:opacity-50 cursor-pointer"
            >
              {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <span>Verify & Continue</span>}
            </button>

            <div className="flex items-center justify-between pt-2 text-xs">
              <button
                type="button"
                onClick={handleResendOtp}
                className="text-pink-400 hover:text-pink-300 transition-colors"
              >
                Resend code
              </button>
              <button
                type="button"
                onClick={() => setStep('register')}
                className="text-zinc-400 hover:text-zinc-200 transition-colors"
              >
                Back to sign up
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
}
