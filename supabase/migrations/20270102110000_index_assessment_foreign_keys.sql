-- Add targeted indexes for assessment and learner-subject foreign-key joins.
-- Each index covers a currently unindexed FK; existing indexes are retained.

CREATE INDEX IF NOT EXISTS attempt_questions_question_id_idx
  ON public.attempt_questions (question_id);

CREATE INDEX IF NOT EXISTS attempt_questions_selected_option_question_idx
  ON public.attempt_questions (selected_option_id, question_id);

CREATE INDEX IF NOT EXISTS attempts_topic_id_idx
  ON public.attempts (topic_id);

CREATE INDEX IF NOT EXISTS user_subjects_subject_id_idx
  ON public.user_subjects (subject_id);

CREATE INDEX IF NOT EXISTS points_ledger_attempt_id_idx
  ON public.points_ledger (attempt_id);

CREATE INDEX IF NOT EXISTS points_ledger_topic_id_idx
  ON public.points_ledger (topic_id);

CREATE INDEX IF NOT EXISTS questions_created_by_idx
  ON public.questions (created_by);

CREATE INDEX IF NOT EXISTS questions_subject_id_idx
  ON public.questions (subject_id);

CREATE INDEX IF NOT EXISTS questions_topic_subject_idx
  ON public.questions (topic_id, subject_id);
