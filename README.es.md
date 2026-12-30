[English](README.md) | Español

# public-repo-prep

Analiza un proyecto privado en busca de lo que no debe hacerse público y exporta una copia con un historial nuevo de un solo commit. Nunca hace push.

- `scan` avisa de las clases de secreto más comunes, rutas personales, correos y tus propios términos prohibidos. No detecta otros secretos, como contraseñas: mira [lo que busca `scan`](#lo-que-busca-scan).
- `export` analiza la carpeta, la copia y crea un único commit con la identidad que configures. Si el análisis encuentra algo, no crea nada.
- `audit-history` comprueba el autor y el mensaje de cada commit y cada etiqueta.

## Pruébalo con una sola orden

```sh
uv run -q --script https://raw.githubusercontent.com/mateopinto56-go/public-repo-prep/v0.3.1/bin/public-prep scan my-project
```

Cambia `my-project` por tu carpeta. Solo lee, y sale con 1 si encuentra algo. Necesitas [uv](https://docs.astral.sh/uv/); no hay que clonar nada.

![Terminal: public-prep encuentra una clave inventada y una ruta personal en settings.py: 2 problemas](docs/demo.gif)

## Instalación

```sh
git clone https://github.com/mateopinto56-go/public-repo-prep.git && cd public-repo-prep && chmod +x bin/public-prep
```

Python 3.8+ y git 2.28 o posterior. Opcional: [gitleaks](https://github.com/gitleaks/gitleaks) 8.19.1 o posterior.

## Ejemplo

```sh
cp examples/prep.example.json prep.json
```

Edita la identidad y los términos prohibidos en `prep.json`. Una clave que no conoce, o que aparece dos veces, es un error (salida 2). Después:

```sh
bin/public-prep scan ../my-private-project --config prep.json
bin/public-prep export ../my-private-project ../my-public-project --config prep.json
bin/public-prep audit-history ../my-public-project --config prep.json
```

## Lo que busca `scan`

- Términos prohibidos (tu lista), rutas absolutas personales, correos que no estén en la lista permitida y enlaces simbólicos (se rechazan).
- Las clases de secreto más comunes: bloques de clave privada, también los de PGP, identificadores de clave de acceso de AWS, tokens de Slack de bot, de usuario y de app, y sus webhooks, y claves `sb_secret_` de Supabase (no la `service_role`).
- Claves de GitHub, GitLab, npm, PyPI, OpenAI, OpenRouter, Anthropic, Hugging Face, Stripe (las reales), SendGrid, DigitalOcean, Databricks, Grafana (cuentas de servicio), Linear, Notion, Perplexity, PlanetScale, Postman, RubyGems, Sentry (de usuario), Shopify, HashiCorp Vault, 1Password (cuentas de servicio) y Brevo.
- No detecta otros secretos, como contraseñas, y lo dice cada vez.
- Las claves de API de Google (`AIza...`) no se señalan, porque una web con Firebase [lleva una a la vista](https://firebase.google.com/docs/projects/api-keys).
- En los nombres de archivo busca tus términos prohibidos y esas clases de secreto, y avisa de los correos.
- Se salta lo que `export` deja fuera (`.git`, `.env` y tu lista `exclude`), así que `clean` no dice nada de eso.
- Lee **solo archivos de texto**: UTF-8 y UTF-16 con marca de orden de bytes. Los binarios y el texto con bytes nulos, como UTF-32, dan un aviso: revísalos tú.
- Cualquier otro archivo que no sea UTF-8 válido se lee como Windows-1252, también con aviso, porque en otra codificación el análisis puede pasar por alto lo que dice; un archivo que de verdad es Windows-1252 o Latin-1 también avisa, y el código de salida no cambia.
- Las codificaciones que solo usan bytes ASCII, como ISO-2022-JP o UTF-7, no dan aviso.
- Un archivo o carpeta que no se puede leer cuenta como problema, igual que lo que no es un archivo o carpeta normal, como una tubería con nombre.
- Una carpeta que ya se borró es un error (código de salida 2), aunque sigas dentro de ella.
- Si no encuentra ningún problema pero tampoco pudo comprobar ningún archivo de texto, `scan` sale con 2.

## Lo que hace `export`

- Analiza el origen y se niega (sin crear nada) si el análisis encuentra algo.
- Si no, copia, crea un único commit con tu `commit_message` y ejecuta `gitleaks` si está instalado (si no lo está, avisa).
- Si `gitleaks` encuentra algo, la orden falla y dice dónde quedó la copia: no la publiques.
- Tus hooks globales de Git y tus reglas de ignorados siguen actuando: si el commit nuevo no pasa `audit-history`, por ejemplo porque un hook o tu `commit_message` añade trailers, la orden falla.
- Si un hook cambia de otra forma el mensaje o los archivos del commit, un aviso dice qué.
- Un archivo cubierto por `.gitignore` se copia pero no entra en el commit, con un aviso.
- `.git` y `.env` nunca se copian, con cualquier combinación de mayúsculas; tu propia lista `exclude` reemplaza al resto de la lista de fábrica.
- Cada patrón se compara con el nombre de un archivo o carpeta: `private` y `private/` dejan fuera todo lo que se llame así.
- Una ruta como `private/*` no coincidiría nunca, así que es un error (salida 2).
- Un patrón tuyo que no dejó nada fuera, por ejemplo por una errata, da un aviso (salvo que también sea uno de los de fábrica), igual que cada nombre que solo se diferencia de un patrón en las mayúsculas.
- Variantes como `.env.local` se copian si no las excluyes, y un aviso nombra cada una; las plantillas como `.env.example` no dan aviso.

## Lo que comprueba `audit-history`

- Cada commit de las ramas y las etiquetas, también de las notas de Git y de las ramas remotas que hayas traído, debe llevar el autor y el committer configurados, sin líneas de coautor ni otros trailers y sin términos prohibidos en el mensaje.
- Un mensaje que no se puede leer en la codificación que declara su commit también es un problema.
- Las etiquetas anotadas deben llevar la misma identidad y tampoco pueden tener términos prohibidos en su mensaje.
- Un clon superficial es un error (salida 2), porque le falta parte del historial: ejecuta `git fetch --unshallow`, o pon `fetch-depth: 0` en `actions/checkout`.

## Límites

- Exporta la carpeta tal como está en tu disco, también los archivos que nunca subiste a un commit. Avisa de los submódulos y de los archivos que tu repositorio ignora pero entran en el commit nuevo.
- Un término prohibido se encuentra con otras mayúsculas, en las dos formas Unicode de una tilde y detrás de escapes de JSON, HTML o URL. No se encuentra sin su tilde (`Garcia` por `García`), partido entre dos líneas, ni dentro de base64, imágenes o archivos comprimidos.
- Un espacio en un extremo de un término prohibido es el final de una palabra: `" ai "` encuentra `(AI)` y no `said`, y `"ai"` encuentra los dos.
- Un término prohibido con guion no se encuentra si el texto lleva otro guion: `acme-corp` no lo encuentra con guion medio ni con guion de no separación (U+2011).
- Los escapes de JSON, HTML y URL se deshacen una vez, también para rutas, correos y claves. No se deshacen: un escape dentro de otro, los de URL en Latin-1 (`Garc%EDa`), los octales (`\303\255`), `\u{ed}`, ni ningún escape dentro de un nombre de archivo (`Garc%C3%ADa.txt`).
- Encuentra carpetas personales y correos con letras latinas, griegas o cirílicas (`Ángel`, `josé@corp.test`). No encuentra una carpeta personal de macOS o Linux cuyo usuario empieza por una letra de otra escritura, como la china o la árabe, ni un correo con una letra así junto a la arroba, ni un correo cuyo dominio termina en letras que no son de la A a la Z, como `.рф` o `.ελ`. En un nombre de archivo la extensión se lee como parte del correo, así que `jane@example.com.mx` no da aviso si `jane@example.com` está permitido.
- El commit nuevo nunca va firmado, aunque tu configuración de Git firme los commits: una firma llevaría tu clave real.
- El commit nuevo lleva la fecha, la hora y la zona horaria del momento en que exportas. `GIT_AUTHOR_DATE` y `GIT_COMMITTER_DATE` se ignoran, para que un hook no pueda pasarle la fecha de un commit privado. `TZ=UTC` delante de la orden oculta la zona horaria, no la hora. Para poner otra fecha, cambia el commit de la copia antes de subirla, con la identidad de tu `prep.json`, y vuelve a ejecutar `audit-history`:

  ```sh
  GIT_COMMITTER_DATE="2020-01-01T00:00:00Z" git -C ../my-public-project -c user.name="Jane Doe" -c user.email="jane@example.com" commit --amend --no-edit --no-gpg-sign --date="2020-01-01T00:00:00Z"
  ```
- `audit-history` no lee los nombres de ramas y etiquetas, el texto de las notas de Git, los stashes, los reemplazos de `git replace` (un aviso dice si los hay) ni una etiqueta a la que solo se llega por otra. En un clon de una sola rama solo ve lo que se trajo. No deshace escapes, ni lee la etiqueta que guarda dentro el commit que fusiona una etiqueta firmada.
- Un resultado limpio no prueba que no quede nada privado: lee la copia antes de subirla.

## También en este repositorio

- [`cmd-gif`](tools/cmd-gif/README.es.md): hace un GIF corto de terminal para un README con órdenes que se ejecutan de verdad.

## Pruebas

```sh
uv run --no-project --with pillow bash tests/run.sh
```

## Licencia

MIT, ver [LICENSE](LICENSE).

---

¿Lo quieres montado en tu equipo o negocio? → [Lo instalamos por ti](https://github.com/mateopinto56-go/agent-ops-toolkit/blob/main/docs/lo-instalamos.md?utm_source=github&utm_medium=readme&utm_campaign=public-repo-prep)
