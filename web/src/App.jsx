import { useEffect, useState } from 'react'
import { api, migrateLegacyAccount, legacySupabase, supabase } from './lib.js'
import Onboarding from './Onboarding.jsx'
import Study from './Study.jsx'
import GuardianPortal from './GuardianPortal.jsx'

function SignIn() {
  const [isNew, setNew] = useState(false)
  const [isMigration, setMigration] = useState(false)
  const [note, setNote] = useState('')
  const [busy, setBusy] = useState(false)

  async function send(event) {
    event.preventDefault()
    const { name, email, password, account_type } = Object.fromEntries(new FormData(event.target))
    setBusy(true)
    setNote('')
    try {
      if (isMigration) {
        const { error } = await legacySupabase.auth.signInWithPassword({ email, password })
        if (error) throw error
        const result = await migrateLegacyAccount()
        await legacySupabase.auth.signOut()
        setMigration(false)
        setNew(false)
        setNote(result.status === 'created'
          ? result.password_setup_email_sent
            ? 'Your KNOVA account is connected to SAGE. Check your email to set your shared password. You may choose the same password you used in KNOVA.'
            : 'Your SAGE account was created. Open SAGE and use Forgot password to set your shared password.'
          : 'A SAGE account already exists for this email. Sign in with that SAGE password; your KNOVA history will link automatically.')
      } else {
        const { data, error } = isNew
          ? await supabase.auth.signUp({
              email,
              password,
              options: {
                data: { full_name: name, account_type: account_type || 'student' },
                emailRedirectTo: location.origin,
              },
            })
          : await supabase.auth.signInWithPassword({ email, password })
        if (error) throw error
        setNote(isNew && !data.session
          ? 'Check your email to confirm your shared SAGE account, then sign in here or on SAGE.'
          : '')
      }
    } catch (error) {
      setNote(error?.message || 'Authentication failed. Please try again.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <main className="signin">
      <div className="hero">
        <img src="/mark-light.png" alt="" width="132" />
        <h1>Learn. Grow. Excel.</h1>
        <p>Practise for your UTME with KNOVA.</p>
        <p>One account works across SAGE and KNOVA.</p>
      </div>
      <form className="card" onSubmit={send}>
        {isNew && <>
          <label>Full name<input name="name" required minLength={2} /></label>
          <label>Account type
            <select name="account_type" defaultValue="student">
              <option value="student">Student</option>
              <option value="guardian">Parent / Guardian</option>
            </select>
          </label>
        </>}
        <label>Email<input name="email" type="email" required autoComplete="email" /></label>
        <label>{isMigration ? 'Current KNOVA password' : 'Password'}<input name="password" type="password" required minLength={8} autoComplete="current-password" /></label>
        <button disabled={busy}>{busy ? 'Please wait…' : isMigration ? 'Connect my KNOVA account' : isNew ? 'Create shared account' : 'Sign in'}</button>
      </form>
      <p role="status">{note}</p>
      {!isMigration && <button className="link" onClick={() => { setNew(!isNew); setNote('') }}>
        {isNew ? 'I already have an account' : 'Create a new account'}
      </button>}
      <button className="link" onClick={() => { setMigration(!isMigration); setNew(false); setNote('') }}>
        {isMigration ? 'Back to shared sign in' : 'I already have a KNOVA account — connect it to SAGE'}
      </button>
    </main>
  )
}

export default function App() {
  const [session, setSession] = useState()
  const [me, setMe] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    supabase.auth.getSession().then(({ data }) => setSession(data.session))
    const { data } = supabase.auth.onAuthStateChange((_event, next) => setSession(next))
    return () => data.subscription.unsubscribe()
  }, [])

  const userId = session?.user.id
  const load = async () => {
    setError('')
    try {
      let account = await api('/me')
      if (session?.user?.user_metadata?.account_type === 'guardian' && account.role !== 'guardian') {
        await api('/guardian/activate', 'POST')
        account = await api('/me')
      }
      setMe(account)
    } catch (e) { setError(e.message) }
  }
  useEffect(() => { setMe(null); if (userId) load() }, [userId])

  let page
  if (session === undefined) page = <main><p>Loading…</p></main>
  else if (!session) page = <SignIn />
  else if (error) page = <main><p role="alert">{error}</p><button onClick={load}>Try again</button></main>
  else if (!me) page = <main><p>Loading your account…</p></main>
  else if (me.role === 'guardian') page = <GuardianPortal />
  else if (me.ready || me.role === 'admin') page = <Study />
  else page = <Onboarding me={me} onChange={setMe} />

  return (
    <>
      {session && <header>
        <strong><img src="/mark-light.png" alt="" width="40" />KNOVA</strong>
        <button onClick={() => supabase.auth.signOut()}>Sign out</button>
      </header>}
      {page}
    </>
  )
}
