<p align="center">
<img src="assets/banner.png" alt="Maestro: the strongest model plans and reviews, smaller models build" width="100%">
</p>

<p align="center">
<a href="LICENSE"><img src="assets/badges/license.svg" alt="License: Apache-2.0"></a>
<a href="https://github.com/aezzatelashry/maestro/releases/latest"><img src="assets/badges/version.svg" alt="Latest version"></a>
<a href="https://code.claude.com"><img src="assets/badges/claude-code.svg" alt="Claude Code plugin and skill"></a>
</p>

<p align="center">
Cost-aware multi-model orchestration for Claude Code<br>
توزيع الشغل على الموديلات حسب التكلفة في Claude Code
</p>

<table>
<tr>
<th width="50%">English</th>
<th width="50%" dir="rtl">العربية</th>
</tr>
<tr>
<td valign="top">

**Maestro** is a Claude Code plugin. The strongest model you have (Fable, or Opus when Fable is not available) plans, directs and reviews, and smaller models (Opus, Sonnet, Haiku) do the building. Each task goes to the smallest model that does it well.

Most implementation work does not need the most expensive model. Review and judgment do. Maestro keeps the two apart.

</td>
<td valign="top" dir="rtl">

**المايسترو** plugin لـ Claude Code. أقوى موديل متاح عندك (Fable، أو Opus لو Fable مش موجود) بيخطط ويوجّه ويراجع، والموديلات الأصغر (Opus وSonnet وHaiku) بتنفّذ. كل مهمة بتروح لأصغر موديل يعملها صح.

أغلب شغل التنفيذ ما يحتاجش أغلى موديل، لكن المراجعة والقرار محتاجينه. المايسترو بيفصل بينهم.

</td>
</tr>
</table>

## How it works · إزاي بيشتغل

```mermaid
flowchart LR
    R["Your request<br>طلبك"] --> P["Maestro plans<br>المايسترو بيخطط"]
    P --> O["Opus<br>hard logic<br>المنطق الصعب"]
    P --> S["Sonnet<br>regular builds<br>البناء العادي"]
    P --> H["Haiku<br>mechanical work<br>الشغل الآلي"]
    O --> V["Maestro reviews<br>المايسترو بيراجع"]
    S --> V
    H --> V
    V --> D["Done, with evidence<br>خلص، بالدليل"]

    classDef maestro fill:#E8B04B,stroke:#101A2E,color:#101A2E,font-weight:bold
    classDef worker fill:#F4EBD9,stroke:#101A2E,color:#101A2E
    classDef io fill:#101A2E,stroke:#E8B04B,color:#F4EBD9
    class P,V maestro
    class O,S,H worker
    class R,D io
```

## What it does · بيعمل إيه

<table>
<tr>
<td width="50%" valign="top">

- **Sizes the request** (small, medium, large or sensitive). The size decides which steps run, so a small edit does not get a full plan.
- **Writes a plan** as a task table: model, files, skills and the evidence that proves each task is done.
- **Routes by kind of work**, and tunes the routing over time from a log of real outcomes.
- **Writes a complete brief** for every executor, since the executor knows only what the brief says.
- **Reviews the work itself.** An executor's report is not evidence: Maestro reads the diff and runs the checks.
- **For large work**, writes a pre-mortem before dispatch and sends the result to an independent reviewer with a fresh context.
- **Has run limits.** If a task still fails after moving to a bigger model, or the plan grows too much, it stops and asks you.
- **Keeps state** in `docs/STATUS.md`, so a new session picks up where the last one stopped.
- **Handles documents too:** tender responses, submittals, project reports, decks and BOQs. Every figure is traced to its source, and nothing is invented.
- **Learns.** Lessons and the run log live in `~/.claude/maestro/`, outside the plugin, so updates do not erase them.
- **Council mode:** start a message with «فكرة:» or `idea:`. Specialist seats chosen for the task propose independently, the proposals are criticised, and you get three alternatives (safe, strong, unconventional), then an execution prompt with acceptance criteria. Three sizes, so a small idea does not pay for a full council.
- **Bundled agents** with a pinned model: `runner` (Haiku), `builder`, `reviewer` and `expert` (Sonnet), `deep-reviewer` (Opus, for money, data, auth, security, migrations and concurrency).
- **Modes**, picked in plain words: a menu of choices, plan only, spend and quality (watch), a live dashboard of the ledger, an audit of installed skills and plugins, and an update of the plugin from evidence.
- **Control page.** `python3 scripts/ui.py` opens a local page (127.0.0.1 only) for install status, the ledger, council ideas and seats, your rules files and the plugin inventory.
- **Inventory of your setup.** A read-only script lists installed plugins, skills, MCP servers and hooks, including those set directly in `settings.json`, and points out anything that redirects API traffic.
- **Owner profile.** Your corrections and standing preferences are kept as dated lines in `~/.claude/maestro/owner.md`; you can show, edit or delete them.

