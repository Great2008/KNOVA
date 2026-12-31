import { useEffect, useState } from 'react'
import { api } from './lib.js'

function percent(value) {
  return `${Math.max(0, Math.min(100, Number(value) || 0))}%`
}

export default function Journey({ onPractice }) {
  const [journey, setJourney] = useState(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    let active = true
    api('/me/learning-journey')
      .then(result => { if (active) setJourney(result) })
      .catch(e => { if (active) setError(e.message || 'Could not load your learning journey.') })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [])

  if (loading) return <main><h1>My learning journey</h1><p>Loading your progress…</p></main>

  return (
    <main>
      <section className="hero balance">
        <div>
          <h1>{journey?.summary?.progress_percent ?? 0}%</h1>
          <p>topics practised</p>
        </div>
        <div>
          <strong>{journey?.summary?.completed_topics ?? 0}/{journey?.summary?.topic_count ?? 0}</strong>
          <p>topics completed</p>
        </div>
      </section>
      <h1>My learning journey</h1>
      <p>Track your topic practice, strongest results and what to study next.</p>
      {journey?.recommended_next_topic && (
        <section className="q">
          <p className="meta">YOUR NEXT STEP</p>
          <h2>{journey.recommended_next_topic.name}</h2>
          <p>{journey.recommended_next_topic.subject} · {journey.recommended_next_topic.reason === 'not_practised' ? 'You have not practised this topic yet.' : 'Revisit this topic to strengthen your results.'}</p>
          <button onClick={() => onPractice(journey.recommended_next_topic.topic_id)}>Start recommended practice</button>
        </section>
      )}
      <p role="alert">{error}</p>
      {!error && journey?.subjects?.length === 0 && <p>No published topics are available for your selected subjects yet.</p>}
      {journey?.subjects?.map(subject => (
        <section className="q" key={subject.code}>
          <h2>{subject.name}</h2>
          <div style={{display:'flex',justifyContent:'space-between',gap:12,fontSize:14}}>
            <span>{subject.completed_topics} of {subject.topic_count} topics practised</span>
            <strong>{subject.progress_percent}%</strong>
          </div>
          <progress value={subject.progress_percent} max="100" style={{width:'100%'}} />
          <p className="meta">{subject.accuracy_percent == null ? 'No scored quizzes yet' : `Best-attempt accuracy across practised topics: ${subject.accuracy_percent}%`}</p>
          {subject.topics.map(topic => (
            <div key={topic.topic_id} style={{borderTop:'1px solid #eee9f2',padding:'12px 0'}}>
              <div style={{display:'flex',justifyContent:'space-between',alignItems:'center',gap:10}}>
                <strong>{topic.name}</strong>
                <span className="meta">{topic.completed ? `${topic.accuracy_percent}% best` : 'Not practised'}</span>
              </div>
              <div className="meta">{topic.question_count} published questions · {topic.completed_quizzes} completed quiz{topic.completed_quizzes === 1 ? '' : 'zes'}</div>
              <button className="ghost" onClick={() => onPractice(topic.topic_id)}>Practise this topic</button>
            </div>
          ))}
        </section>
      ))}
    </main>
  )
}
