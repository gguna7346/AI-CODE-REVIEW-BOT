import unittest
from unittest.mock import patch

from github import GithubException

from app import github_service


class GithubServiceValidation(unittest.TestCase):
    @patch("app.github_service.github_client.get_repo")
    def test_get_repo_reports_invalid_github_credentials_cleanly(self, mock_get_repo):
        mock_get_repo.side_effect = GithubException(401, {"message": "Bad credentials"})

        with self.assertRaisesRegex(RuntimeError, "GitHub authentication failed|GITHUB_TOKEN"):
            github_service.get_repo("gguna7346", "Langchain-Dynamic-Prompt-Engine")


if __name__ == "__main__":
    unittest.main()