</td>
<td width="50%" valign="top" dir="rtl">

- **بيحدد حجم الطلب** (صغير، متوسط، كبير أو حساس). الحجم بيقرر الخطوات، فالتعديل الصغير ما ياخدش خطة كاملة.
- **بيكتب خطة** بجدول مهام: الموديل، والملفات، والمهارات، والدليل اللي يثبت إن كل مهمة خلصت.
- **بيختار الموديل حسب نوع الشغل**، وبيضبط الاختيار مع الوقت من سجل النتائج الفعلية.
- **بيكتب بريف كامل** لكل منفّذ، لأن المنفّذ ما يعرفش غير اللي في البريف.
- **بيراجع بنفسه.** تقرير المنفّذ مش دليل: المايسترو بيقرا الـ diff ويشغّل الدليل.
- **في الشغل الكبير** بيكتب تحليل للفشل قبل التوزيع، وبيبعت الناتج لمراجع مستقل بسياق جديد.
- **عنده حدود للتشغيل.** لو المهمة فشلت بعد رفع الموديل، أو الخطة كبرت زيادة، بيوقف ويسألك.
- **بيحفظ الحالة** في `docs/STATUS.md`، فأي جلسة جديدة تكمّل من نفس النقطة.
- **بيشتغل على المستندات كمان:** مناقصات، وsubmittals، وتقارير مشاريع، وعروض، وBOQ. كل رقم ليه مصدر، ومفيش حاجة بتتألّف.
- **بيتعلّم.** الدروس والسجل بيتحفظوا في `~/.claude/maestro/`، برا الـ plugin، فما بيضيعوش مع التحديث.
- **وضع المجلس:** ابدأ الرسالة بـ «فكرة:». مقاعد متخصصة حسب المهمة بتقترح كل واحد لوحده، والمقترحات بتتنقد، وبيطلع لك 3 بدائل (الآمن، والقوي، والخارج عن المألوف)، وبعدها برومبت تنفيذ بمعايير قبول. 3 أحجام، فالفكرة الصغيرة ما تدفعش تمن مجلس كامل.
- **منفّذين جاهزين** بموديل مثبّت: `runner` (Haiku)، و`builder` و`reviewer` و`expert` (Sonnet)، و`deep-reviewer` (Opus، للفلوس وسلامة البيانات والصلاحيات والأمان والهجرات والتزامن).
- **أوضاع** بتتختار بكلام عادي: قائمة خيارات، والخطة بس، والاستهلاك والجودة (watch)، ولوحة حيّة للسجل، وجرد الإضافات المركّبة، وتحديث الـ plugin من الأدلة.
- **لوحة إدارة.** `python3 scripts/ui.py` بيفتح صفحة محلية (على 127.0.0.1 بس) للحالة والسجل وأفكار المجلس ومقاعده وملفات قواعدك وجرد الإضافات.
- **جرد لإعداداتك.** سكريبت للقراءة بس بيعرض الإضافات والمهارات وسيرفرات MCP والـ hooks المركّبة، ومنها اللي في `settings.json` نفسه، وبينبّه لأي حاجة بتحوّل اتصالات الـ API.
- **ملف المالك.** تصحيحاتك وتفضيلاتك الدايمة بتتحفظ كسطور بتاريخ في `~/.claude/maestro/owner.md`، وتقدر تشوفها أو تعدّلها أو تمسحها.

