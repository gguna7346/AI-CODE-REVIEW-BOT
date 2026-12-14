import unittest
from app.models import ReviewResult, PRSummary, InlineComment, PRRating, PRFinding
from app.reviewer import format_review_summary_markdown


class TestReviewerFormatting(unittest.TestCase):
    def test_format_review_summary_markdown(self):
        sample_result = ReviewResult(
            summary=PRSummary(
                overview="Adds user authentication and JWT validation logic with comprehensive token security controls.",
                risk_score="MEDIUM",
                rating=PRRating(
                    overall_score=7.5,
                    security_score=6.0,
                    maintainability_score=8.0,
                    performance_score=8.5,
                    verdict="NEEDS_WORK"
                ),
                positive_highlights=[
                    "Clean function structure and clear separation of concerns in auth service."
                ],
                key_findings=[
                    PRFinding(
                        title="Hardcoded JWT Secret Key",
                        issue="Hardcoded JWT secret in auth service exposes sensitive secret to version control.",
                        solution="Load the secret dynamically from environment variables using os.getenv('JWT_SECRET').",
                        suggested_code="secret_key = os.getenv('JWT_SECRET')",
                        severity="critical"
                    )
                ],
                component_changes=[
                    "app/auth.py: Added token decode function.",
                    "app/config.py: Added JWT settings."
                ],
                action_plan=[
                    "Replace hardcoded JWT secret with environment variable configuration."
                ]
            ),
            inline_comments=[
                InlineComment(
                    filename="app/auth.py",
                    line_number=24,
                    category="security",
                    severity="critical",
                    title="Hardcoded JWT Secret",
                    description="Never hardcode secret keys in source code.",
                    solution="Fetch secret from environment variable using os.getenv('JWT_SECRET').",
                    suggested_code="secret_key = os.getenv('JWT_SECRET')"
                )
            ]
        )

        md = format_review_summary_markdown(sample_result)
        self.assertIn("# 🤖 AI Code Review Overview", md)
        self.assertIn("🟡 **Medium Risk**", md)
        self.assertIn("Overall Code Rating", md)
        self.assertIn("7.5 / 10", md)
        self.assertIn("NEEDS WORK", md)
        self.assertIn("Hardcoded JWT Secret Key", md)
        self.assertIn("Solution", md)
        self.assertIn("Recommended Action Plan & Fix Checklist", md)
        self.assertIn("app/auth.py (L24): Hardcoded JWT Secret", md)
        self.assertIn("secret_key = os.getenv('JWT_SECRET')", md)


if __name__ == "__main__":
    unittest.main()