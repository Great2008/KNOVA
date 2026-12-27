import { useEffect, useState } from 'react'
import { api } from './lib.js'

export default function School() {
  const [link, setLink] = useState(undefined)
  const [code, setCode] = useState('')
  const [admission, setAdmission] = useState('')
  const [agree, setAgree] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => { api('/school').then(setLink).catch((e) => setError(e.message)) }, [])

  async function send(event) {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      setLink(await api('/school/join', 'POST', { school_code: code, admission_number: admission, agree }))
      setCode('')
      setAdmission('')
      setAgree(false)
    } catch (e) { setError(e.message) }
    setBusy(false)
  }

  async function leave(question) {
    if (!confirm(question)) return
    setBusy(true)
    setError('')
    try { await api('/school/leave', 'POST'); setLink(null) }
    catch (e) { setError(e.message) }
    setBusy(false)
  }

  const waiting = link?.status === 'pending_school'
  const active = link?.status === 'active'
  const rejected = link?.status === 'rejected'

  return (
    <main>
      <h1>My school</h1>
      <p role="alert">{error}</p>
      {link === undefined && !error && <p>Loading…</p>}
      {link && (
        <div className="q">
          <h2>{link.institution}</h2>
          {active && link.class_name && <p>{link.class_name}</p>}
          <p className="meta">
            {waiting && 'Request sent. Waiting for your school to approve it.'}
            {active && 'Linked. Your school can see your name, class and quiz results.'}
            {rejected && 'Your school did not approve this request. Check the school code and your admission number, then try again.'}
          </p>
          {waiting && <button className="ghost" disabled={busy} onClick={() => leave('Cancel this request?')}>Cancel request</button>}
          {active && <button className="ghost" disabled={busy} onClick={() => leave('Stop sharing with your school? They will no longer see your results.')}>Leave this school</button>}
          {rejected && <button className="ghost" disabled={busy} onClick={() => setLink(null)}>Try again</button>}
        </div>
      )}
      {link === null && (
        <form onSubmit={send}>
          <p>Ask your school for its school code and your admission number.</p>
          <label>School code
            <input value={code} maxLength={14} autoCapitalize="characters" autoComplete="off" onChange={(e) => setCode(e.target.value)} />
          </label>
          <label>Admission number
            <input value={admission} maxLength={40} autoComplete="off" onChange={(e) => setAdmission(e.target.value)} />
          </label>
          <label className="option">
            <input type="checkbox" checked={agree} onChange={(e) => setAgree(e.target.checked)} />
            I agree that my school can see my name, admission number, class and my quiz and mock results once it approves. I can leave at any time.
          </label>
          <button disabled={busy || code.replace(/[^a-z0-9]/gi, '').length < 8 || !admission.trim() || !agree}>Send request</button>
        </form>
      )}
    </main>
  )
}