</td>
</tr>
</table>

## What replaced fable-conductor · اللي حلّ محل fable-conductor

<table>
<tr>
<td width="50%" valign="top">

Maestro 3.0.0 includes everything the standalone `fable-conductor` skill had: routing details, briefs, verification, the watch, menu, owner profile, dashboard, audit and evolve modes, and the bundled agents. Use this plugin only; the standalone skill is retired.

</td>
<td width="50%" valign="top" dir="rtl">

المايسترو 3.0.0 جواه كل اللي كان في skill `fable-conductor` اللي لوحدها: تفاصيل التوجيه والبريف والتحقق، وأوضاع المراقبة والقائمة وملف المالك واللوحة والجرد والتحديث، والمنفّذين الجاهزين. استخدم الـ plugin ده بس؛ الـ skill القديمة اتقفلت.

</td>
</tr>
</table>

## Requirements · المتطلبات

<table>
<tr>
<td width="50%" valign="top">

- Claude Code, because Maestro relies on the `Agent` and `SendMessage` tools and on worktrees.
- Works best with Fable for planning. Without it, Opus takes that role.

</td>
<td width="50%" valign="top" dir="rtl">

- Claude Code، لأن المايسترو بيعتمد على أدوات `Agent` و`SendMessage` والـ worktrees.
- أحسن مع Fable للتخطيط. من غيره، Opus بياخد الدور ده.

</td>
</tr>
</table>

## Install · التركيب

Two ways. Pick one, not both · طريقتين، اختار واحدة بس:

### A. As a plugin (recommended) · كـ plugin (المقترح)

Inside Claude Code · جوه Claude Code:

```
/plugin marketplace add aezzatelashry/maestro
/plugin install elashry-maestro@maestro
```

Update later · التحديث بعدين:

```
/plugin marketplace update maestro
```

Run · التشغيل: `/elashry-maestro:maestro`

### B. As a standalone skill · كـ skill لوحدها

<table>
<tr>
<td width="50%" valign="top">

