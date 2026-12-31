import unittest
from datetime import datetime, timezone

from quizzes import build_learning_journey


class LearningJourneyTests(unittest.TestCase):
    def test_builds_subject_and_overall_progress(self):
        rows = [
            {
                "topic_id": 1, "topic_name": "Algebra", "subject_code": "MTH",
                "subject_name": "Mathematics", "question_count": 10,
                "attempt_count": 2, "best_score": 8, "best_max_score": 10,
                "last_practised_at": datetime(2026, 12, 30, tzinfo=timezone.utc),
            },
            {
                "topic_id": 2, "topic_name": "Geometry", "subject_code": "MTH",
                "subject_name": "Mathematics", "question_count": 8,
                "attempt_count": 0, "best_score": None, "best_max_score": None,
                "last_practised_at": None,
            },
            {
                "topic_id": 3, "topic_name": "Mechanics", "subject_code": "PHY",
                "subject_name": "Physics", "question_count": 6,
                "attempt_count": 1, "best_score": 3, "best_max_score": 6,
                "last_practised_at": None,
            },
        ]
        result = build_learning_journey(rows)
        self.assertEqual(result["summary"]["topic_count"], 3)
        self.assertEqual(result["summary"]["completed_topics"], 2)
        self.assertEqual(result["summary"]["progress_percent"], 67)
        maths = next(item for item in result["subjects"] if item["code"] == "MTH")
        self.assertEqual(maths["progress_percent"], 50)
        self.assertEqual(maths["accuracy_percent"], 80)
        self.assertEqual(maths["topics"][0]["accuracy_percent"], 80)

    def test_empty_journey_is_safe(self):
        result = build_learning_journey([])
        self.assertEqual(result["summary"], {
            "topic_count": 0, "completed_topics": 0,
            "progress_percent": 0, "completed_quizzes": 0,
        })
        self.assertEqual(result["subjects"], [])
        self.assertIsNone(result["recommended_next_topic"])

    def test_unattempted_topic_has_no_accuracy(self):
        result = build_learning_journey([{
            "topic_id": 4, "topic_name": "Waves", "subject_code": "PHY",
            "subject_name": "Physics", "question_count": 12,
            "attempt_count": 0, "best_score": None, "best_max_score": None,
            "last_practised_at": None,
        }])
        topic = result["subjects"][0]["topics"][0]
        self.assertFalse(topic["completed"])
        self.assertIsNone(topic["accuracy_percent"])


if __name__ == "__main__":
    unittest.main()
