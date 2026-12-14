import os
import hmac
import hashlib
from typing import Optional, List, Dict, Any
from fastapi import FastAPI, HTTPException, Request, Header, BackgroundTasks, status, Body
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from app.reviewer import review_pull_request
from app.autofix import autofix_pull_request
from app.pr_chat import handle_pr_review_comment, handle_pr_issue_comment
from app.ai_service import generate_chat_reply
from app.config import GITHUB_WEBHOOK_SECRET, GITHUB_TOKEN
import app.config as app_config
from app.github_service import (
    get_authenticated_user,
    list_user_repositories,
    reply_to_review_comment,
    get_review_comment_thread,
)

app = FastAPI(
    title="AI Code Review Bot API",
    description="Automated AI code review bot for GitHub Pull Requests powered by Google Gemini",
    version="1.0.0"
)

# Enable CORS for cross-origin requests
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Static files setup
static_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "static")
if os.path.exists(static_dir):
    app.mount("/static", StaticFiles(directory=static_dir), name="static")

# State for dynamic token and installed repos
STATE: Dict[str, Any] = {
    "token": GITHUB_TOKEN,
    "installed_repos": []
}


def _get_active_token() -> Optional[str]:
    return STATE["token"] or GITHUB_TOKEN


class ConnectRequest(BaseModel):
    token: Optional[str] = None


class InstallRequest(BaseModel):
    repositories: List[str]


class AutoFixRequest(BaseModel):
    owner: str
    repo: str
    pr_number: int


class ChatRequest(BaseModel):
    owner: str
    repo: str
    pr_number: int
    message: str
    filename: Optional[str] = ""
    diff_hunk: Optional[str] = ""
    comment_id: Optional[int] = None


def verify_signature(payload_body: bytes, signature_header: Optional[str]):
    if not GITHUB_WEBHOOK_SECRET:
        return True  # Signature verification disabled if secret is not set

    if not signature_header:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="X-Hub-Signature-256 header is missing"
        )

    hash_type, signature = signature_header.split("=") if "=" in signature_header else ("", "")
    if hash_type != "sha256":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported signature hash algorithm"
        )

    mac = hmac.new(GITHUB_WEBHOOK_SECRET.encode("utf-8"), msg=payload_body, digestmod=hashlib.sha256)
    expected_signature = mac.hexdigest()

    if not hmac.compare_digest(expected_signature, signature):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid webhook signature"
        )
    return True


def _async_review_task(owner: str, repo: str, pr_number: int):
    try:
        print(f"[Webhook Task] Executing review for {owner}/{repo} PR #{pr_number}...")
        result = review_pull_request(owner, repo, pr_number)
        print(f"[Webhook Task] Review complete for {owner}/{repo} PR #{pr_number}: {result.get('status')}")
    except Exception as exc:
        print(f"[Webhook Task Error] Failed to review {owner}/{repo} PR #{pr_number}: {exc}")


def _async_autofix_task(owner: str, repo: str, pr_number: int):
    try:
        token = _get_active_token()
        print(f"[Webhook Task] Executing Self-Healing auto-fix for {owner}/{repo} PR #{pr_number}...")
        result = autofix_pull_request(owner, repo, pr_number, token=token)
        print(f"[Webhook Task] Auto-fix complete for {owner}/{repo} PR #{pr_number}: {result.get('status')}")
    except Exception as exc:
        print(f"[Webhook Task Error] Failed to auto-fix {owner}/{repo} PR #{pr_number}: {exc}")


def _async_pr_chat_task(owner: str, repo: str, pr_number: int, comment_data: dict, is_inline_review: bool):
    try:
        token = _get_active_token()
        comment_id = comment_data.get("id")
        print(f"[Webhook Task] Executing interactive PR chat for {owner}/{repo} PR #{pr_number} comment #{comment_id}...")
        if is_inline_review:
            result = handle_pr_review_comment(owner, repo, pr_number, comment_data, token=token)
        else:
            result = handle_pr_issue_comment(owner, repo, pr_number, comment_data, token=token)
        print(f"[Webhook Task] Interactive PR chat complete for {owner}/{repo} PR #{pr_number}: {result.get('status')}")
    except Exception as exc:
        print(f"[Webhook Task Error] Failed to process interactive PR chat for {owner}/{repo} PR #{pr_number}: {exc}")