The standalone skill is called **Elashry Pro Maestro-skill** (`elashry-pro-maestro-skill`). Download `elashry-pro-maestro-skill.zip` from the [latest release](https://github.com/aezzatelashry/maestro/releases/latest) and unzip it into `~/.claude/skills/`, or run the commands below.

To update, delete `~/.claude/skills/elashry-pro-maestro-skill` and repeat.

</td>
<td width="50%" valign="top" dir="rtl">

الـ skill اللي لوحدها اسمها **Elashry Pro Maestro-skill** (`elashry-pro-maestro-skill`). نزّل `elashry-pro-maestro-skill.zip` من [آخر release](https://github.com/aezzatelashry/maestro/releases/latest) وفكّه جوه `~/.claude/skills/`، أو شغّل الأوامر اللي تحت.

للتحديث، امسح `~/.claude/skills/elashry-pro-maestro-skill` وكرّر نفس الخطوات.

</td>
</tr>
</table>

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

Run · التشغيل: `/elashry-pro-maestro-skill`

## Use · الاستخدام

Say "maestro" or «المايسترو», or run the command for the way you installed it · قول «المايسترو» أو "maestro"، أو شغّل الأمر حسب طريقة التركيب:

```
/elashry-maestro:maestro       # plugin
/elashry-pro-maestro-skill     # standalone skill
```

## Files · الملفات

| Path · المسار | Contents | المحتوى |
|---|---|---|
| `skills/maestro/SKILL.md` | Core rules | القواعد الأساسية |
| `skills/maestro/references/documents.md` | Document mode | شغل المستندات |
| `skills/maestro/references/evidence.md` | Evidence for each kind of task | الدليل لكل نوع مهمة |
| `skills/maestro/references/routing.md`, `briefs.md`, `verify.md` | Routing, briefs and verification details | تفاصيل التوجيه والبريف والتحقق |
| `skills/maestro/references/watch.md`, `dashboard.md`, `audit.md` | Spend and quality, live dashboard, audit of installed skills | الاستهلاك والجودة، واللوحة الحيّة، وجرد الإضافات |
| `skills/maestro/references/menu.md`, `owner.md`, `evolve.md`, `capabilities.md`, `ui.md` | Menu, owner profile, updating from evidence, what the environment offers | القائمة، وملف المالك، والتحديث من الأدلة، واللي البيئة بتوفّره |
| `agents/` | Bundled agents: `runner`, `builder`, `reviewer`, `deep-reviewer`, `expert` (plugin only) | المنفّذين الجاهزين (في الـ plugin بس) |
| `scripts/ui.py`, `scripts/ui/index.html` | Local control page on 127.0.0.1: status, ledger, ideas, seats, your rules, agents (plugin only) | صفحة إدارة محلية: الحالة والسجل والأفكار والمقاعد وقواعدك والوكلاء (في الـ plugin بس) |
| `scripts/inventory.py` | Read-only inventory of installed skills, plugins and hooks | جرد للقراءة بس للمهارات والـ plugins والـ hooks المركّبة |
| `skills/maestro/references/templates/` | Empty templates for lessons and the run log | قوالب فاضية للدروس والسجل |
| `hooks/hooks.json`, `scripts/` | Hooks and the local ledger scripts (plugin only) | الـ hooks وسكربتات السجل المحلي (في الـ plugin بس) |
| `examples/` | Fictional examples: feature plan, tender plan, executor brief, status file | أمثلة خيالية: خطة ميزة، وخطة مناقصة، وبريف لمنفّذ، وملف حالة |

## Your private files · ملفاتك الخاصة

<table>
<tr>
<td width="50%" valign="top">

On first run Maestro creates `~/.claude/maestro/` with:

- **`rules.md`:** your overrides, such as the model table, run limits and where your skill library lives.
- **`lessons.md`:** lessons from past runs.
- **`runs.md`:** a log of tasks, models and outcomes.

These files stay on your machine and are never uploaded.

</td>
<td width="50%" valign="top" dir="rtl">

في أول تشغيل، المايسترو بيعمل `~/.claude/maestro/` وفيه:

- **`rules.md`:** تعديلاتك، زي جدول الموديلات، وحدود التشغيل، ومكان مكتبة المهارات بتاعتك.
- **`lessons.md`:** دروس التشغيلات اللي فاتت.
- **`runs.md`:** سجل المهام والموديلات والنتائج.

الملفات دي بتفضل على جهازك، وما بتترفعش في أي مكان.

</td>
</tr>
</table>

## Hooks · الـ hooks

<table>
<tr>
<td width="50%" valign="top">

Since 2.3.0 the plugin ships three small local Python scripts that Claude Code runs itself, so logging does not depend on the model remembering it:

- **Session start:** a banner (`المايسترو شغّال هنا`), and your rules, owner profile and last lessons are added to the context.
- **Each subagent stops:** one line (model, role, new work, cache reads, duration), and one `unrated` row is appended to `~/.claude/maestro/ledger.jsonl`.
- **End of a run:** a one-time reminder to rate the new rows and, if `dashboard.md` exists, to sync the dashboard.

Useful commands: `ledger.py unrated`, `ledger.py rate`, `ledger.py report [--prices FILE]`. The hook messages print the full path of `ledger.py`.

**Install note:** hooks work only when installed as the plugin, not as the standalone skill.

**Turn off or limit:**

- `MAESTRO_HOME`: environment variable that moves the data directory.
- `config.json` in the data directory: `{"nudge": false}` stops the end-of-run reminder; `{"log_task_text": false}` stops storing the first 80 characters of each agent's prompt.

**Optional status line** (a plugin cannot ship one, so add it to your own settings):

```json
{"statusLine":{"type":"command","command":"python3 \"<path to plugin>/scripts/hooks/statusline.py\""}}
```

**Not verified:** how the desktop and web apps display hook messages; the status line outside the terminal; Windows; installing these hooks through a cloud plugin install; `export-store` against a real dashboard store.

</td>
<td width="50%" valign="top" dir="rtl">

من 2.3.0 الـ plugin معاه 3 سكربتات Python صغيرة على جهازك، Claude Code نفسه هو اللي بيشغّلها، فالتسجيل ما بيعتمدش إن الموديل يفتكر:

- **أول الجلسة:** بانر (`المايسترو شغّال هنا`)، وقواعدك وملف المالك وآخر الدروس بتتحط في السياق.
- **لما كل منفّذ يخلّص:** سطر واحد (الموديل والدور والشغل الجديد وقراءة الكاش والمدة)، وصف `unrated` بيتضاف في `~/.claude/maestro/ledger.jsonl`.
- **آخر التشغيل:** تذكير مرة واحدة بتقييم الصفوف الجديدة، ولو فيه `dashboard.md` بيتزامن اللوحة.

أوامر مفيدة: `ledger.py unrated` و`ledger.py rate` و`ledger.py report [--prices FILE]`. رسائل الـ hooks بتطبع المسار الكامل لـ `ledger.py`.

**ملاحظة التركيب:** الـ hooks بتشتغل بس لما تركّب الـ plugin، مش الـ skill اللي لوحدها.

**إزاي توقفها أو تحدّها:**

- `MAESTRO_HOME`: متغير بيئة بينقل فولدر البيانات.
- `config.json` في فولدر البيانات: `{"nudge": false}` بيوقف تذكير آخر التشغيل؛ و`{"log_task_text": false}` بيمنع تسجيل أول 80 حرف من طلب كل منفّذ.

**شريط الحالة (اختياري)** (الـ plugin ما يقدرش يجيب واحد، فحطه في إعداداتك إنت):

```json
{"statusLine":{"type":"command","command":"python3 \"<path to plugin>/scripts/hooks/statusline.py\""}}
```

**ما اتجرّبش:** شكل رسائل الـ hooks في تطبيق الديسكتوب والويب؛ شريط الحالة برا الـ terminal؛ ويندوز؛ تركيب الـ hooks دي من خلال تركيب plugin سحابي؛ و`export-store` على لوحة حقيقية.

</td>
</tr>
</table>

## License · الترخيص

<table>
<tr>
<td width="50%" valign="top">

Copyright 2026 Ahmed Elashry. Licensed under the [Apache License 2.0](LICENSE).

You may use, change and share Maestro, including commercially. If you share a copy or a modified version, you must:

- include the [LICENSE](LICENSE) and [NOTICE](NOTICE) files, which carry the author's name;
- mark the files you changed.

</td>
<td width="50%" valign="top" dir="rtl">

حقوق النشر 2026 لـ أحمد عزت العشري (Ahmed Elashry). مرخّص بـ [Apache License 2.0](LICENSE).

تقدر تستخدم المايسترو وتعدّل عليه وتنشره، حتى للاستخدام التجاري. لو نشرت نسخة منه أو نسخة معدّلة، لازم:

- تحط معاها ملفات [LICENSE](LICENSE) و[NOTICE](NOTICE)، وفيهم اسم المؤلف؛
- توضّح الملفات اللي غيّرتها.

</td>
</tr>
</table>
