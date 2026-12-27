English | [Español](README.es.md)

# cmd-gif

Make a short terminal GIF for a README from commands that really run. You write the commands; `cmd-gif` runs them and draws what they print and their exit codes. With `--expect`, it writes no GIF when a command stops giving the exit code you show.

One Python file; the only dependency is Pillow. It opens no terminal window and needs no video tools.

## See it

![Terminal: cmd-gif runs two commands and writes the GIF; with --expect 0,0 the second command exits with 1 and nothing is written](docs/demo.gif)

This recording was made with `cmd-gif`.

## Usage

```sh
git clone https://github.com/mateopinto56-go/public-repo-prep.git && cd public-repo-prep/tools
uv run --script cmd-gif/bin/cmd-gif demo.gif 'echo hello' 'ls missing-file'
```

[uv](https://docs.astral.sh/uv/) installs Pillow for that run. Without uv: `pip install pillow` and `python3 cmd-gif/bin/cmd-gif demo.gif 'echo hello'`.

| Option | What it does |
|---|---|
| `--expect 0,1` | exit code each command must have; if one differs, it exits with 1 and writes nothing |
| `--cwd DIR` | folder where the commands run |
| `--seconds 5` | length of the recording |
| `--columns 92` | characters per line |
| `--timeout 120` | seconds each command may take |
| `--font FILE` | another monospaced font |

Exit codes: `0` GIF written, `1` a command took too long or gave another exit code, `2` it could not be done.

## Limits

- **It runs what you give it**, with your permissions. Do not pass commands you have not read.
- It shows the output that the commands print, keys and paths included. Look at the GIF before you publish it.
- The time is not real: typing and waiting are fitted into `--seconds`. Everything a command prints appears at once.
- Each command runs in its own shell, in the same folder: files stay, but `cd` and variables do not carry over.
- No colours and no programs that take over the screen or ask questions, such as `vim` or `top`. For that, use [vhs](https://github.com/charmbracelet/vhs) or [asciinema](https://github.com/asciinema/asciinema).
- About 34 lines fit in one picture. Characters that the font does not have, such as many emoji, come out as boxes.
- Written for macOS and Linux; not tested on Windows.

## Tests

```sh
uv run --no-project --with pillow bash cmd-gif/tests/run.sh
```

MIT, see [LICENSE](../../LICENSE).
