/* ==========================================================================
   AI CODE REVIEW BOT - COMPLETE DASHBOARD & ONBOARDING WIZARD
   ========================================================================== */

document.addEventListener('DOMContentLoaded', () => {
  // Global State
  let currentStep = 1;
  let userProfile = null;
  let userRepos = [];
  let selectedRepos = new Set();
  let installedRepos = [];

  // DOM Elements - Navigation Tabs
  const tabOnboardingBtn = document.getElementById('tabOnboardingBtn');
  const tabReviewBtn = document.getElementById('tabReviewBtn');
  const tabWebhookBtn = document.getElementById('tabWebhookBtn');

  const tabOnboarding = document.getElementById('tabOnboarding');
  const tabReview = document.getElementById('tabReview');
  const tabWebhook = document.getElementById('tabWebhook');

  // DOM Elements - Stepper Nodes
  const stepNodes = [
    document.getElementById('stepNode1'),
    document.getElementById('stepNode2'),
    document.getElementById('stepNode3'),
    document.getElementById('stepNode4'),
    document.getElementById('stepNode5'),
  ];

  // DOM Elements - Step Views
  const stepViews = [
    document.getElementById('stepView1'),
    document.getElementById('stepView2'),
    document.getElementById('stepView3'),
    document.getElementById('stepView4'),
    document.getElementById('stepView5'),
  ];

  // DOM Elements - Forward Controls
  const githubTokenInput = document.getElementById('githubTokenInput');
  const btnConnectGithub = document.getElementById('btnConnectGithub');
  const btnAuthorizeApp = document.getElementById('btnAuthorizeApp');
  const btnProceedToInstall = document.getElementById('btnProceedToInstall');
  const btnInstallEnable = document.getElementById('btnInstallEnable');
  const btnGoToReviewTab = document.getElementById('btnGoToReviewTab');
  const btnResetWizard = document.getElementById('btnResetWizard');

  // DOM Elements - BACK Controls
  const btnBackToConnect = document.getElementById('btnBackToConnect');
  const btnBackToAuthorize = document.getElementById('btnBackToAuthorize');
  const btnBackToSelectRepos = document.getElementById('btnBackToSelectRepos');
  const btnBackToSelectReposFromDone = document.getElementById('btnBackToSelectReposFromDone');

  const navStatusText = document.getElementById('navStatusText');
  const userAvatar = document.getElementById('userAvatar');
  const userName = document.getElementById('userName');
  const userHandle = document.getElementById('userHandle');

  const repoSearchInput = document.getElementById('repoSearchInput');
  const btnSelectAllRepos = document.getElementById('btnSelectAllRepos');
  const repoListContainer = document.getElementById('repoListContainer');

  const selectedCountBadge = document.getElementById('selectedCountBadge');
  const selectedReposSummaryList = document.getElementById('selectedReposSummaryList');
  const installedReposChipsList = document.getElementById('installedReposChipsList');
  const webhookPayloadUrl = document.getElementById('webhookPayloadUrl');
  const dynamicPresetChips = document.getElementById('dynamicPresetChips');

  // Review Engine Elements
  const reviewForm = document.getElementById('reviewForm');
  const prUrlInput = document.getElementById('prUrlInput');
  const submitBtn = document.getElementById('submitBtn');
  const btnText = document.getElementById('btnText');
  const loadingCard = document.getElementById('loadingCard');
  const resultsSection = document.getElementById('resultsSection');
  const fileList = document.getElementById('fileList');
  const reviewOutput = document.getElementById('reviewOutput');
  const activeRepoTitle = document.getElementById('activeRepoTitle');
  const activePrBadge = document.getElementById('activePrBadge');
  const btnCopy = document.getElementById('btnCopy');
  const btnDownload = document.getElementById('btnDownload');
  const btnViewGithub = document.getElementById('btnViewGithub');
  const btnAutoFix = document.getElementById('btnAutoFix');
  const btnAutoFixText = document.getElementById('btnAutoFixText');
  const autofixBanner = document.getElementById('autofixBanner');
  const autofixBannerTitle = document.getElementById('autofixBannerTitle');
  const autofixBannerMsg = document.getElementById('autofixBannerMsg');
  const autofixFilesBadgeList = document.getElementById('autofixFilesBadgeList');
  const btnViewCompanionPr = document.getElementById('btnViewCompanionPr');

  let currentReviews = [];
  let activeIndex = 0;
  let currentPrUrl = '';
  let activeOwner = '';
  let activeRepo = '';
  let activePrNumber = null;

  // Configure Marked markdown renderer
  if (window.marked) {
    marked.setOptions({
      highlight: function(code, lang) {
        if (window.hljs && hljs.getLanguage(lang)) {
          return hljs.highlight(code, { language: lang }).value;
        }
        return code;
      },
      breaks: true
    });
  }

  // Toast Helper
  function showToast(message, type = 'info') {
    let container = document.getElementById('toastContainer');
    if (!container) {
      container = document.createElement('div');
      container.id = 'toastContainer';
      container.className = 'toast-container';
      document.body.appendChild(container);
    }

    const toast = document.createElement('div');
    toast.className = `toast ${type === 'error' ? 'toast-error' : 'toast-success'}`;
    toast.innerHTML = `
      <i class="fa-solid ${type === 'error' ? 'fa-triangle-exclamation' : 'fa-circle-check'}"></i>
      <span>${message}</span>
    `;

    container.appendChild(toast);
    setTimeout(() => { toast.remove(); }, 4500);
  }

  // Tab Switching
  function switchTab(targetTab) {
    [tabOnboardingBtn, tabReviewBtn, tabWebhookBtn].forEach(btn => btn.classList.remove('active'));
    [tabOnboarding, tabReview, tabWebhook].forEach(content => content.classList.remove('active'));

    if (targetTab === 'onboarding') {
      tabOnboardingBtn.classList.add('active');
      tabOnboarding.classList.add('active');
    } else if (targetTab === 'review') {
      tabReviewBtn.classList.add('active');
      tabReview.classList.add('active');
      updateDynamicPresets();
    } else if (targetTab === 'webhook') {
      tabWebhookBtn.classList.add('active');
      tabWebhook.classList.add('active');
    }
  }

  tabOnboardingBtn.addEventListener('click', () => switchTab('onboarding'));
  tabReviewBtn.addEventListener('click', () => switchTab('review'));
  tabWebhookBtn.addEventListener('click', () => switchTab('webhook'));
  if (btnGoToReviewTab) {
    btnGoToReviewTab.addEventListener('click', () => {
      switchTab('review');
      updateDynamicPresets();
    });
  }

  // Update Stepper Navigation UI
  function updateStepUI(stepNumber) {
    currentStep = stepNumber;
    stepNodes.forEach((node, index) => {
      if (index + 1 < stepNumber) {
        node.className = 'workflow-step completed';
      } else if (index + 1 === stepNumber) {
        node.className = 'workflow-step active';
      } else {
        node.className = 'workflow-step';
      }
    });

    stepViews.forEach((view, index) => {
      if (index + 1 === stepNumber) {
        view.style.display = 'block';
      } else {
        view.style.display = 'none';
      }
    });
  }

  // Dynamically Update Preset Chips based on user's selected/installed repositories
  function updateDynamicPresets() {
    if (!dynamicPresetChips) return;
    dynamicPresetChips.innerHTML = '';

    const reposToDisplay = selectedRepos.size > 0 ? Array.from(selectedRepos) : installedRepos;

    if (reposToDisplay.length === 0) {
      dynamicPresetChips.innerHTML = '<span style="font-size: 12px; color: var(--text-dim);">No repositories selected yet</span>';
      return;
    }

    reposToDisplay.forEach((fullRepoName, idx) => {
      const parts = fullRepoName.split('/');
      const owner = parts[0] || 'owner';
      const repo = parts[1] || fullRepoName;

      const chip = document.createElement('button');
      chip.type = 'button';
      chip.className = 'preset-chip';
      chip.innerHTML = `<i class="fa-regular fa-bookmark"></i> ${repo} #1`;
      
      chip.addEventListener('click', () => {
        prUrlInput.value = `https://github.com/${owner}/${repo}/pull/1`;
        showToast(`Loaded PR URL: ${fullRepoName} #1`, 'success');
      });

      dynamicPresetChips.appendChild(chip);

      // Auto-populate input with the first selected repo if input is empty or points to another repo
      if (idx === 0 && (!prUrlInput.value || !prUrlInput.value.includes(repo))) {
        prUrlInput.value = `https://github.com/${owner}/${repo}/pull/1`;
      }
    });
  }

  // Make Workflow Stepper Nodes Clickable for Direct Navigation
  stepNodes.forEach((node, index) => {
    node.addEventListener('click', async () => {
      const targetStep = index + 1;
      if (targetStep === 3 && userRepos.length === 0) {
        await fetchUserRepositories();
      }
      updateStepUI(targetStep);
    });
  });

  // Wire BACK Navigation Buttons
  if (btnBackToConnect) {
    btnBackToConnect.addEventListener('click', () => updateStepUI(1));
  }

  if (btnBackToAuthorize) {
    btnBackToAuthorize.addEventListener('click', () => updateStepUI(2));
  }

  if (btnBackToSelectRepos) {
    btnBackToSelectRepos.addEventListener('click', async () => {
      updateStepUI(3);
      if (userRepos.length === 0) await fetchUserRepositories();
    });
  }

  if (btnBackToSelectReposFromDone) {
    btnBackToSelectReposFromDone.addEventListener('click', async () => {
      updateStepUI(3);
      if (userRepos.length === 0) await fetchUserRepositories();
    });
  }

  // Initial Status Check from Backend
  async function checkInitialStatus() {
    try {
      const res = await fetch('/api/github/status');
      if (res.ok) {
        const data = await res.json();
        installedRepos = data.installed_repos || [];
        if (data.webhook_url) {
          const origin = window.location.origin;
          webhookPayloadUrl.textContent = `${origin}${data.webhook_url}`;
        }
        if (data.connected && data.user) {
          userProfile = data.user;
          navStatusText.textContent = `Connected as @${data.user.login}`;
          userName.textContent = data.user.name || data.user.login;
          userHandle.textContent = `@${data.user.login}`;
          if (data.user.avatar_url) userAvatar.src = data.user.avatar_url;

          if (installedRepos.length > 0) {
            renderInstalledChips();
            updateDynamicPresets();
            updateStepUI(5); // DONE
          } else {
            updateStepUI(2); // Authorize / Select
          }
        } else {
          navStatusText.textContent = 'GitHub Not Connected';
          updateStepUI(1);
        }
      }
    } catch (e) {
      console.warn("Status check warning:", e);
      navStatusText.textContent = 'Ready for Connect';
    }
  }

  // Step 1: Connect GitHub Token
  btnConnectGithub.addEventListener('click', async () => {
    const token = githubTokenInput.value.trim();
    btnConnectGithub.disabled = true;
    btnConnectGithub.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Connecting...';

    try {
      const res = await fetch('/api/github/connect', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ token: token || undefined })
      });

      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'Connection failed.');

      userProfile = data.user;
      navStatusText.textContent = `Connected as @${userProfile.login}`;
      userName.textContent = userProfile.name || userProfile.login;
      userHandle.textContent = `@${userProfile.login}`;
      if (userProfile.avatar_url) userAvatar.src = userProfile.avatar_url;

      showToast(`Connected to GitHub as @${userProfile.login}!`, 'success');
      updateStepUI(2);

    } catch (err) {
      showToast(err.message, 'error');
    } finally {
      btnConnectGithub.disabled = false;
      btnConnectGithub.innerHTML = '<i class="fa-brands fa-github"></i><span>Connect GitHub</span>';
    }
  });

  // Step 2: Authorize App & Proceed to Repo Listing
  btnAuthorizeApp.addEventListener('click', async () => {
    updateStepUI(3);
    await fetchUserRepositories();
  });

  // Fetch Repositories from GitHub API
  async function fetchUserRepositories() {
    repoListContainer.innerHTML = '<div class="loading-state"><i class="fa-solid fa-spinner fa-spin"></i> Fetching repositories...</div>';
    try {
      const res = await fetch('/api/github/user-repos');
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'Could not fetch repositories.');

      userRepos = data.repositories || [];
      renderRepoList(userRepos);

    } catch (err) {
      repoListContainer.innerHTML = `<div class="loading-state" style="color: var(--accent-rose);"><i class="fa-solid fa-triangle-exclamation"></i> ${err.message}</div>`;
      showToast(err.message, 'error');
    }
  }

  // Render Repository Cards Grid
  function renderRepoList(repos) {
    repoListContainer.innerHTML = '';

    if (repos.length === 0) {
      repoListContainer.innerHTML = '<div class="loading-state">No repositories found.</div>';
      return;
    }

    repos.forEach(repo => {
      const card = document.createElement('div');
      const isSelected = selectedRepos.has(repo.full_name) || repo.installed;
      if (isSelected) selectedRepos.add(repo.full_name);

      card.className = `repo-card ${isSelected ? 'selected' : ''}`;
      card.innerHTML = `
        <input type="checkbox" class="repo-checkbox" ${isSelected ? 'checked' : ''}>
        <div class="repo-info">
          <div class="repo-name">${repo.full_name}</div>
          <div class="repo-meta">
            <span><i class="fa-solid fa-code"></i> ${repo.language}</span>
            <span><i class="fa-solid fa-star"></i> ${repo.stars}</span>
            <span>${repo.private ? '🔒 Private' : '🌐 Public'}</span>
          </div>
        </div>
      `;

      const checkbox = card.querySelector('.repo-checkbox');

      card.addEventListener('click', (e) => {
        if (e.target !== checkbox) {
          checkbox.checked = !checkbox.checked;
        }
        if (checkbox.checked) {
          // Deselect previous single selection if you want clean single select or multi select
          selectedRepos.add(repo.full_name);
          card.classList.add('selected');
        } else {
          selectedRepos.delete(repo.full_name);
          card.classList.remove('selected');
        }
        updateDynamicPresets();
      });

      repoListContainer.appendChild(card);
    });

    updateDynamicPresets();
  }

  // Filter Repositories Search
  repoSearchInput.addEventListener('input', () => {
    const query = repoSearchInput.value.toLowerCase().trim();
    const filtered = userRepos.filter(r => r.full_name.toLowerCase().includes(query));
    renderRepoList(filtered);
  });

  // Select All Toggle
  btnSelectAllRepos.addEventListener('click', () => {
    if (selectedRepos.size === userRepos.length) {
      selectedRepos.clear();
    } else {
      userRepos.forEach(r => selectedRepos.add(r.full_name));
    }
    renderRepoList(userRepos);
    updateDynamicPresets();
  });

  // Step 3: Proceed to Install Summary
  btnProceedToInstall.addEventListener('click', () => {
    if (selectedRepos.size === 0) {
      showToast('Please select at least one repository to enable the bot.', 'error');
      return;
    }

    selectedCountBadge.textContent = selectedRepos.size;
    selectedReposSummaryList.innerHTML = '';
    selectedRepos.forEach(repoName => {
      const li = document.createElement('li');
      li.innerHTML = `<i class="fa-solid fa-code-branch"></i> ${repoName}`;
      selectedReposSummaryList.appendChild(li);
    });

    updateDynamicPresets();
    updateStepUI(4);
  });

  // Step 4: Install & Enable Bot
  btnInstallEnable.addEventListener('click', async () => {
    btnInstallEnable.disabled = true;
    btnInstallEnable.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Installing Bot...';

    try {
      const res = await fetch('/api/github/install', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ repositories: Array.from(selectedRepos) })
      });

      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || 'Installation failed.');

      installedRepos = data.installed_repositories || Array.from(selectedRepos);
      renderInstalledChips();
      updateDynamicPresets();
      showToast('AI Code Review Bot successfully installed & enabled! ✅', 'success');
      updateStepUI(5); // DONE ✅

    } catch (err) {
      showToast(err.message, 'error');
    } finally {
      btnInstallEnable.disabled = false;
      btnInstallEnable.innerHTML = '<i class="fa-solid fa-toggle-on"></i><span>Install & Enable Bot Now</span>';
    }
  });

  // Render Installed Repos Chips (Step 5)
  function renderInstalledChips() {
    installedReposChipsList.innerHTML = '';
    installedRepos.forEach(repoName => {
      const chip = document.createElement('div');
      chip.className = 'chip-active-repo';
      chip.innerHTML = `<i class="fa-solid fa-circle-check"></i> <span>${repoName}</span>`;
      installedReposChipsList.appendChild(chip);
    });
  }

  // Reset Wizard Button
  if (btnResetWizard) {
    btnResetWizard.addEventListener('click', () => {
      updateStepUI(1);
    });
  }

  // Helper: Parse GitHub PR URL
  function parseGithubUrl(url) {
    try {
      const cleanUrl = url.trim();
      const match = cleanUrl.match(/github\.com\/([^\/]+)\/([^\/]+)\/pull\/(\d+)/i);
      if (match) {
        return { owner: match[1], repo: match[2], pr: match[3] };
      }
    } catch (e) {
      console.error("URL parse error:", e);
    }
    return null;
  }

  // Instant PR Review Submit Handler
  reviewForm.addEventListener('submit', async (e) => {
    e.preventDefault();

    const parsed = parseGithubUrl(prUrlInput.value);
    if (!parsed) {
      showToast('Please enter a valid GitHub Pull Request URL (e.g., https://github.com/owner/repo/pull/1)', 'error');
      return;
    }

    const { owner, repo, pr } = parsed;
    activeOwner = owner;
    activeRepo = repo;
    activePrNumber = parseInt(pr);
    currentPrUrl = `https://github.com/${owner}/${repo}/pull/${pr}`;

    resultsSection.style.display = 'none';
    if (autofixBanner) autofixBanner.style.display = 'none';
    if (btnAutoFix) {
      btnAutoFix.disabled = false;
      btnAutoFixText.innerHTML = '⚡ Auto-Fix This PR';
    }
    loadingCard.style.display = 'block';
    submitBtn.disabled = true;
    btnText.textContent = 'Analyzing PR...';

    try {
      const response = await fetch(`/review?owner=${encodeURIComponent(owner)}&repo=${encodeURIComponent(repo)}&pr=${encodeURIComponent(pr)}`);

      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        throw new Error(errorData.detail || errorData.message || `Server returned ${response.status}`);
      }

      const data = await response.json();
      let reviews = [];

      if (Array.isArray(data)) {
        reviews = data;
      } else if (data && typeof data === 'object') {
        if (data.status === 'skipped') {
          showToast(data.message || 'No changed code files found in pull request.', 'info');
          loadingCard.style.display = 'none';
          return;
        }

        if (data.summary_markdown) {
          reviews.push({
            filename: 'PR Overview Summary',
            review: data.summary_markdown
          });
        }

        if (data.review_result && Array.isArray(data.review_result.inline_comments)) {
          const fileCommentsMap = {};
          data.review_result.inline_comments.forEach(comment => {
            if (!fileCommentsMap[comment.filename]) {
              fileCommentsMap[comment.filename] = [];
            }
            fileCommentsMap[comment.filename].push(comment);
          });

          Object.keys(fileCommentsMap).forEach(filename => {
            const comments = fileCommentsMap[filename];
            let fileMd = `# 🔍 Code Suggestions: \`${filename}\`\n\n`;
            comments.forEach((c, idx) => {
              fileMd += `### ${idx + 1}. [${(c.category || 'General').toUpperCase()}] ${c.title}\n`;
              fileMd += `**Line**: \`L${c.line_number || 'General'}\` | **Severity**: \`${(c.severity || 'info').toUpperCase()}\`\n\n`;
              fileMd += `**Problem**: ${c.description}\n\n`;
              if (c.solution) {
                fileMd += `**How to Fix**: ${c.solution}\n\n`;
              }
              if (c.suggested_code) {
                fileMd += `\`\`\`python\n# Suggested Code Fix\n${c.suggested_code}\n\`\`\`\n\n`;
              }
            });
            reviews.push({
              filename: filename,
              review: fileMd
            });
          });
        }
      }

      if (reviews.length === 0) {
        showToast('No changed code files or patches found in this Pull Request.', 'error');
        loadingCard.style.display = 'none';
        return;
      }

      currentReviews = reviews;
      activeIndex = 0;

      activeRepoTitle.textContent = `${owner} / ${repo}`;
      activePrBadge.textContent = `PR #${pr}`;
      btnViewGithub.href = currentPrUrl;

      renderFileTabs();
      renderReviewContent();

      loadingCard.style.display = 'none';
      resultsSection.style.display = 'block';
      showToast('AI Code Review generated successfully!', 'success');

    } catch (err) {
      console.error("Review Request Error:", err);
      showToast(`Error: ${err.message}`, 'error');
      loadingCard.style.display = 'none';
    } finally {
      submitBtn.disabled = false;
      btnText.textContent = 'Start AI Code Review';
    }
  });

  // Render Sidebar File Tabs
  function renderFileTabs() {
    fileList.innerHTML = '';
    currentReviews.forEach((item, index) => {
      const tab = document.createElement('button');
      tab.className = `file-tab ${index === activeIndex ? 'active' : ''}`;
      tab.innerHTML = `
        <i class="fa-regular fa-file-code file-tab-icon"></i>
        <span>${item.filename}</span>
      `;
      tab.addEventListener('click', () => {
        activeIndex = index;
        renderFileTabs();
        renderReviewContent();
      });
      fileList.appendChild(tab);
    });
  }

  // Render Active Review Content
  function renderReviewContent() {
    if (!currentReviews[activeIndex]) return;
    const reviewMarkdown = currentReviews[activeIndex].review || 'No review generated.';

    if (window.marked) {
      reviewOutput.innerHTML = marked.parse(reviewMarkdown);
      if (window.hljs) {
        reviewOutput.querySelectorAll('pre code').forEach((block) => {
          hljs.highlightElement(block);
        });
      }
    } else {
      reviewOutput.innerText = reviewMarkdown;
    }
  }

  // Copy Markdown
  btnCopy.addEventListener('click', () => {
    if (!currentReviews[activeIndex]) return;
    navigator.clipboard.writeText(currentReviews[activeIndex].review).then(() => {
      showToast('Review markdown copied to clipboard!', 'success');
    }).catch(() => {
      showToast('Failed to copy text', 'error');
    });
  });

  // Download Report
  btnDownload.addEventListener('click', () => {
    if (!currentReviews[activeIndex]) return;
    const item = currentReviews[activeIndex];
    const blob = new Blob([item.review], { type: 'text/markdown' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `review-${item.filename.replace(/[\/\\]/g, '_')}.md`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
    showToast('Downloaded markdown report!', 'success');
  });

  // ⚡ Self-Healing PR: One-Click Auto-Fix Companion Branch & PR
  if (btnAutoFix) {
    btnAutoFix.addEventListener('click', async () => {
      if (!activeOwner || !activeRepo || !activePrNumber) {
        showToast('Please run or select a Pull Request review first.', 'error');
        return;
      }

      btnAutoFix.disabled = true;
      btnAutoFixText.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Healing & Creating Fix PR...';

      try {
        const res = await fetch('/api/autofix', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            owner: activeOwner,
            repo: activeRepo,
            pr_number: activePrNumber
          })
        });

        const data = await res.json();
        if (!res.ok) throw new Error(data.detail || data.message || 'Auto-fix failed.');

        if (data.status === 'clean' || data.status === 'skipped') {
          showToast(data.message || 'PR code is already clean! No changes required.', 'info');
          btnAutoFixText.innerHTML = '✅ Code Already Clean';
          return;
        }

        // Display Self-Healing Banner
        if (autofixBannerTitle) autofixBannerTitle.textContent = `⚡ Companion Fix PR #${data.companion_pr_number} Created!`;
        if (autofixBannerMsg) autofixBannerMsg.textContent = `Applied AI fixes across ${data.fixed_files.length} file(s) on branch '${data.fix_branch}'. Merge the companion PR to apply all fixes directly into your branch!`;
        
        if (autofixFilesBadgeList) {
          autofixFilesBadgeList.innerHTML = '';
          (data.fixed_files || []).forEach(f => {
            const chip = document.createElement('span');
            chip.className = 'autofix-file-chip';
            chip.innerHTML = `<i class="fa-solid fa-check"></i> ${f}`;
            autofixFilesBadgeList.appendChild(chip);
          });
        }

        if (btnViewCompanionPr && data.companion_pr_url) {
          btnViewCompanionPr.href = data.companion_pr_url;
        }

        if (autofixBanner) autofixBanner.style.display = 'block';
        btnAutoFixText.innerHTML = '✅ Fix PR Generated!';
        showToast(`⚡ Companion PR #${data.companion_pr_number} opened successfully on GitHub!`, 'success');

      } catch (err) {
        console.error('Auto-fix error:', err);
        showToast(`Auto-fix error: ${err.message}`, 'error');
        btnAutoFixText.innerHTML = '⚡ Auto-Fix This PR';
        btnAutoFix.disabled = false;
      }
    });
  }

  // ==========================================================================
  // 💬 INTERACTIVE PR DISCUSSION (BACK-AND-FORTH CHAT)
  // ==========================================================================
  const prChatForm = document.getElementById('prChatForm');
  const prChatInput = document.getElementById('prChatInput');
  const prChatMessages = document.getElementById('prChatMessages');
  const btnSendChat = document.getElementById('btnSendChat');
  const btnSendChatText = document.getElementById('btnSendChatText');

  if (prChatForm && prChatInput && prChatMessages) {
    prChatForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      const message = prChatInput.value.trim();
      if (!message) return;

      if (!activeOwner || !activeRepo || !activePrNumber) {
        showToast('Please load or review a Pull Request first before chatting.', 'error');
        return;
      }

      // Add user message to UI
      const userBubble = document.createElement('div');
      userBubble.className = 'chat-message user';
      userBubble.innerHTML = `
        <div class="chat-avatar"><i class="fa-solid fa-user"></i></div>
        <div class="chat-bubble">
          <p>${message.replace(/</g, '&lt;').replace(/>/g, '&gt;')}</p>
        </div>
      `;
      prChatMessages.appendChild(userBubble);
      prChatInput.value = '';
      prChatMessages.scrollTop = prChatMessages.scrollHeight;

      // Add temporary loading bot bubble
      const loadingBubble = document.createElement('div');
      loadingBubble.className = 'chat-message bot';
      loadingBubble.id = 'botLoadingBubble';
      loadingBubble.innerHTML = `
        <div class="chat-avatar"><i class="fa-solid fa-robot"></i></div>
        <div class="chat-bubble">
          <p><i class="fa-solid fa-spinner fa-spin"></i> AI is thinking and formulating a response...</p>
        </div>
      `;
      prChatMessages.appendChild(loadingBubble);
      prChatMessages.scrollTop = prChatMessages.scrollHeight;

      if (btnSendChat) btnSendChat.disabled = true;

      try {
        const activeFile = currentReviews[activeIndex] ? currentReviews[activeIndex].filename : '';
        const res = await fetch('/api/chat', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            owner: activeOwner,
            repo: activeRepo,
            pr_number: activePrNumber,
            message: message,
            filename: activeFile
          })
        });

        const data = await res.json();
        if (!res.ok) throw new Error(data.detail || data.message || 'Chat request failed');

        loadingBubble.remove();

        const botReplyBubble = document.createElement('div');
        botReplyBubble.className = 'chat-message bot';

        let formattedReply = data.reply || 'No response generated.';
        if (window.marked) {
          formattedReply = marked.parse(formattedReply);
        } else {
          formattedReply = `<p>${formattedReply}</p>`;
        }

        botReplyBubble.innerHTML = `
          <div class="chat-avatar"><i class="fa-solid fa-robot"></i></div>
          <div class="chat-bubble">
            ${formattedReply}
          </div>
        `;

        prChatMessages.appendChild(botReplyBubble);

        if (window.hljs) {
          botReplyBubble.querySelectorAll('pre code').forEach((block) => {
            hljs.highlightElement(block);
          });
        }

        prChatMessages.scrollTop = prChatMessages.scrollHeight;

      } catch (chatErr) {
        console.error('Chat error:', chatErr);
        loadingBubble.remove();
        showToast(`Chat error: ${chatErr.message}`, 'error');

        const errorBubble = document.createElement('div');
        errorBubble.className = 'chat-message bot';
        errorBubble.innerHTML = `
          <div class="chat-avatar"><i class="fa-solid fa-triangle-exclamation" style="color: var(--accent-rose);"></i></div>
          <div class="chat-bubble" style="border-color: rgba(244, 63, 94, 0.4);">
            <p>Sorry, I encountered an error answering your question: <em>${chatErr.message}</em></p>
          </div>
        `;
        prChatMessages.appendChild(errorBubble);
        prChatMessages.scrollTop = prChatMessages.scrollHeight;
      } finally {
        if (btnSendChat) btnSendChat.disabled = false;
      }
    });
  }

  // Initialize
  checkInitialStatus();
});


