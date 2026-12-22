English | [Español](README.es.md)

# public-repo-prep

Prepare a private working tree for publication. `public-prep` scans for things that should not go public, then exports a copy with a brand new one-commit history under the identity you configure. It never pushes.

- `scan`: forbidden terms (your list), personal absolute paths, e-mail addresses not on an allow list, secret-looking strings, and symlinks (rejected). It reads **text files only**: binaries are skipped with a warning, so check them yourself.
- `export`: scan the source, refuse (creating nothing) if anything is found, otherwise copy, create a single commit (no trailers) and run `gitleaks` if it is installed. `.git` and `.env` are never copied; your own `exclude` list replaces the other defaults. Variants such as `.env.local` are copied unless you exclude them.
- `audit-history`: every commit must carry the configured author and committer, with no coauthor lines or other trailers.

## Install

```sh
git clone <this repo> && cd public-repo-prep && chmod +x bin/public-prep
```

Python 3.8+ and git. Optional: [gitleaks](https://github.com/gitleaks/gitleaks).

## Example

```sh
cp examples/prep.example.json prep.json   # edit identity and forbidden terms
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
