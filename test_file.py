from app.github_service import (
    get_pull_request,
    get_file_contents
)

OWNER = "gguna7346"
REPO = "AI-PLACEMENT-AGWNT"
PR_NUMBER = 1

pr = get_pull_request(OWNER, REPO, PR_NUMBER)

for file in pr.get_files():

    print("="*50)
    print(file.filename)

    code = get_file_contents(
        OWNER,
        REPO,
        file.filename,
        pr.head.sha
    )

    print(code)