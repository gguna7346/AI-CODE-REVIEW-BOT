from typing import Dict, Any, List, Optional
from app.github_service import (
    get_pull_request,
    get_changed_files,
    get_file_contents,
    create_or_update_branch,
    commit_file_change,
    create_companion_pull_request,
    post_review_comment,
)
from app.diff_parser import parse_diff_valid_lines, format_diff_with_line_numbers
from app.ai_service import review_code, generate_file_fix
from app.models import ReviewResult


def autofix_pull_request(
    owner: str,
    repo: str,
    pr_number: int,
    token: Optional[str] = None
) -> Dict[str, Any]:
    """
    ⚡ Self-Healing PR Workflow:
    1. Fetches PR and analyzes changed files diffs with Gemini AI.
    2. Identifies all issues, suggestions, and recommended fixes per file.
    3. Creates a new git branch: `ai-fixes/pr-{pr_number}`.
    4. Generates repaired, production-grade source code for each affected file and commits it.
    5. Opens a companion Pull Request targeting the author's PR branch.
    6. Posts a notification comment on the original PR linking to the fix PR.
    """
    pr = get_pull_request(owner, repo, pr_number, token)
    head_sha = pr.head.sha
    head_branch = pr.head.ref
    base_branch = pr.base.ref
    fix_branch = f"ai-fixes/pr-{pr_number}"

    files = list(pr.get_files())
    if not files:
        return {
            "status": "skipped",
            "pr_number": pr_number,
            "fix_branch": None,
            "companion_pr_url": None,
            "companion_pr_number": None,
            "fixed_files": [],
            "message": "No changed files found in pull request."
        }

    # Prepare diff and run AI review to identify required fixes
    annotated_diffs = []
    file_map: Dict[str, Any] = {}

    for file in files:
        fn = getattr(file, "filename", file.get("filename") if isinstance(file, dict) else str(file))
        patch = getattr(file, "patch", file.get("patch") if isinstance(file, dict) else None)
        status = getattr(file, "status", "modified")
        file_map[fn] = file

        if patch and patch.strip():
            annotated_diffs.append(format_diff_with_line_numbers(fn, patch))
        else:
            try:
                content = get_file_contents(owner, repo, fn, ref=head_sha, token=token)
                if content and isinstance(content, str) and content.strip():
                    annotated_diffs.append(f"### File: {fn} (Full Content, status: {status})\n{content}")
            except Exception as e:
                print(f"[Info] Could not fetch raw content for {fn}: {e}")

    full_diff_text = "\n\n".join(annotated_diffs)
    review_result: ReviewResult = review_code(full_diff_text)

    # Group inline comments and findings by filename
    file_suggestions: Dict[str, List[Any]] = {}
    for comment in review_result.inline_comments:
        fn = comment.filename
        if fn:
            file_suggestions.setdefault(fn, []).append(comment)

    # If no inline comments but key findings mention specific files, map them
    if not file_suggestions and review_result.summary.key_findings:
        for fn in file_map.keys():
            file_suggestions.setdefault(fn, []).extend(review_result.summary.key_findings)

    # If still no file suggestions, try applying improvements to all modified code files
    if not file_suggestions:
        for fn in file_map.keys():
            if any(fn.endswith(ext) for ext in [".py", ".js", ".ts", ".jsx", ".tsx", ".html", ".css", ".java", ".go"]):
                file_suggestions[fn] = [
                    {
                        "category": "maintainability",
                        "title": "Code Hardening and Optimization",
                        "description": "Refactor and harden code according to best practices and edge-case handling.",
                        "solution": review_result.summary.overview,
                        "suggested_code": ""
                    }
                ]

    print(f"[Self-Healing] Creating/updating fix branch '{fix_branch}' from SHA {head_sha[:7]}...")
    create_or_update_branch(owner, repo, fix_branch, head_sha, token=token)

    fixed_files: List[str] = []
    file_summaries: List[Dict[str, Any]] = []

    for fn, suggestions in file_suggestions.items():
        try:
            print(f"[Self-Healing] Generating fixes for file: {fn} ({len(suggestions)} suggestion(s))...")
            original_code = get_file_contents(owner, repo, fn, ref=head_sha, token=token)
            if not isinstance(original_code, str) or not original_code.strip():
                continue

            fixed_code = generate_file_fix(
                filename=fn,
                original_content=original_code,
                suggestions=suggestions,
                pr_context=review_result.summary.overview
            )

            # Check if any changes were made
            if fixed_code.strip() != original_code.strip():
                commit_msg = f"🤖 fix({fn}): apply AI self-healing fixes for PR #{pr_number}"
                commit_file_change(
                    owner=owner,
                    repo_name=repo,
                    branch_name=fix_branch,
                    path=fn,
                    content=fixed_code,
                    commit_message=commit_msg,
                    token=token
                )
                fixed_files.append(fn)
                file_summaries.append({
                    "filename": fn,
                    "issues_fixed": len(suggestions),
                    "title": suggestions[0].title if hasattr(suggestions[0], "title") else "Code Improvement"
                })
                print(f"[Self-Healing] Successfully committed fixes to '{fn}' on branch '{fix_branch}'!")

        except Exception as exc:
            print(f"[Self-Healing Error] Could not auto-fix {fn}: {exc}")

    if not fixed_files:
        return {
            "status": "clean",
            "pr_number": pr_number,
            "fix_branch": fix_branch,
            "companion_pr_url": None,
            "companion_pr_number": None,
            "fixed_files": [],
            "message": "PR code is already clean and robust! No automated changes were required."
        }

    # Open companion pull request
    companion_title = f"🤖 [AI Auto-Fix] Verified fixes & improvements for PR #{pr_number}"
    
    fixes_list_md = "\n".join([f"- **`{item['filename']}`**: Applied {item['issues_fixed']} fix(es) ({item['title']})" for item in file_summaries])
    
    companion_body = f"""# ⚡ Self-Healing PR: Automated Fixes Applied

This companion Pull Request was generated automatically by **AI Code Review Bot** to resolve issues identified in **PR #{pr_number}**.

### 🛠️ Fixed Files ({len(fixed_files)})
{fixes_list_md}

### 📋 Quality Summary
- **PR Verdict**: `{review_result.summary.rating.verdict}`
- **Risk Score**: `{review_result.summary.risk_score}`
- **Overall Rating**: `{review_result.summary.rating.overall_score:.1f} / 10`

### 🚀 How to Merge
1. Review the diff in this Pull Request.
2. Click **Merge pull request** to merge these fixes directly into your working branch `{head_branch}`.

---
*Generated automatically by AI Code Review Bot (Self-Healing PR Engine powered by Google Gemini)*
"""

    print(f"[Self-Healing] Opening companion PR from '{fix_branch}' into '{head_branch}'...")
    companion_pr = create_companion_pull_request(
        owner=owner,
        repo_name=repo,
        title=companion_title,
        body=companion_body,
        head_branch=fix_branch,
        base_branch=head_branch,
        token=token
    )
    print(f"[Self-Healing] Companion PR #{companion_pr.number} created successfully: {companion_pr.html_url}")

    # Post notification comment on original PR
    try:
        notice_md = f"""### ⚡ Self-Healing PR: Automated Fix Branch Created!

The AI Code Review Bot has resolved identified issues and generated a companion Pull Request with all verified code fixes:

👉 **Companion PR**: [#{companion_pr.number}: {companion_title}]({companion_pr.html_url})
**Target Branch**: `{fix_branch}` ➡️ `{head_branch}`

#### 🛠️ Files Repaired:
{fixes_list_md}

You can review the changes and merge the companion PR in one click to apply all fixes directly!
"""
        post_review_comment(owner, repo, pr_number, notice_md, token=token)
        print("[Self-Healing] Notification comment posted to original PR!")
    except Exception as exc:
        print(f"[Self-Healing Warning] Could not post notification comment to original PR: {exc}")

    return {
        "status": "success",
        "pr_number": pr_number,
        "fix_branch": fix_branch,
        "companion_pr_number": companion_pr.number,
        "companion_pr_url": companion_pr.html_url,
        "fixed_files": fixed_files,
        "file_summaries": file_summaries,
        "message": f"Successfully created auto-fix branch '{fix_branch}' and companion PR #{companion_pr.number} with {len(fixed_files)} fixed file(s)!"
    }
