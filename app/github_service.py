from typing import List, Dict, Any, Optional
from github import Github, GithubException
from app.config import GITHUB_TOKEN


def get_github_client(token: Optional[str] = None) -> Github:
    if token is None and github_client is not None:
        return github_client
    t = token or GITHUB_TOKEN
    if not t or t.strip() in ("", "your_github_token_here", "your_github_personal_access_token_here"):
        raise RuntimeError("GitHub token is not configured. Please connect your GitHub account.")
    return Github(t)


github_client = Github(GITHUB_TOKEN) if GITHUB_TOKEN else Github("placeholder_token")



def _handle_github_error(action: str, exc: GithubException):
    status = getattr(exc, "status", None)
    data = getattr(exc, "data", {}) or {}
    message = data.get("message") if isinstance(data, dict) else str(data)

    if status == 401:
        raise RuntimeError(
            "GitHub authentication failed. Please verify that GITHUB_TOKEN is valid and has access to the repository."
        ) from exc

    if status == 403:
        raise RuntimeError(
            f"GitHub permission denied (403) while {action}. "
            "Please ensure GITHUB_TOKEN has 'Pull requests: Read & write' and 'Issues: Read & write' permissions."
        ) from exc

    if status == 404:
        raise RuntimeError(
            f"GitHub {action} not found. Please verify the repository name and pull request number."
        ) from exc

    detail = message or str(exc)
    raise RuntimeError(f"GitHub API error while {action}: {detail}") from exc


def get_authenticated_user(token: Optional[str] = None) -> Dict[str, Any]:
    client = get_github_client(token)
    try:
        user = client.get_user()
        return {
            "login": user.login,
            "name": user.name or user.login,
            "avatar_url": user.avatar_url,
            "html_url": user.html_url,
            "public_repos": getattr(user, "public_repos", 0),
            "type": getattr(user, "type", "User"),
        }
    except GithubException as exc:
        _handle_github_error("fetching authenticated user", exc)


def list_user_repositories(token: Optional[str] = None) -> List[Dict[str, Any]]:
    client = get_github_client(token)
    try:
        user = client.get_user()
        repos = user.get_repos(sort="updated", direction="desc")
        repo_list = []
        # Limit to top 50 active repos for optimal performance
        count = 0
        for r in repos:
            repo_list.append({
                "id": r.id,
                "name": r.name,
                "full_name": r.full_name,
                "owner": r.owner.login,
                "private": r.private,
                "html_url": r.html_url,
                "description": r.description or "",
                "stars": getattr(r, "stargazers_count", 0),
                "language": r.language or "Code",
                "default_branch": r.default_branch or "main",
            })
            count += 1
            if count >= 50:
                break
        return repo_list
    except GithubException as exc:
        _handle_github_error("fetching user repositories", exc)


def get_repo(owner: str, repo_name: str, token: Optional[str] = None):
    try:
        client = get_github_client(token)
        if "/" in repo_name:
            return client.get_repo(repo_name)
        return client.get_repo(f"{owner}/{repo_name}")
    except GithubException as exc:
        _handle_github_error("fetching repository", exc)


def get_pull_request(owner: str, repo_name: str, pr_number: int, token: Optional[str] = None):
    try:
        repo = get_repo(owner, repo_name, token)
        return repo.get_pull(pr_number)
    except GithubException as exc:
        _handle_github_error("fetching pull request", exc)


def get_changed_files(owner: str, repo_name: str, pr_number: int, token: Optional[str] = None):
    try:
        pr = get_pull_request(owner, repo_name, pr_number, token)
        return list(pr.get_files())
    except GithubException as exc:
        _handle_github_error("fetching changed files", exc)


def post_review_comment(
    owner: str,
    repo_name: str,
    pr_number: int,
    comment: str,
    token: Optional[str] = None
):
    try:
        pr = get_pull_request(owner, repo_name, pr_number, token)
        return pr.create_issue_comment(comment)
    except GithubException as exc:
        _handle_github_error("posting review comment", exc)


def create_pull_request_review(
    owner: str,
    repo_name: str,
    pr_number: int,
    body: str,
    event: str = "COMMENT",
    comments: Optional[List[Dict[str, Any]]] = None,
    token: Optional[str] = None
):
    """
    Creates a native GitHub Pull Request Review with an optional summary body
    and inline code comments anchored to specific lines.
    """
    try:
        pr = get_pull_request(owner, repo_name, pr_number, token)
        repo = get_repo(owner, repo_name, token)
        commit = repo.get_commit(pr.head.sha)

        kwargs = {
            "commit": commit,
            "body": body,
            "event": event,
        }

        if comments:
            kwargs["comments"] = comments

        return pr.create_review(**kwargs)
    except GithubException as exc:
        _handle_github_error("creating pull request review", exc)