@app.get("/")
def home():
    index_path = os.path.join(static_dir, "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return {"message": "AI Code Review Bot API"}


@app.get("/api/info")
def api_info():
    return {
        "status": "online",
        "service": "AI Code Review Bot",
        "engine": "Google Gemini AI"
    }


@app.post("/api/github/connect")
def connect_github(req: ConnectRequest = Body(default=ConnectRequest())):
    if req.token is not None and not req.token.strip():
        raise HTTPException(
            status_code=400,
            detail="GitHub token cannot be empty. Please provide a valid Personal Access Token."
        )
    token = req.token.strip() if req.token else _get_active_token()
    if not token or token.strip() in ("", "your_github_token_here", "your_github_personal_access_token_here"):
        raise HTTPException(
            status_code=400,
            detail="GitHub token missing. Please provide a valid Personal Access Token or configure GITHUB_TOKEN in .env."
        )


    try:
        user_info = get_authenticated_user(token)
        STATE["token"] = token
        # If token was provided, update app_config GITHUB_TOKEN for fallback
        app_config.GITHUB_TOKEN = token
        return {
            "status": "success",
            "connected": True,
            "user": user_info,
            "message": f"Successfully connected as {user_info['login']}"
        }
    except Exception as exc:
        raise HTTPException(status_code=401, detail=f"Failed to authorize with GitHub: {exc}") from exc


@app.get("/api/github/user")
def get_user_profile():
    token = _get_active_token()
    if not token:
        return {"connected": False, "user": None}
    try:
        user_info = get_authenticated_user(token)
        return {"connected": True, "user": user_info}
    except Exception:
        return {"connected": False, "user": None}


@app.get("/api/github/user-repos")
def get_user_repos():
    token = _get_active_token()
    if not token:
        raise HTTPException(status_code=401, detail="GitHub token not connected.")
    try:
        repos = list_user_repositories(token)
        # Mark installed status
        installed_names = set(STATE["installed_repos"])
        for repo in repos:
            repo["installed"] = repo["full_name"] in installed_names
        return {"status": "success", "repositories": repos}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Could not list repositories: {exc}") from exc


@app.post("/api/github/install")
def install_bot(req: InstallRequest):
    if not req.repositories:
        raise HTTPException(status_code=400, detail="Please select at least one repository.")

    # Save to installed repos list
    existing = set(STATE["installed_repos"])
    for repo_name in req.repositories:
        existing.add(repo_name)
    STATE["installed_repos"] = list(existing)

    return {
        "status": "success",
        "installed": True,
        "installed_repositories": STATE["installed_repos"],
        "message": f"AI Code Review Bot successfully installed and enabled for {len(req.repositories)} repository(ies)!"
    }


@app.get("/api/github/status")
def get_bot_status():
    token = _get_active_token()
    user_info = None
    connected = False
    if token:
        try:
            user_info = get_authenticated_user(token)
            connected = True
        except Exception:
            connected = False

    return {
        "connected": connected,
        "user": user_info,
        "installed_repos": STATE["installed_repos"],
        "webhook_url": "/webhook",
        "active_gemini_model": "gemini-2.5-flash"
    }


@app.get("/review")
def review(owner: str, repo: str, pr: int):
    try:
        return review_pull_request(owner, repo, pr)
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Review failed: {exc}") from exc


@app.post("/api/autofix")
def api_autofix(req: AutoFixRequest):
    try:
        token = _get_active_token()
        return autofix_pull_request(req.owner, req.repo, req.pr_number, token=token)
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Auto-fix failed: {exc}") from exc


@app.get("/autofix")
def autofix_get(owner: str, repo: str, pr: int):
    try:
        token = _get_active_token()
        return autofix_pull_request(owner, repo, pr, token=token)
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Auto-fix failed: {exc}") from exc


@app.post("/api/chat")
def api_chat(req: ChatRequest):
    try:
        token = _get_active_token()
        thread_history = []
        if req.comment_id:
            thread_history = get_review_comment_thread(
                owner=req.owner,
                repo_name=req.repo,
                pr_number=req.pr_number,
                comment_id=req.comment_id,
                token=token
            )

        reply = generate_chat_reply(
            user_message=req.message,
            file_path=req.filename or "",
            diff_hunk=req.diff_hunk or "",
            thread_history=thread_history,
            pr_context=f"Pull Request #{req.pr_number} on {req.owner}/{req.repo}"
        )

        reply_id = None
        if req.comment_id:
            bot_reply = f"{reply}\n\n---\n*🤖 AI Code Review Bot (Interactive PR Chat)*"
            reply_obj = reply_to_review_comment(
                owner=req.owner,
                repo_name=req.repo,
                pr_number=req.pr_number,
                comment_id=req.comment_id,
                body=bot_reply,
                token=token
            )
            reply_id = getattr(reply_obj, "id", None)

        return {
            "status": "success",
            "reply": reply,
            "reply_id": reply_id,
            "pr_number": req.pr_number
        }
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Interactive chat failed: {exc}") from exc


@app.post("/webhook")
async def github_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    x_github_event: Optional[str] = Header(None, alias="X-GitHub-Event"),
    x_hub_signature_256: Optional[str] = Header(None, alias="X-Hub-Signature-256"),
):
    body = await request.body()
    verify_signature(body, x_hub_signature_256)

    payload = await request.json()

    if x_github_event == "ping":
        return {"status": "pong", "message": "GitHub Webhook connected successfully!"}

    if x_github_event == "pull_request":
        action = payload.get("action")
        if action in ("opened", "synchronize", "reopened"):
            pr_data = payload.get("pull_request", {})
            repo_data = payload.get("repository", {})
            pr_number = pr_data.get("number")
            owner = repo_data.get("owner", {}).get("login")
            repo_name = repo_data.get("name")

            if owner and repo_name and pr_number:
                background_tasks.add_task(_async_review_task, owner, repo_name, pr_number)
                return {
                    "status": "queued",
                    "action": action,
                    "repository": f"{owner}/{repo_name}",
                    "pr_number": pr_number,
                    "message": f"Code review triggered automatically for PR #{pr_number}"
                }

    # Handle inline PR review comments (Back-and-Forth discussion threads)
    if x_github_event == "pull_request_review_comment":
        action = payload.get("action")
        comment_data = payload.get("comment", {})
        pr_data = payload.get("pull_request", {})
        repo_data = payload.get("repository", {})
        pr_number = pr_data.get("number")
        owner = repo_data.get("owner", {}).get("login")
        repo_name = repo_data.get("name")

        if action == "created" and owner and repo_name and pr_number and comment_data:
            background_tasks.add_task(_async_pr_chat_task, owner, repo_name, pr_number, comment_data, True)
            return {
                "status": "queued",
                "action": "pr_chat",
                "comment_id": comment_data.get("id"),
                "repository": f"{owner}/{repo_name}",
                "pr_number": pr_number,
                "message": f"Interactive PR review thread reply queued for comment #{comment_data.get('id')}"
            }

    # Handle general PR issue comments
    if x_github_event == "issue_comment":
        action = payload.get("action")
        comment_data = payload.get("comment", {})
        comment_body = comment_data.get("body", "").lower()
        if action == "created":
            issue_data = payload.get("issue", {})
            is_pr = "pull_request" in issue_data
            if is_pr:
                pr_number = issue_data.get("number")
                repo_data = payload.get("repository", {})
                owner = repo_data.get("owner", {}).get("login")
                repo_name = repo_data.get("name")

                if owner and repo_name and pr_number:
                    # 1. Self-Healing auto-fix command
                    if any(cmd in comment_body for cmd in ["@ai-review fix", "@ai-bot fix", "@fix", "@ai-review autofix"]):
                        background_tasks.add_task(_async_autofix_task, owner, repo_name, pr_number)
                        return {
                            "status": "queued",
                            "action": "autofix",
                            "comment_trigger": True,
                            "repository": f"{owner}/{repo_name}",
                            "pr_number": pr_number,
                            "message": f"Self-Healing PR auto-fix requested via comment for PR #{pr_number}"
                        }
                    # 2. Re-trigger full code review
                    elif any(cmd in comment_body for cmd in ["@ai-bot review", "@ai-review review", "@ai-review", "@review"]):
                        background_tasks.add_task(_async_review_task, owner, repo_name, pr_number)
                        return {
                            "status": "queued",
                            "action": "review",
                            "comment_trigger": True,
                            "repository": f"{owner}/{repo_name}",
                            "pr_number": pr_number,
                            "message": f"Code review requested via comment for PR #{pr_number}"
                        }
                    # 3. Interactive conversational question on PR
                    elif any(cmd in comment_body for cmd in ["@ai", "@bot"]):
                        background_tasks.add_task(_async_pr_chat_task, owner, repo_name, pr_number, comment_data, False)
                        return {
                            "status": "queued",
                            "action": "pr_chat",
                            "comment_trigger": True,
                            "repository": f"{owner}/{repo_name}",
                            "pr_number": pr_number,
                            "message": f"Interactive PR chat response queued for comment #{comment_data.get('id')}"
                        }

    return {"status": "ignored", "event": x_github_event, "message": "Event action does not require review"}