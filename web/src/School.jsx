import { useEffect, useState } from 'react'
import { api } from './lib.js'

const cleanCode = (value) => value.toUpperCase().replace(/[^A-Z0-9]/g, '')

export default function School() {
  const [link, setLink] = useState(undefined)
  const [code, setCode] = useState('')
  const [classes, setClasses] = useState([])
  const [classId, setClassId] = useState('')
  const [loadingClasses, setLoadingClasses] = useState(false)
  const [agree, setAgree] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => { api('/school').then(setLink).catch((e) => setError(e.message)) }, [])

  useEffect(() => {
    const normalized = cleanCode(code)
    if (normalized.length !== 8 || !/^[A-HJ-NP-Z2-9]{8}$/.test(normalized)) {
      setClasses([])
      setClassId('')
      setLoadingClasses(false)
      return
    }
    let cancelled = false
    setLoadingClasses(true)
    setClasses([])
    setClassId('')
    api(`/school/classes?school_code=${encodeURIComponent(normalized)}`)
      .then((result) => {
        if (!cancelled) setClasses(result.classes || [])
      })
      .catch((e) => {
        if (!cancelled) {
          setClasses([])
          setError(e.message)
        }
      })
      .finally(() => { if (!cancelled) setLoadingClasses(false) })
    return () => { cancelled = true }
  }, [code])

  async function send(event) {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      setLink(await api('/school/join', 'POST', { school_code: cleanCode(code), class_id: classId, agree }))
      setCode('')
      setClasses([])
      setClassId('')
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

  const guardianWaiting = link?.status === 'pending_guardian'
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
          {link.class_name && <p>{link.class_name}</p>}
          <p className="meta">
            {guardianWaiting && 'Your request is waiting for your parent or guardian to approve sharing your school information.'}
            {waiting && 'Request sent. Waiting for your school to approve it.'}
            {active && 'Linked. Your school can see your name, class and quiz results.'}
            {rejected && 'Your school did not approve this request. Check the school code and selected class, then try again.'}
          </p>
          {waiting && <button className="ghost" disabled={busy} onClick={() => leave('Cancel this request?')}>Cancel request</button>}
          {active && <button className="ghost" disabled={busy} onClick={() => leave('Stop sharing with your school? They will no longer see your results.')}>Leave this school</button>}
          {rejected && <button className="ghost" disabled={busy} onClick={() => setLink(null)}>Try again</button>}
        </div>
      )}
      {link === null && (
        <form onSubmit={send}>
          <p>Enter your school code, then choose your class. Your school will verify your details before approving the link.</p>
          <label>School code
            <input value={code} maxLength={14} autoCapitalize="characters" autoComplete="off" onChange={(e) => { setCode(e.target.value); setError('') }} />
          </label>
          {loadingClasses && <p className="meta">Loading classes…</p>}
          {classes.length > 0 && (
            <label>Your class
              <select value={classId} onChange={(e) => setClassId(e.target.value)} required>
                <option value="">Choose your class</option>
                {classes.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
              </select>
            </label>
          )}
          {cleanCode(code).length === 8 && !loadingClasses && classes.length === 0 && !error && (
            <p className="meta">No active classes were found for this school code.</p>
          )}
          <label className="option">
            <input type="checkbox" checked={agree} onChange={(e) => setAgree(e.target.checked)} />
            I agree that my school can see my name, class and quiz and mock results once it approves. I can leave at any time.
          </label>
          <button disabled={busy || loadingClasses || cleanCode(code).length !== 8 || !classId || !agree}>Send request</button>
        </form>
      )}
    </main>
  )
}
