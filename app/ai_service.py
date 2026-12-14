import json
from google import genai
from google.genai import types
from app.config import GEMINI_API_KEY
from app.prompts import SYSTEM_PROMPT, AUTO_FIX_SYSTEM_PROMPT, PR_CHAT_SYSTEM_PROMPT
from app.models import ReviewResult, PRSummary, InlineComment, PRRating, PRFinding


client = genai.Client(api_key=GEMINI_API_KEY)


def review_code(annotated_diff: str) -> ReviewResult:
    """
    Analyzes Pull Request diffs using Google Gemini 2.5 Flash
    and returns a structured ReviewResult (PRSummary + InlineComments).
    """
    user_prompt = f"""
Please perform a detailed, comprehensive code review on the following annotated Pull Request diff:

```diff
{annotated_diff}
```
"""

    try:
        config = types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            temperature=0.2,
            response_mime_type="application/json",
            response_schema=ReviewResult,
        )

        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=user_prompt,
            config=config,
        )

        # Parse structured output
        if hasattr(response, "parsed") and response.parsed:
            if isinstance(response.parsed, ReviewResult):
                return response.parsed
            if isinstance(response.parsed, dict):
                return ReviewResult.model_validate(response.parsed)

        raw_text = response.text.strip()
        # Fallback parsing if JSON string wrapped in markdown block
        if raw_text.startswith("```json"):
            raw_text = raw_text.split("```json", 1)[1].rsplit("```", 1)[0].strip()
        elif raw_text.startswith("```"):
            raw_text = raw_text.split("```", 1)[1].rsplit("```", 1)[0].strip()

        parsed_json = json.loads(raw_text)
        return ReviewResult.model_validate(parsed_json)

    except Exception as exc:
        print(f"[Warning] Structured Gemini review failed: {exc}. Generating fallback review summary.")
        return ReviewResult(
            summary=PRSummary(
                overview=f"Automated Code Review generated for PR diff. (Note: AI service response fallback due to: {exc})",
                risk_score="MEDIUM",
                rating=PRRating(
                    overall_score=7.5,
                    security_score=8.0,
                    maintainability_score=7.5,
                    performance_score=8.0,
                    verdict="NEEDS_WORK"
                ),
                positive_highlights=["Pull request diff processed and structured."],
                key_findings=[
                    PRFinding(
                        title="AI Analysis Fallback Notice",
                        issue=f"Automated review fallback was triggered due to model capacity or format error: {exc}",
                        solution="Review the changed diff manually or re-trigger automated review once model API is available.",
                        severity="info"
                    )
                ],
                component_changes=["Analyzed provided diff patch."],
                action_plan=["Re-verify diff changes manually or re-run review."]
            ),
            inline_comments=[]
        )


def generate_file_fix(
    filename: str,
    original_content: str,
    suggestions: list,
    pr_context: str = ""
) -> str:
    """
    Applies all code review fixes to the source file using Google Gemini,
    producing the complete, production-ready repaired file content.
    """
    issues_text = ""
    for idx, s in enumerate(suggestions, 1):
        if isinstance(s, dict):
            category = s.get("category", "General")
            line = s.get("line_number", "General")
            title = s.get("title", "")
            desc = s.get("description", "")
            sol = s.get("solution", "")
            code = s.get("suggested_code", "")
        else:
            category = getattr(s, "category", "General")
            line = getattr(s, "line_number", "General")
            title = getattr(s, "title", "")
            desc = getattr(s, "description", getattr(s, "issue", ""))
            sol = getattr(s, "solution", "")
            code = getattr(s, "suggested_code", "")

        issues_text += f"\nIssue #{idx} [{category}] Line {line}: {title}\n"
        issues_text += f"- Problem: {desc}\n"
        if sol:
            issues_text += f"- Solution: {sol}\n"
        if code:
            issues_text += f"- Suggested Code Snippet:\n```\n{code}\n```\n"

    user_prompt = f"""
File to repair: `{filename}`
Context: {pr_context or 'Pull request review feedback'}

Identified Review Suggestions & Fixes:
{issues_text}

Original File Content:
```
{original_content}
```
"""

    try:
        config = types.GenerateContentConfig(
            system_instruction=AUTO_FIX_SYSTEM_PROMPT,
            temperature=0.1,
        )

        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=user_prompt,
            config=config,
        )

        fixed_text = response.text.strip() if response.text else ""

        # Clean markdown code fences if model returned them
        if fixed_text.startswith("```"):
            lines = fixed_text.splitlines()
            if lines and lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].startswith("```"):
                lines = lines[:-1]
            fixed_text = "\n".join(lines).strip()

        if not fixed_text or len(fixed_text) < 5:
            return original_content

        return fixed_text

    except Exception as exc:
        print(f"[Warning] Failed to generate AI file fix for {filename}: {exc}")
        return original_content


def generate_chat_reply(
    user_message: str,
    file_path: str = "",
    diff_hunk: str = "",
    thread_history: list = None,
    pr_context: str = ""
) -> str:
    """
    Generates an interactive, context-aware reply to a developer's question or thread reply.
    """
    history_text = ""
    if thread_history:
        for item in thread_history:
            u = item.get("user", "developer") if isinstance(item, dict) else getattr(item, "user", "developer")
            b = item.get("body", "") if isinstance(item, dict) else getattr(item, "body", "")
            history_text += f"\n- **@{u}**: {b}\n"
    else:
        history_text = "*(No previous comments in this thread)*"

    prompt = f"""
### PR Context:
{pr_context or 'Pull Request review discussion'}

### File:
`{file_path or 'General PR'}`

### Diff Hunk:
```diff
{diff_hunk or 'N/A'}
```

### Conversation Thread History:
{history_text}

### Developer's Latest Message:
"{user_message}"

Please reply directly and conversationally to the developer's message, referencing the code and thread context as appropriate.
"""

    try:
        config = types.GenerateContentConfig(
            system_instruction=PR_CHAT_SYSTEM_PROMPT,
            temperature=0.3,
        )

        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
            config=config,
        )

        reply_text = response.text.strip() if response.text else ""
        if not reply_text:
            return "I reviewed the code context. Could you please clarify your question or specific requirement?"
        return reply_text

    except Exception as exc:
        print(f"[Warning] Failed to generate PR chat reply: {exc}")
        return f"Thanks for your question! I'm currently unable to generate an AI response due to a temporary service error ({exc})."



