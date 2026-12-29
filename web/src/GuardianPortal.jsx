import { useEffect, useState } from 'react'
import { api } from './lib.js'

function date(value) {
  return value ? new Date(value).toLocaleDateString('en-NG', { dateStyle: 'medium' }) : 'No assessments yet'
}

export default function GuardianPortal() {
  const [requests, setRequests] = useState([])
  const [children, setChildren] = useState([])
  const [schoolRequests, setSchoolRequests] = useState([])
  const [busyId, setBusyId] = useState(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)

  async function refresh() {
    setError('')
    try {
      const [pending, linked, schoolPending] = await Promise.all([api('/guardian/requests'), api('/guardian/children'), api('/guardian/school-requests')])
      setRequests(pending)
      setChildren(linked)
      setSchoolRequests(schoolPending)
    } catch (e) { setError(e.message) }
    setLoading(false)
  }

  useEffect(() => { refresh() }, [])

  async function approve(request) {
    setBusyId(request.consent_id)
    setError('')
    try {
      await api(`/guardian/requests/${request.consent_id}/approve`, 'POST')
      await refresh()
    } catch (e) { setError(e.message) }
    setBusyId(null)
  }

  async function decideSchool(request, decision) {
    setBusyId(request.request_id)
    setError('')
    try {
      await api(`/guardian/school-requests/${request.request_id}/${decision}`, 'POST')
      await refresh()
    } catch (e) { setError(e.message) }
    setBusyId(null)
  }

  return (
    <main>
      <section className="hero">
        <h1>Parent & Guardian Portal</h1>
        <p>Monitor the learning progress of children who have authorized your access.</p>
      </section>
      <p role="alert">{error}</p>
      {loading && <p>Loading your portal…</p>}
      <h2>Approval requests</h2>
      {!loading && requests.length === 0 && <p>No pending child-link requests for this verified email.</p>}
      {requests.map((request) => (
        <article className="q" key={request.consent_id}>
          <p className="meta">Approval requested {date(request.requested_at)}</p>
          <h2>{request.student_name || 'Student'}</h2>
          <p>This student listed your verified email as their parent or guardian. Approving will allow you to view their learning summary.</p>
          <button disabled={busyId !== null} onClick={() => approve(request)}>
            {busyId === request.consent_id ? 'Approving…' : 'Approve child link'}
          </button>
        </article>
      ))}
      <h2>School connection approvals</h2>
      {!loading && schoolRequests.length === 0 && <p>No school connection requests need your approval.</p>}
      {schoolRequests.map((request) => (
        <article className="q" key={request.request_id}>
          <p className="meta">School connection request · {date(request.requested_at)}</p>
          <h2>{request.student_name || 'Student'}</h2>
          <p>{request.institution_name} · {request.class_name}</p>
          <p>The student is asking to share their name, class and learning results with this school. Approve only if you agree.</p>
          <div className="actions">
            <button disabled={busyId !== null} onClick={() => decideSchool(request, 'approve')}>
              {busyId === request.request_id ? 'Processing…' : 'Approve school link'}
            </button>
            <button className="ghost" disabled={busyId !== null} onClick={() => decideSchool(request, 'reject')}>Decline</button>
          </div>
        </article>
      ))}
      <h2>My children</h2>
      {!loading && children.length === 0 && <p>Approved children will appear here.</p>}
      {children.map((child) => (
        <article className="q" key={child.student_id}>
          <h2>{child.student_name || 'Student'}</h2>
          <p className="meta">{child.school_name || 'No school linked'}{child.class_name ? ` · ${child.class_name}` : ''}</p>
          <div className="pair">
            <div><strong>{child.completed_assessments}</strong><small> assessments</small></div>
            <div><strong>{child.average_score}%</strong><small> average</small></div>
            <div><strong>{child.points}</strong><small> points</small></div>
          </div>
          <p className="meta">Last assessment: {date(child.last_assessment_at)}</p>
          {child.school_status === 'pending_school' && <p className="meta">School link awaiting approval</p>}
        </article>
      ))}
      <button className="ghost" onClick={refresh}>Refresh dashboard</button>
    </main>
  )
}
