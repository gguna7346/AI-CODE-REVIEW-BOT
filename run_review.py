import os
import sys
from dotenv import load_dotenv
from app.reviewer import review_pull_request

load_dotenv()

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass


def main():
    print("==========================================")
    print(" 🤖 AI CODE REVIEW BOT ENGINE ")
    print("==========================================")

    github_repo = os.getenv("GITHUB_REPOSITORY")
    pr_num_str = os.getenv("PR_NUMBER")

    if not github_repo or "/" not in github_repo:
        print("[Error] GITHUB_REPOSITORY environment variable missing or invalid (expected 'owner/repo').")
        sys.exit(1)

    if not pr_num_str or not pr_num_str.isdigit():
        print("[Error] PR_NUMBER environment variable missing or invalid (expected integer like '1').")
        sys.exit(1)

    owner, repo = github_repo.split("/", 1)
    pr_number = int(pr_num_str)

    print(f"Target Repository: {owner}/{repo}")
    print(f"Target Pull Request: #{pr_number}\n")

    try:
        result = review_pull_request(owner, repo, pr_number)
        print("\n==========================================")
        print("REVIEW SUMMARY GENERATED:")
        print("==========================================")
        if result.get("summary_markdown"):
            print(result["summary_markdown"])
        print("\nReview execution complete.")
    except Exception as exc:
        print(f"\n[Fatal Error] Review failed: {exc}")
        sys.exit(1)


if __name__ == "__main__":
    main()