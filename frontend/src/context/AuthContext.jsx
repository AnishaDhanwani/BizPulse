import React, { createContext, useCallback, useEffect, useMemo, useState } from 'react';
import { isSupabaseConfigured, supabase } from '../lib/supabaseClient.js';

export const AuthContext = createContext(null);

const EPHEMERAL_KEY = 'bizpulse_ephemeral_session';
const ACTIVE_TAB_KEY = 'bizpulse_active_tab';

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [session, setSession] = useState(null);
  const [loading, setLoading] = useState(true);
  const [authEvent, setAuthEvent] = useState(null);

  useEffect(() => {
    if (!isSupabaseConfigured || !supabase) {
      setLoading(false);
      return undefined;
    }

    let mounted = true;

    async function initSession() {
      try {
        // If user chose not to remember session and this is a brand-new browser tab/session, sign out.
        const isEphemeral = localStorage.getItem(EPHEMERAL_KEY) === '1';
        const isSameTabSession = sessionStorage.getItem(ACTIVE_TAB_KEY) === '1';
        if (isEphemeral && !isSameTabSession) {
          localStorage.removeItem(EPHEMERAL_KEY);
          await supabase.auth.signOut();
          if (mounted) {
            setSession(null);
            setUser(null);
            setLoading(false);
          }
          return;
        }

        const { data, error } = await supabase.auth.getSession();
        if (error) {
          if (mounted) {
            setSession(null);
            setUser(null);
          }
        } else if (mounted) {
          const activeSession = data?.session ?? null;
          // Check if token is already expired and cannot be refreshed
          if (activeSession?.expires_at && activeSession.expires_at * 1000 < Date.now()) {
            const { data: refreshed, error: refreshErr } = await supabase.auth.refreshSession();
            if (refreshErr || !refreshed?.session) {
              await supabase.auth.signOut();
              setSession(null);
              setUser(null);
            } else {
              setSession(refreshed.session);
              setUser(refreshed.session.user ?? null);
            }
          } else {
            setSession(activeSession);
            setUser(activeSession?.user ?? null);
          }
        }
      } finally {
        if (mounted) setLoading(false);
      }
    }

    initSession();

    const {
      data: { subscription },
    } = supabase.auth.onAuthStateChange((event, nextSession) => {
      if (!mounted) return;
      setAuthEvent(event);
      setSession(nextSession ?? null);
      setUser(nextSession?.user ?? null);
      setLoading(false);

      if (event === 'SIGNED_OUT') {
        localStorage.removeItem(EPHEMERAL_KEY);
        sessionStorage.removeItem(ACTIVE_TAB_KEY);
      }
    });

    return () => {
      mounted = false;
      subscription?.unsubscribe();
    };
  }, []);

  const ensureConfigured = () => {
    if (!isSupabaseConfigured || !supabase) {
      throw new Error(
        'Supabase is not configured. Set VITE_SUPABASE_URL and VITE_SUPABASE_PUBLISHABLE_KEY in frontend/.env.'
      );
    }
  };

  const signUp = useCallback(async ({ fullName, email, password }) => {
    ensureConfigured();
    const { data, error } = await supabase.auth.signUp({
      email: email.trim(),
      password,
      options: {
        data: { full_name: fullName.trim() },
        emailRedirectTo: `${window.location.origin}/login`,
      },
    });
    if (error) throw error;
    return data;
  }, []);

  const signIn = useCallback(async ({ email, password, remember = true }) => {
    ensureConfigured();
    const { data, error } = await supabase.auth.signInWithPassword({
      email: email.trim(),
      password,
    });
    if (error) throw error;

    if (remember) {
      localStorage.removeItem(EPHEMERAL_KEY);
    } else {
      localStorage.setItem(EPHEMERAL_KEY, '1');
      sessionStorage.setItem(ACTIVE_TAB_KEY, '1');
    }

    setSession(data.session ?? null);
    setUser(data.user ?? null);
    return data;
  }, []);

  const signOut = useCallback(async () => {
    ensureConfigured();
    localStorage.removeItem(EPHEMERAL_KEY);
    sessionStorage.removeItem(ACTIVE_TAB_KEY);
    const { error } = await supabase.auth.signOut();
    if (error) throw error;
    setSession(null);
    setUser(null);
  }, []);

  const resetPassword = useCallback(async (email) => {
    ensureConfigured();
    const { error } = await supabase.auth.resetPasswordForEmail(email.trim(), {
      redirectTo: `${window.location.origin}/reset-password`,
    });
    if (error) throw error;
  }, []);

  const updatePassword = useCallback(async (newPassword) => {
    ensureConfigured();
    const { data, error } = await supabase.auth.updateUser({ password: newPassword });
    if (error) throw error;
    return data;
  }, []);

  const getCurrentUser = useCallback(async () => {
    ensureConfigured();
    const { data, error } = await supabase.auth.getUser();
    if (error) throw error;
    setUser(data.user ?? null);
    return data.user ?? null;
  }, []);

  const value = useMemo(
    () => ({
      user,
      session,
      accessToken: session?.access_token ?? null,
      loading,
      authEvent,
      isConfigured: isSupabaseConfigured,
      signUp,
      signIn,
      signOut,
      resetPassword,
      updatePassword,
      getCurrentUser,
    }),
    [user, session, loading, authEvent, signUp, signIn, signOut, resetPassword, updatePassword, getCurrentUser]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
