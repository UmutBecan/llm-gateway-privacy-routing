# Contributing

Thanks for looking. This is a small gateway whose main promise is to fail closed: sensitive input is never sent to a cloud model. Changes that keep that promise testable are the most welcome.

## Good contributions

- A **leak path** you can reproduce: a request that was classified as non-sensitive but should not have been, or a failure that sent sensitive data to a cloud route. Use synthetic values only.
- A **detector** for a data type that is missing from "What counts as sensitive", with tests that show both a match and a near miss.
- **Failure scenarios** for the canary test (a provider, a timeout or a malformed response that the gateway does not handle yet).
- Corrections to the documentation where it claims more than a test proves.

## Ground rules

- Python 3 standard library only. No new dependencies.
- Run `python -m unittest discover -s . -p "test_*.py" -t .` before opening a pull request. Do not lower the test count.
- Do not overwrite existing tests; extend them or add a clearly named companion file.
- Every guarantee in the README is backed by a test. A new guarantee needs a new test.
- Never include real personal data, real keys or real customer content, even in a test.
- Describe what something does, not how good it is. No unverifiable claims.
- Do not paste code or text from other projects unless the license allows it and you cite it.

## Process

Open an issue first for anything larger than a typo. For a leak, use a private security advisory instead of a public issue (see SECURITY.md). Small pull requests, one change each. Be kind in review; this is a one-person project and replies may take a few days.

By contributing you agree that your contribution is licensed under the MIT license of this repository.
