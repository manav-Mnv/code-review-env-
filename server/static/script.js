document.addEventListener('DOMContentLoaded', () => {
    const resetBtn = document.getElementById('reset-btn');
    const runAiBtn = document.getElementById('run-ai-btn');
    const taskSelect = document.getElementById('task-select');
    const codeSnippet = document.getElementById('code-snippet');
    const envIdBadge = document.getElementById('env-id-badge');
    const aiLogs = document.getElementById('ai-logs');
    const scoreContainer = document.getElementById('score-container');
    const scoreValue = document.getElementById('score-value');

    let currentEnvId = null;

    // Load buggy code (Reset Environment)
    resetBtn.addEventListener('click', async () => {
        const task = taskSelect.value;
        resetBtn.disabled = true;
        resetBtn.textContent = "Loading...";

        try {
            const res = await fetch('/reset', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ task })
            });
            const data = await res.json();
            
            if (data.env_id) {
                currentEnvId = data.env_id;
                envIdBadge.textContent = 'Env: ' + currentEnvId.substring(0, 8);
                envIdBadge.className = 'badge';

                codeSnippet.textContent = data.observation.code_snippet;
                Prism.highlightElement(codeSnippet);

                runAiBtn.disabled = false;
                runAiBtn.textContent = '✨ Run AI Review';
                
                aiLogs.innerHTML = '<div class="log placeholder">AI ready. Click the magic button!</div>';
                scoreContainer.classList.add('hidden');
            }
        } catch (e) {
            console.error(e);
            alert("Error connecting to server. Is it running?");
        } finally {
            resetBtn.disabled = false;
            resetBtn.textContent = "Load Buggy Code";
        }
    });

    // Run AI Evaluation
    runAiBtn.addEventListener('click', async () => {
        if (!currentEnvId) return;

        runAiBtn.disabled = true;
        runAiBtn.textContent = '🧠 AI is thinking...';
        aiLogs.innerHTML = ''; // clear logs

        try {
            const res = await fetch('/evaluate-ai', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ env_id: currentEnvId })
            });
            const data = await res.json();

            // Display Score
            scoreValue.textContent = data.reward ? data.reward.toFixed(2) : "0.00";
            scoreContainer.classList.remove('hidden');

            // Build AI Log UI components
            const action = data.action;
            let html = `<div class="log">
                <strong>Verdict:</strong> <span style="text-transform: capitalize">${action.overall_verdict.replace('_', ' ')}</span><br>
                <em>${action.review_summary}</em>
            </div>`;

            if (action.bugs_found && action.bugs_found.length > 0) {
                action.bugs_found.forEach((bug, index) => {
                    setTimeout(() => {
                        const bugHtml = `
                        <div class="log">
                            <strong>Bug #${index + 1}</strong> <span class="badge ${getSevClass(bug.severity)}">${bug.severity.toUpperCase()}</span>
                            <div class="log-bug">
                                <div><strong>Line ${bug.line}:</strong> [${bug.bug_type}] ${bug.description}</div>
                                <div style="margin-top: 8px; color: var(--primary);"><strong>Fix:</strong> ${bug.fix_suggestion}</div>
                            </div>
                        </div>`;
                        aiLogs.insertAdjacentHTML('beforeend', bugHtml);
                    }, index * 500); // staggering animations
                });
            } else {
                html += `<div class="log" style="opacity:0.7">No bugs detected by AI.</div>`;
                aiLogs.insertAdjacentHTML('beforeend', html);
            }

            if(data.done) {
                runAiBtn.textContent = 'Episode Finished';
            } else {
                runAiBtn.textContent = '✨ Run AI Again';
                runAiBtn.disabled = false;
            }

        } catch (e) {
            console.error(e);
            aiLogs.innerHTML = `<div class="log error" style="color:var(--danger)">Error communicating with AI. Make sure HF_TOKEN is running in the backend.</div>`;
            runAiBtn.textContent = '✨ Run AI Review';
            runAiBtn.disabled = false;
        }
    });

    function getSevClass(sev) {
        if (!sev) return 'sev-medium';
        return 'sev-' + sev.toLowerCase();
    }
});
