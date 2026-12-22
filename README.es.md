[English](README.md) | Español

# public-repo-prep

Prepara un árbol de trabajo privado para publicarlo. `public-prep` busca lo que no debe hacerse público y exporta una copia con un historial nuevo de un solo commit, con la identidad que configures. Nunca hace push.

- `scan`: términos prohibidos (tu lista), rutas absolutas personales, correos que no estén en la lista permitida y cadenas con aspecto de secreto y enlaces simbólicos (se rechazan). Lee **solo archivos de texto**: UTF-8, UTF-16 con marca de orden de bytes y codificaciones de un byte de Windows/Latin. Los binarios y el texto con bytes nulos, como UTF-32, dan un aviso: revísalos tú. Cualquier otra codificación (por ejemplo Windows-1251, Shift-JIS o GB18030) se lee como Windows-1252 sin aviso, así que el análisis puede pasar por alto lo que dice. Un archivo o carpeta que no se puede leer cuenta como problema, igual que lo que no es un archivo o carpeta normal, como una tubería con nombre.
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
