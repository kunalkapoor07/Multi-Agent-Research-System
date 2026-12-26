# Contributing to ResearchMind

You can work on the app, research pipeline, exports and documentation. For a bug, include a reproducible example so someone else can confirm the fix. For a larger change, open an issue with the problem and expected behavior before writing the implementation.

## Set up the project

Follow the [local setup steps](README.md#run-it). Automated tests should use local fixtures or mocked provider responses. A live run requires Tavily and model API keys and may incur charges.

Run the offline checks from the repository root.

```bash
python -m unittest discover -s tests -v
git diff --check
```

For interface changes, start `python -m streamlit run app.py` and check the affected page. For changes to the shared pipeline, exercise both the web and command-line entry points if you have API credentials. State which checks you ran in the pull request.

## Report a problem

Include the Python version, app commit, model name, and whether you used the web app or command line. List the steps to reproduce the problem, the expected behavior and the behavior you saw. For research failures, include the stage that stopped. If the topic is sensitive, use a public example that reproduces the same failure.

Keep API keys, access codes, personal information, and private research out of screenshots, logs, and issue reports. Use [private vulnerability reporting](https://github.com/kunalkapoor07/Multi-Agent-Research-System/security) for security issues. Use [Discussions Q&A](https://github.com/kunalkapoor07/Multi-Agent-Research-System/discussions/categories/q-a) for questions about setup and report quality.

## Open a pull request

Keep the change focused on one user-facing improvement or fix. Explain why it matters, what changed, and how you validated it. If a regression can be reproduced offline, include a test that fails before the fix. For visual changes, attach a screenshot that uses public or synthetic content.
