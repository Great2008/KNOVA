import { useEffect, useState } from 'react'
import { api } from './lib.js'

export default function School() {
  const [link, setLink] = useState(undefined)
  const [code, setCode] = useState('')
  const [agree, setAgree] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => { api('/school').then(setLink).catch((e) => setError(e.message)) }, [])

  async function join(event) {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      setLink(await api('/school/join', 'POST', { code, agree }))
      setCode('')
      setAgree(false)
    } catch (e) { setError(e.message) }
    setBusy(false)
  }

  async function leave() {
    if (!confirm('Stop sharing with your school? They will no longer see your results.')) return
    setBusy(true)
    setError('')
    try { await api('/school/leave', 'POST'); setLink(null) }
    catch (e) { setError(e.message) }
    setBusy(false)
  }

  return (
    <main>
      <h1>My school</h1>
      <p role="alert">{error}</p>
      {link === undefined && !error && <p>Loading…</p>}
      {link && (
        <div className="q">
          <h2>{link.institution}</h2>
          <p>{link.class_name}</p>
          <p className="meta">
            {link.status === 'active'
              ? 'Linked. Your school can see your name, class and quiz results.'
              : 'Waiting for your guardian to approve. Your school sees nothing until then.'}
          </p>
          <button className="ghost" disabled={busy} onClick={leave}>Leave this school</button>
        </div>
      )}
      {link === null && (
        <form onSubmit={join}>
          <p>Ask your teacher for your class code.</p>
          <label>Class code
            <input value={code} maxLength={14} autoCapitalize="characters" autoComplete="off" onChange={(e) => setCode(e.target.value)} />
          </label>
          <label className="option">
            <input type="checkbox" checked={agree} onChange={(e) => setAgree(e.target.checked)} />
            I agree that my school can see my name, my class and my quiz and mock results. I can leave at any time.
          </label>
          <button disabled={busy || code.replace(/[^a-z0-9]/gi, '').length < 8 || !agree}>Join my class</button>
        </form>
      )}
    </main>
  )
}
