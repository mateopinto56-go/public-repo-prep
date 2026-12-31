English | [Español](README.es.md)

# public-repo-prep

Scan a private project for what should not go public, then export a copy with a brand new one-commit history. It never pushes.

- `scan` reports the usual kinds of secret, personal paths, e-mail addresses and your own forbidden terms. It does not detect other secrets, such as passwords: see [what `scan` looks for](#what-scan-looks-for).
- `export` scans, copies the folder and makes a single commit under the identity you configure. If the scan finds anything, it creates nothing.
- `audit-history` checks the author and the message of every commit and tag.

## Try it with one command

```sh
uv run -q --script https://raw.githubusercontent.com/mateopinto56-go/public-repo-prep/v0.3.1/bin/public-prep scan my-project
```

Replace `my-project` with your folder. It only reads, and exits with 1 if it finds something. You need [uv](https://docs.astral.sh/uv/); there is nothing to clone.

![Terminal: public-prep finds a made-up key and a personal path in settings.py: 2 problems](docs/demo.gif)

## Install

```sh
git clone https://github.com/mateopinto56-go/public-repo-prep.git && cd public-repo-prep && chmod +x bin/public-prep
```

Python 3.8+ and git 2.28 or newer. Optional: [gitleaks](https://github.com/gitleaks/gitleaks) 8.19.1 or newer.

## Example

```sh
cp examples/prep.example.json prep.json
```

Edit the identity and the forbidden terms in `prep.json`. A key it does not know, or one that appears twice, is an error (exit 2). Then:

```sh
bin/public-prep scan ../my-private-project --config prep.json
bin/public-prep export ../my-private-project ../my-public-project --config prep.json
bin/public-prep audit-history ../my-public-project --config prep.json
```

## What `scan` looks for

- Forbidden terms (your list), personal absolute paths, e-mail addresses not on an allow list, and symlinks (rejected).
- The usual kinds of secret: private key blocks, also PGP ones, AWS access key IDs, Slack bot, user and app tokens and webhooks, and Supabase `sb_secret_` keys (not `service_role`).
- Keys of GitHub, GitLab, npm, PyPI, OpenAI, OpenRouter, Anthropic, Hugging Face, Stripe (live), SendGrid, DigitalOcean, Databricks, Grafana (service accounts), Linear, Notion, Perplexity, PlanetScale, Postman, RubyGems, Sentry (users), Shopify, HashiCorp Vault, 1Password (service accounts) and Brevo.
- It does not detect other secrets, such as passwords, and every run says so. Google API keys (`AIza...`) are not reported, because a Firebase web app [carries one in public](https://firebase.google.com/docs/projects/api-keys).
- In file names it looks for your forbidden terms and those kinds of secret, and warns about e-mail addresses.
- It skips what `export` leaves out (`.git`, `.env` and your `exclude` list), so `clean` says nothing about those.
- It reads **text files only**: UTF-8 and UTF-16 with a byte order mark. Binaries and text with null bytes, such as UTF-32, get a warning, so check them yourself.
- Any other file that is not valid UTF-8 is read as Windows-1252, also with a warning, because the scan can miss what it says in another encoding; a file that really is Windows-1252 or Latin-1 gets the warning too, and the exit code does not change.
- Encodings that use only ASCII bytes, such as ISO-2022-JP or UTF-7, give no warning.
- A file or folder that cannot be read counts as a problem, and so does anything that is not a regular file or folder, such as a named pipe.
- A folder that has been deleted is an error (exit code 2), even if you are still inside it.
- If it finds no problem but could not check any text file, `scan` exits with 2.

## What `export` does

- It scans the source and refuses (creating nothing) if the scan finds anything.
- Otherwise it copies, creates a single commit with your `commit_message` and runs `gitleaks` if it is installed (a warning tells you when it is not).
- If `gitleaks` finds something, the command fails and says where the copy is: do not publish it.
- Your global Git hooks and ignore rules still apply: if the new commit does not pass `audit-history`, for example because a hook or your `commit_message` adds trailers, the command fails.
- If a hook changes the message or the files of the commit in any other way, a warning says what.
- A file that `.gitignore` covers is copied but not committed, with a warning. `.git` and `.env` are never copied, in any capitals; your own `exclude` list replaces the other defaults.
- Each pattern is compared with one file or folder name: `private` and `private/` both leave out anything with that name.
- A path such as `private/*` could never match, so it is an error (exit 2).
- A pattern of yours that left nothing out, for example because of a typing error, gives a warning (unless it is also one of the default ones), and so does each name that only differs from a pattern in its capital letters.
- Variants such as `.env.local` are copied unless you exclude them, and a warning names each one; samples such as `.env.example` give no warning.

## What `audit-history` checks

- Every commit on branches and tags, also Git notes and the remote branches you have fetched, must carry the configured author and committer, with no coauthor lines or other trailers, and no forbidden term in its message.
- A message that cannot be read in the encoding its commit declares is a problem too.
- Annotated tags must carry the same identity, and no forbidden term in their message either.
- A shallow clone is an error (exit 2), because part of its history is missing: run `git fetch --unshallow`, or set `fetch-depth: 0` in `actions/checkout`.

## Limits

- It exports the folder as it is on your disk, also files you never committed. It warns about submodules, and about files that your repository ignores but the new commit has.
- A forbidden term is found with other capital letters, in both Unicode forms of an accent, and behind JSON, HTML or URL escapes. It is not found without its accent (`Garcia` for `García`), split between two lines, or inside base64, images and compressed files.
- A space at an end of a forbidden term is the end of a word: `" ai "` finds `(AI)` and not `said`, and `"ai"` finds both.
- A forbidden term with a hyphen is not found when the text has another dash: `acme-corp` does not find it with an en dash or a non-breaking hyphen (U+2011).
- JSON, HTML and URL escapes are undone once, also for paths, addresses and keys. Not undone: an escape inside another one, Latin-1 URL escapes (`Garc%EDa`), octal ones (`\303\255`), `\u{ed}`, and any escape inside a file name (`Garc%C3%ADa.txt`).
- It finds home folders and addresses with Latin, Greek or Cyrillic letters (`Ángel`, `josé@corp.test`). It does not find a macOS or Linux home folder whose user name starts with a letter of another script, such as Chinese or Arabic, or an address with such a letter next to the `@`, or whose domain ends in letters that are not A to Z, such as `.рф` or `.ελ`. In a file name the extension reads as part of the address, so `jane@example.com.mx` gives no warning when `jane@example.com` is allowed.
- The new commit is never signed, even if your Git configuration signs commits: a signature would carry your real key.
- The new commit carries the date, the time and the time zone of the moment you export. `GIT_AUTHOR_DATE` and `GIT_COMMITTER_DATE` are ignored, so that a hook cannot pass on the date of a private commit. `TZ=UTC` before the command hides the time zone, not the time. To set another date, change the commit of the copy before you push it, with the identity of your `prep.json`, and run `audit-history` again:

  ```sh
  GIT_COMMITTER_DATE="2020-01-01T00:00:00Z" git -C ../my-public-project -c user.name="Jane Doe" -c user.email="jane@example.com" commit --amend --no-edit --no-gpg-sign --date="2020-01-01T00:00:00Z"
  ```
- `audit-history` does not read the names of branches and tags, the text of Git notes, stashes, the replacements of `git replace` (a warning says when there are any), or a tag that is only reached through another tag. In a single-branch clone it only sees what was fetched. It does not undo escapes, nor read the tag that a merge of a signed tag keeps inside its commit.
- A clean result is not proof that nothing private is left: read the copy before you push it.

## Also in this repository

- [`cmd-gif`](tools/cmd-gif/README.md): make a short terminal GIF for a README from commands that really run.

## Tests

```sh
uv run --no-project --with pillow bash tests/run.sh
```

## License

MIT, see [LICENSE](LICENSE).

---

Want it set up for you? → [We install it for you](https://github.com/mateopinto56-go/agent-ops-toolkit/blob/main/docs/lo-instalamos.md?utm_source=github&utm_medium=readme&utm_campaign=public-repo-prep)
