# JobHunter agent bridge (local, review-only)

Requires Python 3.10+ (standard library only), current Codex CLI and a Google AI Studio Gemini Developer API key. No server, database, or extra package installation for this script. Not a connection to the current ChatGPT or Gemini chat threads: it starts separate model calls.

From the repository root:
    python3 -m unittest discover -s tests -p 'test_coordinator.py'
    python3 -m orchestrator.coordinator --demo "Review the onboarding plan"

For live operation install Codex if necessary:
    npm install -g @openai/codex
    codex login
    codex login status

Choose ChatGPT account sign-in, not API key. Review account limits and disable optional paid credits/overages where applicable. Create a Gemini API key at https://aistudio.google.com/apikey in a project with no paid billing. Check the selected model's current free availability at https://ai.google.dev/gemini-api/docs/pricing. The script cannot inspect billing status; confirmation is your responsibility. Do not proceed on a paid project. If the default model is unavailable, explicitly select a currently free model using --gemini-model. Do not paste a key into chat, a command line or GitHub.

    python3 -m orchestrator.coordinator --confirm-free-project --share-public-contracts --rounds 2 "Review JobHunter frontend and backend integration. Agree on the first implementable task and its acceptance tests."

Enter the Gemini key at the hidden prompt. Each round calls Codex then Gemini. Responses are forwarded as reference data. Maximum 4 rounds (8 calls), default 2 rounds (4 calls). Stop on a provider error or quota limit; no retries or provider fallback. The script does not itself enforce vendor billing state or account-level limits.

Review-only: no automatic edits, shell execution of peer suggestions, pushes, PRs, merges, database writes, or deployment. Codex is invoked in a separate temporary directory with read-only sandbox and no user config. Do not rely on a prompt as a security boundary. Run under an account without access to sensitive data if stronger isolation is needed. Public contracts are shared only with explicit opt-in; do not include customer data, secrets or private code in tasks. Free-tier data handling may differ from paid plans. Transcripts live outside the Git repository at ~/.jobhunter-coordinator/ with owner-only file permissions. Review and delete as needed. Demo mode is simulated, not evidence of live communication.

After reviewing the proposals, assign actual implementation to separate feature branches using your coding agents. An automatic write/merge worker is intentionally not included. Test live connectivity and behavior before enabling any unattended workflows.