def get_file_contents(owner: str, repo_name: str, path: str, ref: Optional[str] = None, token: Optional[str] = None):
    try:
        repo = get_repo(owner, repo_name, token)
        content_file = repo.get_contents(path, ref=ref) if ref else repo.get_contents(path)
        if isinstance(content_file, list):
            return [f.decoded_content.decode("utf-8") for f in content_file]
        return content_file.decoded_content.decode("utf-8")
    except GithubException as exc:
        _handle_github_error("fetching file contents", exc)


def create_or_update_branch(
    owner: str,
    repo_name: str,
    branch_name: str,
    base_sha: str,
    token: Optional[str] = None
):
    """
    Creates a new branch pointing to base_sha, or updates it if it already exists.
    """
    repo = get_repo(owner, repo_name, token)
    ref_path = f"heads/{branch_name}"
    try:
        ref = repo.get_git_ref(ref_path)
        ref.edit(sha=base_sha, force=True)
        return ref
    except GithubException as exc:
        if getattr(exc, "status", None) == 404:
            return repo.create_git_ref(ref=f"refs/heads/{branch_name}", sha=base_sha)
        _handle_github_error(f"creating/updating branch '{branch_name}'", exc)


def commit_file_change(
    owner: str,
    repo_name: str,
    branch_name: str,
    path: str,
    content: str,
    commit_message: str,
    token: Optional[str] = None
):
    """
    Updates or creates a file on the specified branch with a commit message.
    """
    repo = get_repo(owner, repo_name, token)
    try:
        existing_file = repo.get_contents(path, ref=branch_name)
        if isinstance(existing_file, list):
            existing_file = existing_file[0]
        return repo.update_file(
            path=path,
            message=commit_message,
            content=content,
            sha=existing_file.sha,
            branch=branch_name
        )
    except GithubException as exc:
        if getattr(exc, "status", None) == 404:
            return repo.create_file(
                path=path,
                message=commit_message,
                content=content,
                branch=branch_name
            )
        _handle_github_error(f"committing file '{path}' to branch '{branch_name}'", exc)


def create_companion_pull_request(
    owner: str,
    repo_name: str,
    title: str,
    body: str,
    head_branch: str,
    base_branch: str,
    token: Optional[str] = None
):
    """
    Creates a companion pull request from head_branch into base_branch,
    or updates an existing open PR if one already exists.
    """
    repo = get_repo(owner, repo_name, token)

    # Check if open PR already exists from head_branch
    try:
        pulls = repo.get_pulls(state="open")
        for p in pulls:
            if p.head.ref == head_branch:
                p.edit(title=title, body=body)
                return p
    except Exception as e:
        print(f"[Info] Error checking existing companion PR: {e}")

    try:
        return repo.create_pull(
            title=title,
            body=body,
            head=head_branch,
            base=base_branch
        )
    except GithubException as exc:
        # Fallback to repo default branch if targeting base_branch fails
        default_b = getattr(repo, "default_branch", "main")
        if base_branch != default_b:
            try:
                return repo.create_pull(
                    title=title,
                    body=body,
                    head=head_branch,
                    base=default_b
                )
            except GithubException:
                pass
        _handle_github_error("creating companion auto-fix pull request", exc)


def reply_to_review_comment(
    owner: str,
    repo_name: str,
    pr_number: int,
    comment_id: int,
    body: str,
    token: Optional[str] = None
):
    """
    Replies directly to a review comment in an inline PR review thread.
    """
    try:
        pr = get_pull_request(owner, repo_name, pr_number, token)
        return pr.create_review_comment_reply(comment_id=comment_id, body=body)
    except GithubException as exc:
        _handle_github_error(f"replying to review comment #{comment_id}", exc)


def get_review_comment_thread(
    owner: str,
    repo_name: str,
    pr_number: int,
    comment_id: int,
    in_reply_to_id: Optional[int] = None,
    token: Optional[str] = None
) -> List[Dict[str, Any]]:
    """
    Fetches the conversation thread history for an inline PR review comment.
    """
    try:
        pr = get_pull_request(owner, repo_name, pr_number, token)
        all_comments = list(pr.get_review_comments())
        root_id = in_reply_to_id or comment_id

        # Root comment has id == root_id, and replies have in_reply_to_id == root_id
        thread_comments = [
            c for c in all_comments
            if c.id == root_id or getattr(c, "in_reply_to_id", None) == root_id
        ]

        thread_comments.sort(key=lambda c: getattr(c, "created_at", None) or c.id)

        return [
            {
                "id": c.id,
                "user": c.user.login if c.user else "user",
                "body": c.body,
                "created_at": str(getattr(c, "created_at", "")),
                "path": getattr(c, "path", ""),
                "diff_hunk": getattr(c, "diff_hunk", "")
            }
            for c in thread_comments
        ]
    except Exception as exc:
        print(f"[Warning] Failed to fetch review comment thread: {exc}")
        return []



