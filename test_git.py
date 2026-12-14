from app.github_service import get_changed_files


OWNER = "gguna7346"
REPO = "AI-PLACEMENT-AGWNT"
PR_NUMBER = 1


if __name__ == "__main__":
    files = get_changed_files(
        OWNER,
        REPO,
        PR_NUMBER
    )

    print("Changed files:")
    print("============================")

    for file in files:
        print("\nFilename:", file.filename)
        print("Status:", file.status)
        print("Changes:", file.changes)
        print("Additions:", file.additions)
        print("Deletions:", file.deletions)
        print("\nPatch:")
        print(file.patch)