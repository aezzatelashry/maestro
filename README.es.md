<p align="center">
<img src="assets/banner.png" alt="Maestro: the strongest model plans and reviews, smaller models build" width="100%">
</p>

<p align="center">
<a href="LICENSE"><img src="assets/badges/license.svg" alt="License: Apache-2.0"></a>
<a href="https://github.com/aezzatelashry/maestro/releases/latest"><img src="assets/badges/version.svg" alt="Latest version"></a>
<a href="https://code.claude.com"><img src="assets/badges/claude-code.svg" alt="Claude Code plugin and skill"></a>
</p>

<p align="center">
Orquestación multimodelo atenta al costo para Claude Code
</p>

**Language:** [English](README.md) | [العربية](README.ar.md) | [Français](README.fr.md) | Español | [简体中文](README.zh-CN.md)

<!-- source-hash: 3a9a2483830e8ab5 -->

> Esta página es una traducción automática que ninguna persona hispanohablante ha revisado. El [README en inglés](README.md) es la referencia: si ambos textos difieren, el inglés es el correcto.

**Maestro** es un plugin de Claude Code. El modelo más fuerte disponible (Fable, u Opus cuando Fable no está disponible) planifica, dirige y revisa, y los modelos más pequeños (Opus, Sonnet, Haiku) construyen. Cada tarea va al modelo más pequeño que la resuelva bien.

La mayor parte del trabajo de implementación no necesita el modelo más caro. La revisión y el criterio sí. Maestro mantiene ambos separados.

Última versión: **3.10.1** (2026-12-07). Los cambios de cada versión están en [CHANGELOG.md](CHANGELOG.md).

## Cómo funciona

```mermaid
flowchart TD
    R["Su solicitud"] --> A["Amplificador de ideas<br>3 opciones"]
    A --> S["Afinador de solicitud<br>4 líneas, con supuestos"]
    S --> X["Prompt de ejecución<br>guardado como archivo<br>(mediano o grande)"]
    R -.->|"idea: ..."| C["Consejo<br>3 alternativas"]
    C -.->|"luego espera su aprobación"| X
    X --> P["Maestro planifica"]
    R -->|"corrección o cambio pequeño"| P
    P --> O["Opus<br>lógica difícil"]
    P --> M["Sonnet<br>desarrollo habitual"]
    P --> H["Haiku<br>trabajo mecánico"]
    O --> V["Maestro revisa"]
    M --> V
    H --> V
    V --> D["Hecho, con evidencia"]

    classDef maestro fill:#E8B04B,stroke:#101A2E,color:#101A2E,font-weight:bold
    classDef worker fill:#F4EBD9,stroke:#101A2E,color:#101A2E
    classDef io fill:#101A2E,stroke:#E8B04B,color:#F4EBD9
    class A,S,P,V maestro
    class C,O,M,H worker
    class R,X,D io
```

## La página de control

![Página de control de Maestro, vista Hoy, con datos de ejemplo](assets/dashboard.png)

Captura generada por `scripts/readme_assets.py` a partir del ledger de ejemplo en `assets/sample/`. Las cifras son datos de ejemplo, no mediciones.

Una página local para ver y gestionar Maestro sin abrir archivos a mano. Diga «لوحة الإدارة» (panel de administración) o ejecute `python3 scripts/ui.py` desde la carpeta del plugin (Windows: `py -3 scripts\ui.py`). El servidor escucha solo en `127.0.0.1` y no hace ninguna conexión saliente. Más información en [docs/control-page.md](docs/control-page.md).

## Instalación

Hay dos formas. Elija una, no ambas.

### A. Como plugin (recomendado)

Dentro de Claude Code:

```
/plugin marketplace add aezzatelashry/maestro
/plugin install elashry-maestro@maestro
```

Para actualizar más adelante:

```
/plugin marketplace update maestro
```

Ejecute: `/elashry-maestro:maestro`

### B. Como skill independiente

