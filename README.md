English | [Español](README.es.md)

# public-repo-prep

Prepare a private working tree for publication. `public-prep` scans for things that should not go public, then exports a copy with a brand new one-commit history under the identity you configure. It never pushes.

- `scan`: forbidden terms (your list), personal absolute paths, e-mail addresses not on an allow list, symlinks (rejected), and six kinds of secret: AWS access key IDs, GitHub tokens, long API keys that start with `sk-`, Stripe live keys, Slack bot and user tokens, and private key blocks. It does not detect other secrets, such as passwords, and every run says so. In file names it only looks for your forbidden terms. It skips what `export` leaves out (`.git`, `.env` and your `exclude` list), so `clean` says nothing about those. It reads **text files only**: UTF-8 and UTF-16 with a byte order mark. Binaries and text with null bytes, such as UTF-32, get a warning, so check them yourself. Any other file that is not valid UTF-8 is read as Windows-1252, also with a warning, because the scan can miss what it says in another encoding; a file that really is Windows-1252 or Latin-1 gets the warning too, and the exit code does not change. Encodings that use only ASCII bytes, such as ISO-2022-JP or UTF-7, give no warning. A file or folder that cannot be read counts as a problem, and so does anything that is not a regular file or folder, such as a named pipe.
- `export`: scan the source, refuse (creating nothing) if the scan finds anything, otherwise copy, create a single commit with your `commit_message` and run `gitleaks` if it is installed (a warning tells you when it is not). If `gitleaks` finds something, the command fails and says where the copy is: do not publish it. Your global Git hooks and ignore rules still apply: if the new commit does not pass `audit-history`, for example because a hook or your `commit_message` adds trailers, the command fails, and a file that `.gitignore` covers is copied but not committed, with a warning. `.git` and `.env` are never copied; your own `exclude` list replaces the other defaults. Each pattern is compared with one file or folder name: `private` and `private/` both leave out anything with that name. A path such as `private/*` could never match, so it is an error (exit 2). A pattern of yours that left nothing out, for example because of a typing error, gives a warning, and so does each name that only differs from a pattern in its capital letters. Variants such as `.env.local` are copied unless you exclude them, and a warning names each one; samples such as `.env.example` give no warning.
- `audit-history`: every commit on branches and tags, also the remote branches you have fetched, must carry the configured author and committer, with no coauthor lines or other trailers. Annotated tags must carry the same identity. A shallow clone is an error (exit 2), because part of its history is missing: run `git fetch --unshallow`, or set `fetch-depth: 0` in `actions/checkout`.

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

## Tests

```sh
bash tests/run.sh
```

## License

MIT, see [LICENSE](LICENSE).

---

Want it set up for you? → [We install it for you](https://github.com/mateopinto56-go/agent-ops-toolkit/blob/main/docs/lo-instalamos.md?utm_source=github&utm_medium=readme&utm_campaign=public-repo-prep)
