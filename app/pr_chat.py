from typing import Dict, Any, Optional, List
from app.github_service import (
    get_authenticated_user,
    reply_to_review_comment,
    get_review_comment_thread,
    post_review_comment,
)
from app.ai_service import generate_chat_reply


def should_respond_to_comment(
    comment_body: str,
    author: str,
    bot_login: str,
    in_reply_to_id: Optional[int] = None,
    thread_history: Optional[List[Dict[str, Any]]] = None
) -> bool:
    """
    Determines if the bot should reply to a PR review comment (CodeRabbit behavior).
    Replies if:
    1. Author is NOT the bot itself.
    2. Comment body mentions @ai-review, @ai-bot, @ai, or @review, OR
    3. The comment is a reply in a thread previously participated in by the bot, OR
    4. The comment is an inline review thread reply (in_reply_to_id is present).
    """
    if bot_login and author and author.lower() == bot_login.lower():
        return False

    body_lower = (comment_body or "").lower()

    # Direct mention
    if any(m in body_lower for m in ["@ai-review", "@ai-bot", "@ai", "@review", "@bot"]):
        return True

    # Check if this is a reply in a thread
    if in_reply_to_id:
        if thread_history:
            # Check if bot was an author in the thread
            for c in thread_history:
                u = c.get("user", "").lower()
                if bot_login and u == bot_login.lower():
                    return True
                if "ai code review bot" in c.get("body", "").lower():
                    return True
        # If thread history is empty but in_reply_to_id is set, it's a thread reply
        return True

    return False


def handle_pr_review_comment(
    owner: str,
    repo: str,
    pr_number: int,
    comment_data: Dict[str, Any],
    token: Optional[str] = None
) -> Dict[str, Any]:
    """
    Handles interactive inline review comments (pull_request_review_comment).
    Reads the thread history, diff hunk, and developer query, and posts an intelligent reply in the thread.
    """
    comment_id = comment_data.get("id")
    in_reply_to_id = comment_data.get("in_reply_to_id")
    comment_body = comment_data.get("body", "").strip()
    author = comment_data.get("user", {}).get("login", "")
    path = comment_data.get("path", "")
    diff_hunk = comment_data.get("diff_hunk", "")

    # Identify bot login to prevent self-triggering loops
    bot_login = ""
    try:
        user_info = get_authenticated_user(token)
        bot_login = user_info.get("login", "")
    except Exception as exc:
        print(f"[PR Chat Warning] Could not fetch bot user info: {exc}")

    # Fetch conversation thread history if replying in thread
    thread_history = []
    if in_reply_to_id or comment_id:
        thread_history = get_review_comment_thread(
            owner=owner,
            repo_name=repo,
            pr_number=pr_number,
            comment_id=comment_id,
            in_reply_to_id=in_reply_to_id,
            token=token
        )

    if not should_respond_to_comment(comment_body, author, bot_login, in_reply_to_id, thread_history):
        return {
            "status": "ignored",
            "message": "Comment not addressed to bot or authored by bot."
        }

    print(f"[PR Chat] Generating reply for comment #{comment_id} in {owner}/{repo} PR #{pr_number} by @{author}...")

    reply_content = generate_chat_reply(
        user_message=comment_body,
        file_path=path,
        diff_hunk=diff_hunk,
        thread_history=thread_history,
        pr_context=f"Pull Request #{pr_number} on {owner}/{repo}"
    )

    # Append signature
    bot_reply = f"{reply_content}\n\n---\n*🤖 AI Code Review Bot (Interactive PR Chat)*"

    print(f"[PR Chat] Posting reply to comment #{comment_id}...")
    reply_obj = reply_to_review_comment(
        owner=owner,
        repo_name=repo,
        pr_number=pr_number,
        comment_id=comment_id,
        body=bot_reply,
        token=token
    )

    reply_id = getattr(reply_obj, "id", None)
    print(f"[PR Chat] Successfully posted reply #{reply_id} to comment #{comment_id}!")

    return {
        "status": "replied",
        "comment_id": comment_id,
        "reply_id": reply_id,
        "reply": reply_content,
        "path": path,
        "pr_number": pr_number
    }


def handle_pr_issue_comment(
    owner: str,
    repo: str,
    pr_number: int,
    comment_data: Dict[str, Any],
    token: Optional[str] = None
) -> Dict[str, Any]:
    """
    Handles general PR conversation comments (issue_comment).
    """
    comment_id = comment_data.get("id")
    comment_body = comment_data.get("body", "").strip()
    author = comment_data.get("user", {}).get("login", "")

    bot_login = ""
    try:
        user_info = get_authenticated_user(token)
        bot_login = user_info.get("login", "")
    except Exception:
        pass

    if bot_login and author and author.lower() == bot_login.lower():
        return {"status": "ignored", "message": "Ignored own comment."}

    print(f"[PR Chat] Answering general PR comment #{comment_id} by @{author}...")
    reply_content = generate_chat_reply(
        user_message=comment_body,
        pr_context=f"Pull Request #{pr_number} on {owner}/{repo}"
    )

    bot_reply = f"{reply_content}\n\n---\n*🤖 AI Code Review Bot (Interactive PR Chat)*"
    post_review_comment(owner, repo, pr_number, bot_reply, token=token)

    return {
        "status": "replied",
        "comment_id": comment_id,
        "reply": reply_content,
        "pr_number": pr_number
    }
