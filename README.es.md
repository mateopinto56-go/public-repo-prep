[English](README.md) | Español

# public-repo-prep

Prepara un árbol de trabajo privado para publicarlo. `public-prep` busca lo que no debe hacerse público y exporta una copia con un historial nuevo de un solo commit, con la identidad que configures. Nunca hace push.

- `scan`: términos prohibidos (tu lista), rutas absolutas personales, correos que no estén en la lista permitida y cadenas con aspecto de secreto y enlaces simbólicos (se rechazan). Lee **solo archivos de texto**: los binarios se omiten con un aviso, revísalos tú.
- `export`: analiza el origen, se niega (sin crear nada) si encuentra algo; si no, copia, crea un único commit (sin trailers) y ejecuta `gitleaks` si está instalado. `.git` y `.env` nunca se copian; tu propia lista `exclude` reemplaza al resto de la lista de fábrica. Variantes como `.env.local` se copian si no las excluyes.
- `audit-history`: cada commit debe llevar el autor y el committer configurados, sin líneas de coautor ni otros trailers.

## Instalación

```sh
git clone <este repositorio> && cd public-repo-prep && chmod +x bin/public-prep
```

Python 3.8+ y git. Opcional: [gitleaks](https://github.com/gitleaks/gitleaks).

## Ejemplo

```sh
cp examples/prep.example.json prep.json   # edita identidad y términos prohibidos
bin/public-prep scan ../my-private-project --config prep.json
bin/public-prep export ../my-private-project ../my-public-project --config prep.json
bin/public-prep audit-history ../my-public-project --config prep.json
```

## Pruebas

```sh
bash tests/run.sh
```

## Licencia

MIT, ver [LICENSE](LICENSE).

---

¿Lo quieres montado en tu equipo o negocio? → [Lo instalamos por ti](https://github.com/mateopinto56-go/agent-ops-toolkit/blob/main/docs/lo-instalamos.md?utm_source=github&utm_medium=readme&utm_campaign=public-repo-prep)
