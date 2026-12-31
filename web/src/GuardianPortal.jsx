import { useEffect, useState } from 'react'
import { api } from './lib.js'

function date(value) {
  return value ? new Date(value).toLocaleDateString('en-NG', { dateStyle: 'medium' }) : 'No assessments yet'
}

export default function GuardianPortal() {
  const [requests, setRequests] = useState([])
  const [children, setChildren] = useState([])
  const [reportCards, setReportCards] = useState([])
  const [schoolRequests, setSchoolRequests] = useState([])
  const [collectors, setCollectors] = useState([])
  const [busyId, setBusyId] = useState(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const [collectorChild, setCollectorChild] = useState('')
  const [collectorReadsId, setCollectorReadsId] = useState('')
  const [collectorUntil, setCollectorUntil] = useState('')
  const [collectorMaxUses, setCollectorMaxUses] = useState(1)
  const [collectorCredential, setCollectorCredential] = useState('')
  const [readsIdentity, setReadsIdentity] = useState(null)

  async function refresh() {
    setError('')
    try {
      const [pending, linked, schoolPending] = await Promise.all([api('/guardian/requests'), api('/guardian/children'), api('/guardian/school-requests')])
      setRequests(pending)
      setChildren(linked)
      setSchoolRequests(schoolPending)
      try {
        const reports = await api('/guardian/report-cards')
        setReportCards(reports.report_cards || [])
      } catch (e) {
        setReportCards([])
        setError(e.message || 'School report cards are temporarily unavailable.')
      }
      try { setCollectors(await api('/guardian/collectors').then(result => result.collectors || [])) }
      catch { setCollectors([]) }
      try { setReadsIdentity(await api('/guardian/reads-id')) }
      catch { setReadsIdentity(null) }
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

  async function requestCollector() {
    const child = children.find(item => item.student_id === collectorChild)
    if (!child?.school_link_ref || !collectorReadsId.trim() || !collectorUntil) {
      setError('Choose a child with an active school link, enter the collector READS User ID and validity end.')
      return
    }
    setBusyId('collector')
    setError('')
    setCollectorCredential('')
    try {
      const result = await api('/guardian/collectors', 'POST', {
        child_id: child.student_id,
        school_link_ref: child.school_link_ref,
        collector_reads_user_id: collectorReadsId.trim().toUpperCase(),
        valid_from: new Date().toISOString(),
        valid_until: new Date(collectorUntil).toISOString(),
        max_uses: Number(collectorMaxUses),
      })
      setCollectorCredential(result.collector_credential)
      setCollectorReadsId('')
      setError('')
    } catch (e) { setError(e.message) }
    setBusyId(null)
  }

  async function revokeCollector(item) {
    if (!window.confirm(`Revoke ${item.collector_name || item.collector_reads_user_id}'s collection permission for ${item.child_name || 'this child'}?`)) return
    setBusyId(item.authorization_id)
    setError('')
    try {
      await api(`/guardian/collectors/${item.authorization_id}/revoke`, 'POST')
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
      <h2>Authorise a child collector</h2>
      <article className="q">
        <p>Request a temporary pickup credential for someone you authorise to collect one of your children. The school must approve the request before the credential can be used.</p>
        <label>Child
          <select value={collectorChild} onChange={e => setCollectorChild(e.target.value)}>
            <option value="">Choose a child…</option>
            {children.filter(child => child.school_status === 'active' && child.school_link_ref).map(child => (
              <option key={child.student_id} value={child.student_id}>{child.student_name} · {child.school_name}</option>
            ))}
          </select>
        </label>
        <label>Collector READS User ID
          <input value={collectorReadsId} onChange={e => setCollectorReadsId(e.target.value.toUpperCase())} placeholder="RDS-XXXXXXXXXX" autoComplete="off" />
        </label>
        <label>Credential valid until
          <input type="datetime-local" value={collectorUntil} onChange={e => setCollectorUntil(e.target.value)} />
        </label>
        <label>Maximum collections
          <select value={collectorMaxUses} onChange={e => setCollectorMaxUses(Number(e.target.value))}>
            {[1,2,3,5,10,20].map(value => <option key={value} value={value}>{value}</option>)}
          </select>
        </label>
        <button disabled={busyId !== null || !collectorChild || !collectorReadsId.trim() || !collectorUntil} onClick={requestCollector}>
          {busyId === 'collector' ? 'Submitting…' : 'Request school approval'}
        </button>
        {collectorCredential && <div className="q">
          <strong>Temporary collector credential</strong>
          <p>Share this credential privately with the authorised collector. It is usable only after the school approves it. This credential is shown once.</p>
          <code style={{wordBreak:'break-all'}}>{collectorCredential}</code>
          <button className="ghost" onClick={() => navigator.clipboard.writeText(collectorCredential)}>Copy credential</button>
        </div>}
      </article>
      <h2>My authorised collectors</h2>
      {!loading && collectors.length === 0 && <p>No collector authorisations have been requested.</p>}
      {collectors.map((item) => (
        <article className="q" key={item.authorization_id}>
          <p className="meta">{item.school_name} · {item.child_name || 'Child'}</p>
          <h3>{item.collector_name || item.collector_reads_user_id}</h3>
          <p>Status: <strong>{item.status === 'pending_school' ? 'Awaiting school approval' : item.status}</strong></p>
          <p className="meta">Valid until {item.valid_until ? new Date(item.valid_until).toLocaleString('en-NG') : '—'} · {item.uses} of {item.max_uses} collections used</p>
          {(item.status === 'pending_school' || item.status === 'active') && (
            <button className="ghost" disabled={busyId !== null} onClick={() => revokeCollector(item)}>
              {busyId === item.authorization_id ? 'Revoking…' : 'Revoke permission'}
            </button>
          )}
        </article>
      ))}
      {readsIdentity && <article className="q">
        <h2>Your READS family identity</h2>
        <p><strong>READS User ID:</strong> {readsIdentity.reads_user_id}</p>
        <p><strong>Family card:</strong> {readsIdentity.family_card_number}</p>
        <p className="meta">Your family card is linked to children authorised at each participating school. Set or change your PIN and view the digital QR card from My READS ID in SAGE.</p>
      </article>}
      <h2>School report cards</h2>
      {!loading && reportCards.length === 0 && <p>No published school report cards are available for your linked children yet.</p>}
      {reportCards.length > 0 && <button className="ghost" onClick={() => window.print()}>Print / Save report cards as PDF</button>}
      {reportCards.map((report) => {
        const card = report.snapshot || {}
        const colour = card.primary_colour || '#4b267d'
        return (
          <article className="q" key={report.id} style={{ borderTop: '4px solid ' + colour }}>
            <p className="meta">{card.school_name || 'School report'} · {card.class_name || ''}</p>
            <h2>{card.learner_name || 'Student'} · {card.term || 'Term'} · {card.academic_session || ''}</h2>
            {card.school_address && <p className="meta">{card.school_address}</p>}
            <div style={{ overflowX: 'auto' }}>
              <table style={{ width: '100%', borderCollapse: 'collapse', textAlign: 'left' }}>
                <thead><tr>{['Subject', 'Average', 'Grade', 'Remark'].map(label => <th key={label} style={{ padding: 8, borderBottom: '1px solid #e8e1ef' }}>{label}</th>)}</tr></thead>
                <tbody>{(card.subjects || []).map(item => (
                  <tr key={item.subject}>
                    <td style={{ padding: 8, borderBottom: '1px solid #f0edf3' }}>{item.subject}</td>
                    <td style={{ padding: 8, borderBottom: '1px solid #f0edf3' }}>{Number(item.average_score).toFixed(1)}%</td>
                    <td style={{ padding: 8, borderBottom: '1px solid #f0edf3', color: colour, fontWeight: 700 }}>{item.grade}</td>
                    <td style={{ padding: 8, borderBottom: '1px solid #f0edf3' }}>{item.remark}</td>
                  </tr>
                ))}</tbody>
              </table>
            </div>
            <p><strong>Overall average:</strong> {card.overall_average == null ? '—' : Number(card.overall_average).toFixed(1) + '%'}{card.overall_grade?.grade ? ' · ' + card.overall_grade.grade : ''}</p>
            {card.display?.show_attendance && card.attendance && <p><strong>Attendance:</strong> {card.attendance}</p>}
            {card.display?.show_class_position && card.class_position && <p><strong>Class position:</strong> {card.class_position}</p>}
            {card.display?.show_teacher_comment && card.teacher_comment && <p><strong>Teacher's comment:</strong> {card.teacher_comment}</p>}
            {card.display?.show_principal_comment && card.principal_comment && <p><strong>Principal's comment:</strong> {card.principal_comment}</p>}
            {card.display?.show_behaviour && card.behaviour && Object.entries(card.behaviour).map(([key, value]) => <p key={key}><strong>{key}:</strong> {value}</p>)}
            {card.display?.show_skills && card.skills && Object.entries(card.skills).map(([key, value]) => <p key={key}><strong>{key}:</strong> {value}</p>)}
            {card.custom_fields && Object.entries(card.custom_fields).filter(([, value]) => value).map(([key, value]) => <p key={key}><strong>{key}:</strong> {value}</p>)}
            {card.display?.show_next_term_begins && card.next_term_begins && <p><strong>Next term begins:</strong> {card.next_term_begins}</p>}
            <p className="meta">Published {date(report.published_at)}. Only school-published results for actively linked children are shown.</p>
          </article>
        )
      })}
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
