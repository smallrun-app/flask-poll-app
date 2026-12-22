# How this app was made

An agent wrote this app from the prompt below: Claude Opus 5.6, in Claude Code, on 22 December 2026. Copy the prompt to your own agent, change what you like, and let it build and deploy your version.

## Prompt

```text
Build a small poll app with Flask, ready to deploy on SmallRun. First read https://www.smallrun.app/AGENTS.md and follow its rules.

- The home page lists the polls, newest first. Anyone can open a poll and see its results as bars with counts and percentages.
- A signed-in person can create a poll with a question and 2 to 6 options, vote once in each poll, change their vote, and close a poll they created. A closed poll takes no more votes.
- A visitor who has not signed in sees the results, and a sign-in link in place of the voting form.
- Keep the data in SQLite. Render the pages on the server, with no JavaScript framework and no CDN. Make it look clean on a phone and in dark mode.
- Protect the forms against CSRF, and check every input on the server.
- Add a health check at /healthz and tests with pytest.
- Write a short README.md: what the app does, how to run it and its tests locally, and how to try it as a signed-in person with curl.

Keep the code small and easy to read. Run the tests before you finish. Do not deploy it.
```

## What was added to the prompt

The agent was also told to work in an empty folder, to write in English, to do no more than the prompt says, and to leave no build output behind.

Not written by the agent: this file, `LICENSE`, `AGENTS.md` (a copy of https://www.smallrun.app/AGENTS.md), and in `README.md` the button and the section "Deploy your own copy". The code is as the agent left it.
