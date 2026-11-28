/**
 * Supabase project credentials.
 *
 * The anon key is public by design. Row-level security lets each
 * signed-in account read and write only its own rows. Reviews still
 * stay on the phone when the network is down, and sync when it returns.
 */
export const supabaseConfig = {
  url: 'https://gosdqapgqsyczhutojur.supabase.co',
  anonKey:
    'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6Imdvc2RxYXBncXN5Y3podXRvanVyIiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTU4NjI0NjgsImV4cCI6MjExMTQzODQ2OH0.cgilOudRW1VTSNYXmqIfL3oCpNr8i1JsEnLBOdhPF7U',
};
