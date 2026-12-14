from typing import List, Optional, Union
from pydantic import BaseModel, Field


class InlineComment(BaseModel):
    filename: str = Field(..., description="Relative file path being reviewed")
    line_number: Optional[int] = Field(
        None, description="Target line number in the new file where the issue/suggestion occurs"
    )
    category: str = Field(
        ...,
        description="Category: 'bug', 'security', 'performance', 'style', or 'maintainability'"
    )
    severity: str = Field(
        ...,
        description="Severity level: 'critical', 'warning', or 'info'"
    )
    title: str = Field(..., description="Short title describing the issue")
    description: str = Field(..., description="Detailed explanation of the issue or problem")
    solution: Optional[str] = Field(
        None, description="Clear, step-by-step instructions on how to fix this issue"
    )
    suggested_code: Optional[str] = Field(
        None, description="Optional proposed refactored code replacement snippet"
    )


class PRRating(BaseModel):
    overall_score: float = Field(
        8.0, description="Overall code quality score out of 10.0 (e.g. 8.5)"
    )
    security_score: float = Field(
        8.5, description="Security quality score out of 10.0"
    )
    maintainability_score: float = Field(
        8.0, description="Maintainability and readability score out of 10.0"
    )
    performance_score: float = Field(
        8.5, description="Performance and efficiency score out of 10.0"
    )
    verdict: str = Field(
        "NEEDS_WORK",
        description="Final recommendation verdict: 'APPROVE', 'NEEDS_WORK', or 'REJECT'"
    )


class PRFinding(BaseModel):
    title: str = Field(..., description="Short finding title")
    issue: str = Field(..., description="Detailed description of problem, defect, or vulnerability")
    solution: str = Field(..., description="Step-by-step solution to fix this specific issue")
    suggested_code: Optional[str] = Field(
        None, description="Code replacement or refactored snippet solving the issue"
    )
    severity: str = Field(
        "warning", description="Severity level: 'critical', 'warning', or 'info'"
    )


class PRSummary(BaseModel):
    overview: str = Field(
        ..., description="Comprehensive, user-understandable overview of PR changes, scope, and impact"
    )
    risk_score: str = Field(
        ...,
        description="Overall risk level of the PR: 'LOW', 'MEDIUM', or 'HIGH'"
    )
    rating: PRRating = Field(
        default_factory=PRRating,
        description="Detailed numerical code quality ratings out of 10.0 and verdict"
    )
    positive_highlights: List[str] = Field(
        default_factory=list,
        description="List of positive engineering practices and things done well in this PR"
    )
    key_findings: List[Union[PRFinding, str]] = Field(
        default_factory=list,
        description="Key findings containing identified problems and step-by-step solutions to fix them"
    )
    component_changes: List[str] = Field(
        default_factory=list, description="Bullet list summarizing changes by module/file"
    )
    action_plan: List[str] = Field(
        default_factory=list,
        description="Step-by-step checklist of actionable fixes recommended before merging"
    )


class ReviewResult(BaseModel):
    summary: PRSummary = Field(..., description="Overall PR summary, rating, and risk assessment")
    inline_comments: List[InlineComment] = Field(
        default_factory=list, description="List of specific line-level issues, solutions, and code suggestions"
    )