La skill independiente se llama **Elashry Pro Maestro-skill** (`elashry-pro-maestro-skill`). Descargue `elashry-pro-maestro-skill.zip` desde la [última versión](https://github.com/aezzatelashry/maestro/releases/latest) y descomprímalo en `~/.claude/skills/`, o ejecute los comandos siguientes.

Para actualizar, elimine `~/.claude/skills/elashry-pro-maestro-skill` y repita el proceso.

macOS / Linux:

```bash
curl -L -o /tmp/elashry-pro-maestro-skill.zip https://github.com/aezzatelashry/maestro/releases/latest/download/elashry-pro-maestro-skill.zip
mkdir -p ~/.claude/skills && unzip -o /tmp/elashry-pro-maestro-skill.zip -d ~/.claude/skills
```

Windows (PowerShell):

```powershell
Invoke-WebRequest https://github.com/aezzatelashry/maestro/releases/latest/download/elashry-pro-maestro-skill.zip -OutFile "$env:TEMP\elashry-pro-maestro-skill.zip"
Expand-Archive "$env:TEMP\elashry-pro-maestro-skill.zip" "$HOME\.claude\skills" -Force
```

Ejecute: `/elashry-pro-maestro-skill`

Maestro necesita Claude Code. El plugin necesita además Python 3.10 o superior, solo biblioteca estándar. Consulte [requisitos e instalación](docs/requirements-and-install.md). Los hooks, que escriben el ledger, y los cinco agentes incluidos vienen solo con el plugin, no con la skill independiente.

## Primer uso

Diga "maestro" o «المايسترو» (el maestro), o ejecute el comando que corresponda a la forma de instalación. Todo lo demás se pide con palabras corrientes, sin comandos que memorizar.

- Con una tarea, Maestro la ejecuta. Con un saludo o sin nada concreto, muestra un menú de opciones («القائمة», el menú).
- Toda solicitud que construya algo nuevo muestra primero el amplificador de ideas: la solicitud tal como se pidió, una versión más grande y un enfoque distinto. «زي ما قلت» (tal como lo pedí) la ejecuta tal cual.
- «فكرة: ...» (idea) o `idea: ...` inicia el modo consejo: tres alternativas y un prompt de ejecución, y luego se detiene a la espera de aprobación.
- «ورّيني الخطة الأول» (muéstreme primero el plan) entrega solo el plan, sin ejecutores hasta que se apruebe. «صرفنا قد إيه» (cuánto gastamos) entrega el informe de gasto y calidad a partir del ledger.

## Qué hace

| Modo | Qué hace | Detalles |
|---|---|---|
| Planificar y revisar | Dimensiona la solicitud, escribe un plan como tabla de tareas, asigna cada tarea al modelo más pequeño que la resuelva bien y revisa el trabajo por sí mismo: el diff y las comprobaciones, no el informe del ejecutor | [modos](docs/modes.md) |
| Amplificador de ideas | Toda solicitud que construya algo nuevo: la solicitud tal como se pidió, una versión más grande y un enfoque distinto, cada uno con el movimiento que lo produjo, como opciones (`references/amplify.md`) | [modos](docs/modes.md) |
| Afinador de solicitud | «فهمت طلبك كده» (así entendí su solicitud) en cuatro líneas (objetivo, resultado, límites, qué significa terminado) con supuestos escritos; está diseñado para detenerse solo cuando un supuesto erróneo implicaría rehacer el trabajo, enviar algo al exterior o algo irreversible (`references/sharpen.md`) | [modos](docs/modes.md) |
| Prompt instantáneo | Un archivo de prompt de ejecución con una plantilla fija (nueve secciones, con la entrega), sin consejo y sin una segunda parada; el archivo indica que no hubo crítica independiente (`references/templates/prompt.md`) | [modos](docs/modes.md) |
| Cada mensaje | Un hook le recuerda al modelo, en cada mensaje, que lo clasifique como pregunta, cambio pequeño o construcción, y que empiece la respuesta con una línea de estado; un solo objetivo a la vez, los demás esperan en una cola, y se detiene antes de cualquier trabajo fuera del objetivo que usted no pidió. Un contador de ejecución muestra estimaciones con su fuente escrita al lado (`references/every-message.md`); son instrucciones para el modelo, no probadas en uso real, y `{"every_message": false}` las desactiva | [modes](docs/modes.md) |
| Modo consejo | Una idea se convierte en tres alternativas y un prompt de ejecución, con tres tamaños: rápido, estándar y completo | [consejo](docs/council.md) |
| Documentos | Respuestas a licitaciones, submittals, informes de proyecto, presentaciones y BOQ. Cada cifra se rastrea hasta su fuente y no se inventa nada | [modos](docs/modes.md) |
| Página de control | Una página local para el ledger, las ideas, sus reglas y la verificación de la configuración | [página de control](docs/control-page.md) |
| Ledger e informe | Cada ejecución de un subagente se registra mediante un hook como una fila en `~/.claude/maestro/ledger.jsonl`; el informe resume por modelo y tipo | [ledger](docs/ledger.md) |
| Inventario | Una lista de solo lectura de plugins, skills, servidores MCP y hooks instalados | [inventario](docs/inventory.md) |

## Documentación

Cada página existe también en árabe, en `docs/ar/`. Los demás idiomas enlazan a las páginas en inglés.

| Página | Contenido | Árabe |
|---|---|---|
| [Qué hace y cómo usarlo](docs/modes.md) | Cada modo y las palabras que lo inician | [ar](docs/ar/modes.md) |
| [Modo consejo](docs/council.md) | Tamaños, asientos, costo medido | [ar](docs/ar/council.md) |
| [Página de control](docs/control-page.md) | Secciones, seguridad, qué puede escribir | [ar](docs/ar/control-page.md) |
| [Ledger e informe](docs/ledger.md) | Los comandos del ledger, cobertura de Fable, prioridades | [ar](docs/ar/ledger.md) |
| [Inventario](docs/inventory.md) | Qué lista el inventario y el bloque de lo que vale la pena revisar | [ar](docs/ar/inventory.md) |
| [Requisitos e instalación](docs/requirements-and-install.md) | Requisitos y las dos formas de instalación | [ar](docs/ar/requirements-and-install.md) |
| [Hooks](docs/hooks.md) | Los cuatro hooks, cómo desactivarlos, la línea de estado | [ar](docs/ar/hooks.md) |
| [Archivos y archivos privados](docs/files.md) | Qué hay en el repositorio y en `~/.claude/maestro/` | [ar](docs/ar/files.md) |
| [Limitaciones conocidas](docs/limitations.md) | La lista completa | [ar](docs/ar/limitations.md) |
| [Si viene de fable-conductor](docs/migrating.md) | Cómo pasar desde la skill retirada | [ar](docs/ar/migrating.md) |

## Limitaciones conocidas

- Varios modos son instrucciones para el modelo, no código con cumplimiento garantizado. El amplificador de ideas, el afinador de solicitud, el prompt instantáneo y la actualización «cada mensaje» no se han probado en uso real, y los modos menú, solo plan, watch, dashboard, audit, owner profile y evolve no se han ejecutado de principio a fin.
- Los hooks registran e informan; no pueden obligar al modelo a usar una herramienta ni a seguir una regla.
- Windows: la suite de pruebas completa se ejecutó en un runner de Windows de GitHub Actions el 2026-12-07 (Python 3.10, 3.12 y 3.14), y los hooks se probaron a mano en una sola máquina con Windows 11. No probados: una máquina Windows real en uso diario, una carpeta en OneDrive o un recurso de red compartido, un antivirus que bloquea archivos, y macOS. Las comprobaciones solo se ejecutan en Windows.
- Las traducciones distintas del inglés y el árabe son traducciones automáticas que ninguna persona que hable el idioma ha revisado. El inglés es la referencia.

352 pruebas automáticas se ejecutan en Windows en GitHub Actions, además de `ruff check` y `ruff format --check`. La lista completa está en [docs/limitations.md](docs/limitations.md).

## Licencia

Copyright 2026 Ahmed Elashry. Licencia [Apache License 2.0](LICENSE).

Se puede usar, modificar y compartir Maestro, incluso con fines comerciales. Si se comparte una copia o una versión modificada, se debe:

- incluir los archivos [LICENSE](LICENSE) y [NOTICE](NOTICE), que llevan el nombre del autor;
- marcar los archivos modificados.
