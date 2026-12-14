from typing import Dict, Any, List
from app.github_service import (
    get_pull_request,
    get_changed_files,
    post_review_comment,
    create_pull_request_review,
    get_file_contents,
)
from app.diff_parser import parse_diff_valid_lines, format_diff_with_line_numbers
from app.ai_service import review_code
from app.models import ReviewResult, InlineComment, PRSummary, PRRating, PRFinding


def _get_risk_badge(risk_score: str) -> str:
    score = (risk_score or "").upper()
    if score == "HIGH":
        return "🔴 **High Risk**"
    elif score == "MEDIUM":
        return "🟡 **Medium Risk**"
    return "🟢 **Low Risk**"


def _get_category_emoji(category: str) -> str:
    cat = (category or "").lower()
    if "bug" in cat:
        return "🐛 Bug"
    elif "sec" in cat:
        return "🛡️ Security"
    elif "perf" in cat:
        return "⚡ Performance"
    elif "style" in cat:
        return "🎨 Style"
    return "💡 Maintainability"


def _get_star_rating(score: float) -> str:
    score_val = max(0.0, min(10.0, float(score)))
    stars = round(score_val / 2.0)
    stars = max(1, min(5, stars))
    full_stars = "⭐" * stars
    empty_stars = "☆" * (5 - stars)
    return f"{full_stars}{empty_stars} ({score_val:.1f} / 10)"


def _score_indicator(score: float) -> str:
    if score >= 8.5:
        return "🟢 Excellent"
    elif score >= 7.0:
        return "🟡 Good / Minor Adjustments"
    elif score >= 5.0:
        return "🟠 Needs Attention"
    return "🔴 Critical Fixes Required"


def _get_verdict_badge(verdict: str) -> str:
    v = (verdict or "").upper()
    if v == "APPROVE":
        return "🟢 **APPROVED** — *Code quality is high and ready to merge!*"
    elif v == "REJECT":
        return "🔴 **CHANGES REQUESTED** — *Critical issues, bugs, or security flaws detected.*"
    return "⚠️ **NEEDS WORK** — *Minor adjustments or refactoring required before merge.*"


def format_review_summary_markdown(result: ReviewResult) -> str:
    summary = result.summary
    rating = summary.rating or PRRating()
    risk_badge = _get_risk_badge(summary.risk_score)
    star_rating = _get_star_rating(rating.overall_score)
    verdict_badge = _get_verdict_badge(rating.verdict)

    markdown = []
    markdown.append("# 🤖 AI Code Review Overview\n")

    markdown.append(f"### 📊 Overall Code Rating: {star_rating}")
    markdown.append(f"> **Verdict**: {verdict_badge}\n")

    markdown.append("#### 📈 Quality Breakdown")
    markdown.append("| Metric | Score | Assessment |")
    markdown.append("| :--- | :---: | :--- |")
    markdown.append(f"| 🛡️ **Security** | `{rating.security_score:.1f} / 10` | {_score_indicator(rating.security_score)} |")
    markdown.append(f"| 🧹 **Maintainability** | `{rating.maintainability_score:.1f} / 10` | {_score_indicator(rating.maintainability_score)} |")
    markdown.append(f"| ⚡ **Performance** | `{rating.performance_score:.1f} / 10` | {_score_indicator(rating.performance_score)} |")
    markdown.append(f"| 🎯 **Overall Quality** | `{rating.overall_score:.1f} / 10` | {star_rating} |\n")

    markdown.append(f"**Risk Assessment**: {risk_badge}\n")
    markdown.append("---")

    markdown.append("## 📌 Executive Overview & Scope")
    markdown.append(summary.overview)

    if summary.positive_highlights:
        markdown.append("\n### ✨ Positive Highlights (What's Done Well)")
        for highlight in summary.positive_highlights:
            markdown.append(f"- {highlight}")

    if summary.key_findings:
        markdown.append("\n## 🚨 Key Findings & Solutions")
        for idx, finding in enumerate(summary.key_findings, start=1):
            if isinstance(finding, PRFinding):
                sev_icon = "🔴" if finding.severity.lower() == "critical" else "🟡" if finding.severity.lower() == "warning" else "🔵"
                markdown.append(f"\n### {idx}. {sev_icon} {finding.title}")
                markdown.append(f"- **Problem**: {finding.issue}")
                markdown.append(f"- **Solution**: {finding.solution}")
                if finding.suggested_code:
                    markdown.append(f"\n```python\n# Recommended Fix Code\n{finding.suggested_code}\n```")
            else:
                markdown.append(f"- {finding}")

    if summary.component_changes:
        markdown.append("\n## 📦 Component Walkthrough & File Breakdown")
        for change in summary.component_changes:
            markdown.append(f"- {change}")

    if summary.action_plan:
        markdown.append("\n## 🔧 Recommended Action Plan & Fix Checklist")
        for item in summary.action_plan:
            markdown.append(f"- [ ] {item}")

    if result.inline_comments:
        markdown.append("\n## 🔍 Line-by-Line Code Issues & Fix Solutions")
        for idx, comment in enumerate(result.inline_comments, start=1):
            cat_label = _get_category_emoji(comment.category)
            line_str = f"L{comment.line_number}" if comment.line_number else "General"
            
            markdown.append(
                f"<details>\n"
                f"<summary><b>[{cat_label}] {comment.filename} ({line_str}): {comment.title}</b></summary>\n\n"
                f"**Severity**: `{comment.severity.upper()}`  \n"
                f"**Issue Description**: {comment.description}\n"
            )

            if comment.solution:
                markdown.append(f"**How to Fix**: {comment.solution}\n")

            if comment.suggested_code:
                markdown.append(
                    f"\n```python\n# Suggested Code Fix\n{comment.suggested_code}\n```\n"
                )

            markdown.append("</details>\n")

    else:
        markdown.append("\n### ✨ No Critical Line Issues Found")
        markdown.append("Clean implementation! No major inline bugs or security flaws detected.")

    markdown.append("\n---")
    markdown.append("*Generated automatically using AI Code Review Bot (powered by Google Gemini)*")

    return "\n".join(markdown)


