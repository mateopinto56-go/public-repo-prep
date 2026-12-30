# Changelog

What changed in each release, newest first. Versions follow [Semantic Versioning](https://semver.org).

## [v0.3.1](https://github.com/mateopinto56-go/public-repo-prep/releases/tag/v0.3.1) - 2026-12-30

- `scan` no longer takes two sample AWS keys for real ones: `AKIA` followed by sixteen `X`, and the `AKIAIOSFODNN7EXAMPLE` of the AWS documentation. A README that shows how to set the key made it fail.

## [v0.3.0](https://github.com/mateopinto56-go/public-repo-prep/releases/tag/v0.3.0) - 2026-12-29

- New: [`cmd-gif`](tools/cmd-gif/README.md) makes a short terminal GIF for a README from commands that really run.
- On macOS 15, `audit-history` called clean a commit whose message has bytes that are not valid in the encoding it declares, such as a broken Shift JIS character. Git drops those bytes there and does not say so. If Python knows the encoding, the commit is now reported as not readable, as on other systems. If only Git knows it, such as EUC-TW, a broken message can still be called clean on macOS 15. On any system, if Python knows the encoding but cannot read the message, it is now reported even when Git can read it.
- `scan` finds more kinds of key: GitLab, npm, PyPI, Hugging Face, SendGrid and DigitalOcean tokens, Supabase `sb_secret_` keys, temporary AWS access key IDs, OpenAI service and admin keys, OpenRouter keys, and Slack app tokens and webhooks. It also finds a Stripe or Slack key that comes right after a `\n` in a JSON text or after a `_`. Without [gitleaks](https://github.com/gitleaks/gitleaks), `export` copied them and said nothing. **A project that passed can fail now** if it has one of them.
- `scan` finds thirteen kinds of key more: Databricks, Grafana service accounts, Linear, Notion, Perplexity, PlanetScale, Postman, RubyGems, Sentry user tokens, Shopify, HashiCorp Vault, 1Password service accounts and Brevo. It also finds the GitLab tokens that were missing (SCIM, incoming mail, feature flags, workspaces, health checks, runners of a single job and the old runner registration) and the Slack webhooks of workflows. **A project that passed can fail now** if it has one of them.

## [v0.2.0](https://github.com/mateopinto56-go/public-repo-prep/releases/tag/v0.2.0) - 2026-12-23

Fixes several cases where `public-prep` said nothing about private data that went into the public copy. They are present in v0.1.3. If you use it, update.

### Two changes can break your scripts:

- The last line of `scan` is no longer just `clean` or `2 problem(s)`: it also says how many text files were checked, as in `clean (12 text file(s) checked)`.
- `scan` exits with 2 when it finds no problem but could not check any text file. v0.1.3 said `clean` and exited with 0.

An unknown or repeated key in the configuration, an empty forbidden term, a path in `exclude`, an empty `--config`, and a shallow clone in `audit-history` are now errors too (exit 2).

### What was wrong

- `scan` missed a forbidden term or a personal path written with escapes, such as `\u00ed` in a JSON file, and a term whose accent was stored as two characters.
- `scan` also missed a home folder or an e-mail address with an accented letter, such as `josé@corp.test`, and PGP private keys. It never looked at e-mail addresses or keys in file names.
- On a disk that ignores capitals, as on macOS, a folder called `.GIT` was copied and became the repository of the copy, with its old history.
- Files such as `.env.local`, private submodules, and files that only `.git/info/exclude` kept out were copied without a warning.
- `scan` said `clean` about an empty folder, about one with only binaries or text it cannot analyze, such as UTF-32, and inside a folder that had been deleted.
- `--config ""`, as when a script passes a variable that is not set, was ignored: `scan` looked for no forbidden terms, and `export` used the identity of the example.
- Without Git, `export` copied the files and then stopped with a traceback.
- An `exclude` pattern such as `private/` or `private/*` matched nothing, and a misspelled key in the configuration was ignored. In both cases the files were exported.
- With `GIT_DIR` set, as in a hook of a linked worktree, `export` added its commit to that repository, and `audit-history` read it instead of the folder you gave.
- With `commit.gpgsign` on, the new commit was signed with your real key.
- `audit-history` said "history clean" about commits it had not read: in a shallow clone, in branches that only existed on the remote, or in Git notes. It also missed a co-author or sign-off line used as the subject. In a repository with a file or folder called `HEAD` at its top level, it ended in a traceback.
- A global Git hook could change the message or the files of the new commit after the scan, and `export` only said "exported".

### What changes

- What was missed is now found, refused, or named in a warning. `GIT_DIR` is ignored, and the new commit is never signed.
- `.git` and `.env` are never copied, in any capitals, and `scan` skips them. With a key in a file called `.ENV`, v0.1.3 exited with 1. Now `scan` does not read that file: it exits with 0 if the rest is clean, or with 2 if there is no other text file. The same goes for what `private/` in `exclude` now leaves out. If you use `scan` alone to check files that you publish some other way, do not count on that 1.
- Without Git, `export` and `audit-history` say so and exit with 2, and `export` copies nothing.
- `export` with a relative path from a deleted folder says to use absolute paths.
- If a hook changes the new commit, a warning says what changed. Your hooks still run.
- `scan` now refuses a key in a file name and warns about an e-mail address in one.
- `scan` also looks for Stripe live keys and Slack bot and user tokens, and says which kinds of secret it does not look for.
- `export` ignores `GIT_AUTHOR_DATE` and `GIT_COMMITTER_DATE`, which v0.1.3 used: the new commit carries the current time and time zone.
- `audit-history` reports a message that it cannot read in the encoding its commit declares, and exits with 1. It looks for your terms also when a commit declares the wrong encoding or none. It also warns about `git replace` objects. v0.1.3 checked the replacement and exited with 1 if it found a problem; now only the original commit is checked, and the warning does not change the exit code.
- A space at an end of a forbidden term is now the end of a word: `" ai "` finds `(AI)`, which v0.1.3 missed, and still not `said`.
- `audit-history` ignores spaces and the characters `. , : ; < > " ' \` at the ends of the name and address in your configuration, and `<` and `>` inside them, because Git drops them (the dot, only in old versions).
- `audit-history` also reads annotated tags, and `export` runs it on the new commit before it says it is done.

### What you need to do

- If a script compares the last line of `scan` with `clean`, use the exit code instead.
- If you scan a folder that is empty or has only binaries on purpose, expect exit code 2 there, and check those files yourself.
- Scan again anything you exported with an earlier version, and read every warning.
- `scan` can fail now on an address or a home folder with an accented letter. If the address may be public, add it to `allowed_emails`.
- `scan` can also fail now on a web path written with escapes that looks like a home folder, such as `\/home\/index` in a script. `/home/index` without escapes already failed in v0.1.3.
- If your configuration has an unknown key, a repeated key or a path in `exclude`, it is now an error (exit 2). Correct it.
- In GitHub Actions, set `fetch-depth: 0` in `actions/checkout`: `audit-history` now refuses a shallow clone.
- If you set those two variables to keep the time of the export out of the public commit, change the commit of the copy before you push it, with the identity of your `prep.json`, and run `audit-history` again. `TZ=UTC` before `export` hides only the time zone.

  ```sh
  GIT_COMMITTER_DATE="2020-01-01T00:00:00Z" git -C ../my-public-project -c user.name="Jane Doe" -c user.email="jane@example.com" commit --amend --no-edit --no-gpg-sign --date="2020-01-01T00:00:00Z"
  ```

What it still does not find is under "Limits" in the README. A clean result is not proof that nothing private is left.

## [v0.1.3](https://github.com/mateopinto56-go/public-repo-prep/releases/tag/v0.1.3) - 2026-12-22

### Fix: `scan` warns again about files it can only guess how to read

**Affected.** v0.1.2.

**What happened.** v0.1.2 started reading files that are not UTF-8 or UTF-16 as Windows-1252, and stopped giving the warning that v0.1.1 gave for them. In a file saved in another encoding, such as Windows-1251, Shift-JIS or GB18030, a forbidden term with letters outside plain ASCII (accents included) could be missed, and `scan` said "clean" without a word.

### What changed.

- Those files are still read as Windows-1252, so keys, paths and other plain ASCII text are found, and each one now gives a warning. A file that really is in Windows-1252 or Latin-1 gives it too: save it as UTF-8 to avoid it.
- A named pipe, a socket or any other special file is now a problem, with exit code 1, instead of being skipped in silence.
- One-byte text that starts with the bytes `FF FE` is now scanned.
- A folder that can be listed but not entered is reported once as a problem.

**What to do.** If you scanned with v0.1.2 and your list has terms with letters outside plain ASCII (accents included), scan again and read every warning.

## [v0.1.2](https://github.com/mateopinto56-go/public-repo-prep/releases/tag/v0.1.2) - 2026-12-22

### Fix: `scan` could say "clean" about files it had not really checked

**Affected.** v0.1.0, v0.1.1 and `main` before this release. **Please update and scan again.**

**What got through.** `public-prep scan` could report "clean" with exit code 0 when a key or any other forbidden text was in one of the files below. `export` uses the same scan, so it copied the ones it could read:

- a UTF-16 file without a byte order mark: **no warning at all**;
- a folder it had no permission to read: **no warning at all** from `scan`;
- a UTF-16 file with a byte order mark, a UTF-32 file, a Windows or Latin-1 text file with accents, or a file it could not read: only a "not analyzed" warning, easy to miss.

### What changed.

- UTF-16 with a byte order mark and one-byte Windows or Latin text are now scanned.
- UTF-32, and UTF-16 without the mark, are still not scanned, but now give the "not analyzed" warning.
- A file or folder that cannot be read now counts as a problem, with exit code 1.

**What to do if you already exported.** Scan the source again with this version and read every "not analyzed" warning. If a key shows up and the repository was pushed, rotate the key first: deleting the file does not undo the leak.

**Still not caught.** Four cases still give "clean" without a warning:

- a forbidden term with letters outside plain ASCII (accents included) in a file that is not UTF-8, UTF-16 or Windows-1252, for example Windows-1251, Shift-JIS or GB18030: the file is now read as Windows-1252, so keys and other plain ASCII text are found, but that term is not. v0.1.1 did warn about these files;
- such a term in an encoding that uses only ASCII bytes, such as ISO-2022-JP or UTF-7, as in earlier versions;
- a named pipe (FIFO), which is skipped;
- a malformed file that starts with the bytes `FF FE` but continues as one-byte text. v0.1.1 did warn about this one.

## [v0.1.1](https://github.com/mateopinto56-go/public-repo-prep/releases/tag/v0.1.1) - 2026-12-22

### Security fix: `export` could copy `.env` into the public repository

**What happened.** If your config had its own `exclude` list and that list did not contain `.env`, `public-prep export` copied every `.env` file into the new repository and committed it, with exit code 0 and no warning. A custom list replaced the default one instead of adding to it. The export stopped only if the file's content matched a known secret pattern; lines such as `DB_PASSWORD=...` did not.

**Affected.** Every version since the first one (2026-12-04), including v0.1.0. Not affected: exports without a config, or with a list that includes `.env`, as `examples/prep.example.json` does. Before 2026-12-09 (before v0.1.0), a custom list without `.git` could also copy the old git history.

### What to do if you exported with your own list.
1. In each exported repository run `git log --all --name-only --format= | sort -u | grep -i '\.env'`.
2. If a `.env` with real values shows up and the repository was pushed, treat those values as leaked: **rotate every key and password first**. Deleting the file or rewriting history does not undo the leak.
3. Then remove the file from the history, or export again with this version.

**What changed.** `.git` and `.env` are now never copied, whatever your list says. If you published a file or folder named `.env` on purpose, add it by hand.

**Still your job.** Variants such as `.env.local` or `.env.production`, and files such as `.npmrc`, `.netrc` or key files, are copied unless you exclude them. Add them to `exclude` and review the result before you push.

## [v0.1.0](https://github.com/mateopinto56-go/public-repo-prep/releases/tag/v0.1.0) - 2026-12-11

### What's Changed
- Enable Dependabot for GitHub Actions ([#1](https://github.com/mateopinto56-go/public-repo-prep/pull/1))
- Add CONTRIBUTING guide ([#4](https://github.com/mateopinto56-go/public-repo-prep/pull/4))
- fix(public-prep): always exclude .git from export, even with a custom exclude list ([#13](https://github.com/mateopinto56-go/public-repo-prep/pull/13))
- chore(deps): bump actions/checkout from 4 to 7 by dependabot[bot] ([#3](https://github.com/mateopinto56-go/public-repo-prep/pull/3))
- chore(deps): bump actions/setup-python from 5 to 7 by dependabot[bot] ([#2](https://github.com/mateopinto56-go/public-repo-prep/pull/2))
- fix(audit-history): don't flag the commit subject as a trailer ([#17](https://github.com/mateopinto56-go/public-repo-prep/pull/17))
- docs: add FUNDING.yml and an install-for-you link ([#20](https://github.com/mateopinto56-go/public-repo-prep/pull/20))
