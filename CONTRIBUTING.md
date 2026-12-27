# Contributing

Thanks for your interest in improving public-repo-prep. Small, focused changes are the easiest to review and merge.

## Requirements

- Python 3.8 or newer (CI uses 3.12)
- Bash
- [uv](https://docs.astral.sh/uv/), which brings Pillow for the tests of `tools/cmd-gif`
- Git

## Setup

```bash
git clone https://github.com/mateopinto56-go/public-repo-prep.git
cd public-repo-prep
```

## Running the tests

```bash
uv run --no-project --with pillow bash tests/run.sh
```

The same tests run in CI on every pull request. Please make sure they pass before you open one.

## Finding something to work on

If you want to take an open issue, leave a comment there first, so nobody duplicates work. For anything else, open an issue with your idea.

## Pull requests

1. Create a branch from `main`.
2. Keep each pull request to one change, and add or update a test when behaviour changes.
3. Write a short description of what changed and why, and link the issue (`Closes #12`).

Bug reports are welcome too. Please include the command you ran, what you expected and what happened.