def review_pull_request(owner: str, repo: str, pr_number: int) -> Dict[str, Any]:
    """
    Executes a complete CodeRabbit-style PR code review for the specified repository and PR.
    """
    pr = get_pull_request(owner, repo, pr_number)
    files = list(pr.get_files())

    if not files:
        return {
            "status": "skipped",
            "message": "No changed files found in pull request.",
            "review": None
        }

    annotated_diffs = []
    file_valid_lines: Dict[str, set] = {}

    for file in files:
        filename = getattr(file, "filename", file.get("filename") if isinstance(file, dict) else str(file))
        patch = getattr(file, "patch", file.get("patch") if isinstance(file, dict) else None)
        status = getattr(file, "status", "modified")

        if patch and patch.strip():
            annotated_diffs.append(format_diff_with_line_numbers(filename, patch))
            file_valid_lines[filename] = parse_diff_valid_lines(patch)
        else:
            # Fallback for newly added files or missing diff patches
            try:
                content = get_file_contents(owner, repo, filename, pr.head.sha)
                if content and content.strip():
                    annotated_diffs.append(f"### File: {filename} (Full Content, status: {status})\n{content}")
            except Exception as e:
                print(f"[Info] Could not fetch raw content for {filename}: {e}")

    full_diff_text = "\n\n".join(annotated_diffs)

    print(f"Sending PR #{pr_number} ({len(files)} files) diff to Gemini AI...")
    review_result: ReviewResult = review_code(full_diff_text)
    print("Gemini review successfully generated.")

    summary_markdown = format_review_summary_markdown(review_result)

    # Prepare inline review comments for GitHub
    github_inline_comments: List[Dict[str, Any]] = []

    for comment in review_result.inline_comments:
        fn = comment.filename
        line = comment.line_number

        # Validate line number against parsed diff hunk lines
        valid_lines_set = file_valid_lines.get(fn, set())
        if fn in file_valid_lines and line and (line in valid_lines_set or len(valid_lines_set) == 0):
            comment_body = (
                f"**{_get_category_emoji(comment.category)}: {comment.title}**  \n"
                f"**Severity**: `{comment.severity.upper()}`  \n\n"
                f"**Issue**: {comment.description}"
            )
            if comment.solution:
                comment_body += f"\n\n**How to Fix**: {comment.solution}"
            if comment.suggested_code:
                comment_body += f"\n\n```python\n# Suggested Code Fix\n{comment.suggested_code}\n```"

            github_inline_comments.append({
                "path": fn,
                "line": line,
                "body": comment_body
            })

    # Try posting native GitHub PR Review with inline comments
    posted_native = False
    try:
        print(f"Posting GitHub PR Review with {len(github_inline_comments)} inline comments...")
        event_type = "REQUEST_CHANGES" if review_result.summary.risk_score.upper() == "HIGH" else "COMMENT"
        create_pull_request_review(
            owner=owner,
            repo_name=repo,
            pr_number=pr_number,
            body=summary_markdown,
            event=event_type,
            comments=github_inline_comments if github_inline_comments else None
        )
        posted_native = True
        print("Native PR Review posted successfully!")
    except Exception as exc:
        print(f"[Warning] Failed to post native review with inline comments: {exc}")
        print("Falling back to posting top-level issue comment...")
        try:
            post_review_comment(owner, repo, pr_number, summary_markdown)
            print("Fallback review comment posted successfully!")
        except Exception as fallback_exc:
            print(f"[Error] Failed to post fallback review comment: {fallback_exc}")

    return {
        "status": "success",
        "posted_native": posted_native,
        "review_result": review_result.model_dump(),
        "summary_markdown": summary_markdown
    }