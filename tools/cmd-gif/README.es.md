[English](README.md) | Español

# cmd-gif

Haz un GIF corto de terminal para tu README con órdenes que se ejecutan de verdad. Tú escribes las órdenes; `cmd-gif` las ejecuta y dibuja lo que imprimen y su código de salida. Con `--expect`, no escribe el GIF si una orden deja de dar el código que enseñas.

Un solo archivo de Python; la única dependencia es Pillow. No abre ninguna ventana de terminal ni necesita programas de vídeo.

## Míralo

![Terminal: cmd-gif ejecuta dos órdenes y escribe el GIF; con --expect 0,0 la segunda orden sale con 1 y no se escribe nada](docs/demo.gif)

Esta grabación se hizo con `cmd-gif`.

## Uso

```sh
git clone https://github.com/mateopinto56-go/public-repo-prep.git && cd public-repo-prep/tools
uv run --script cmd-gif/bin/cmd-gif demo.gif 'echo hola' 'ls no-existe'
```

[uv](https://docs.astral.sh/uv/) instala Pillow para esa ejecución. Sin uv: `pip install pillow` y `python3 cmd-gif/bin/cmd-gif demo.gif 'echo hola'`.

| Opción | Qué hace |
|---|---|
| `--expect 0,1` | código de salida que debe dar cada orden; si uno cambia, sale con 1 y no escribe nada |
| `--cwd CARPETA` | carpeta donde se ejecutan las órdenes |
| `--seconds 5` | duración de la grabación |
| `--columns 92` | caracteres por línea |
| `--timeout 120` | segundos que puede tardar cada orden |
| `--font ARCHIVO` | otra letra de ancho fijo |

Códigos de salida: `0` GIF escrito, `1` una orden tardó demasiado o dio otro código, `2` no se pudo hacer.

## Límites

- **Ejecuta lo que le des**, con tus permisos. No le pases órdenes que no hayas leído.
- Enseña lo que imprimen las órdenes, también claves y rutas. Mira el GIF antes de publicarlo.
- El tiempo no es real: escribir y esperar se ajustan a `--seconds`. Lo que imprime cada orden aparece de golpe.
- Cada orden corre en su propia sesión, en la misma carpeta: los archivos se quedan, pero `cd` y las variables no pasan a la siguiente.
- Sin colores ni programas que ocupan la pantalla o hacen preguntas, como `vim` o `top`. Para eso, usa [vhs](https://github.com/charmbracelet/vhs) o [asciinema](https://github.com/asciinema/asciinema).
- En una imagen caben unas 34 líneas. Los caracteres que la letra no tiene, como muchos emojis, salen como cuadros.
- Hecho para macOS y Linux; sin probar en Windows.

## Pruebas

```sh
uv run --no-project --with pillow bash cmd-gif/tests/run.sh
```

MIT, ver [LICENSE](../../LICENSE).
