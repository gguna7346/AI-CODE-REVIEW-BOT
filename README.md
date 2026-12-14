# 🤖 AI Code Review Bot (Powered by Google Gemini)

An automated AI-powered Pull Request code reviewer built with **FastAPI**, **Google Gemini AI**, and **PyGithub**. It automatically listens to GitHub Pull Request events, fetches changed code diffs, analyzes the code with Gemini AI, and posts line-anchored code reviews directly to your GitHub PR.

---

## 🔄 Complete Workflow

```
User opens AI Code Review Bot
             ↓
      "Connect GitHub"
             ↓
     Authorizes your app
             ↓
    Selects repositories
             ↓
      "Install / Enable"
             ↓
         DONE ✅
```

```
User's GitHub Repository
        ↓
      New PR
        ↓
AI Code Review Bot automatically receives PR event
        ↓
Fetch changed files
        ↓
Google Gemini AI
        ↓
AI review
        ↓
Comment/review appears on that PR
```

---

## 🚀 Key Features

1. **5-Step Onboarding Wizard UI**: Interactive dashboard to connect GitHub, verify permissions, select repositories, and enable the bot.
2. **Automated Event-Driven Review Engine**: Webhook receiver (`/webhook`) that triggers on `pull_request` (`opened`, `synchronize`, `reopened`) and comment commands (`@ai-review`).
3. **Structured Gemini Code Reviews**: Evaluates risk score, overview summary, component changes, and line-anchored inline suggestions.
4. **Native GitHub PR Reviews**: Posts PR reviews with inline line comments and fallback issue comments.
5. **Instant PR Reviewer Dashboard**: Paste any GitHub PR URL to generate and inspect code reviews instantly in the browser.
6. **⚡ Self-Healing PR (One-Click Auto-Fix Branch Creator)**:
   - Takes all identified review issues, security flaws, and suggestions.
   - Automatically generates a git branch (`ai-fixes/pr-<number>`) with repaired, production-ready code.
   - Automatically opens a companion Pull Request and posts a direct notification on the PR.
   - Can be triggered directly from the Web Dashboard (**"⚡ Auto-Fix This PR"**) or via PR comment command (`@ai-review fix` or `@fix`).
7. **💬 Interactive PR Chat (Back-and-Forth Discussion Threads)**:
   - Reply directly to any bot comment on GitHub (e.g. *"Can we optimize this using a set instead of a list?"*).
   - The bot reads the complete conversation thread history, diff hunk, and context, and replies directly inside the thread.
   - Ask questions from the Web Dashboard's **Interactive PR Discussion** panel or mention `@ai-review` in GitHub PR comments.


---

## 🛠️ Quick Start

### 1. Installation

```bash
git clone https://github.com/your-username/AI-Code-Review-Bot.git
cd AI-Code-Review-Bot

# Create and activate virtual environment
python -m venv venv
venv\Scripts\activate  # On Windows
source venv/bin/activate  # On macOS/Linux

# Install dependencies
pip install -r requirements.txt
```

### 2. Environment Configuration

Create a `.env` file in the root directory:

```env
GEMINI_API_KEY=your_gemini_api_key_here
GITHUB_TOKEN=your_github_personal_access_token_here
GITHUB_WEBHOOK_SECRET=your_webhook_secret_here (optional)
```

### 3. Run Web Dashboard & Webhook Server

```bash
python -m uvicorn app.main:app --reload --port 8000
```

Open `http://localhost:8000` in your browser.

---

## 🧪 Testing

Run unit tests:

```bash
python -m unittest discover -s . -p "test_*.py"
```
