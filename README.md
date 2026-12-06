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

Latest release: **3.9.0** (2026-12-06). What changed in each version is in [CHANGELOG.md](CHANGELOG.md).
آخر إصدار: **3.9.0** (2026-12-06). التغييرات في كل إصدار موجودة في [CHANGELOG.md](CHANGELOG.md).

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
- **Council mode:** turns an idea into three alternatives and an execution prompt. See the section below.
- **Bundled agents** with a pinned model: `runner` (Haiku), `builder`, `reviewer` and `expert` (Sonnet), `deep-reviewer` (Opus, for money, data, auth, security, migrations and concurrency).
- **Modes**, picked in plain words: a menu of choices, plan only, spend and quality (watch), a live dashboard of the ledger, an audit of installed skills and plugins, and an update of the plugin from evidence.
- **Control page** and **inventory of your setup:** two local tools, described below.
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
- **وضع المجلس:** بيحوّل الفكرة لـ 3 بدائل وبرومبت تنفيذ. التفاصيل في القسم اللي تحت.
- **منفّذين جاهزين** بموديل مثبّت: `runner` (Haiku)، و`builder` و`reviewer` و`expert` (Sonnet)، و`deep-reviewer` (Opus، للفلوس وسلامة البيانات والصلاحيات والأمان والهجرات والتزامن).
- **أوضاع** بتتختار بكلام عادي: قائمة خيارات، والخطة بس، والاستهلاك والجودة (watch)، ولوحة حيّة للسجل، وجرد الإضافات المركّبة، وتحديث الـ plugin من الأدلة.
- **لوحة الإدارة** و**جرد إعداداتك:** أداتين محليتين، شرحهم تحت.
- **ملف المالك.** تصحيحاتك وتفضيلاتك الدايمة بتتحفظ كسطور بتاريخ في `~/.claude/maestro/owner.md`، وتقدر تشوفها أو تعدّلها أو تمسحها.

</td>
</tr>
</table>

## Council mode · وضع المجلس

<table>
<tr>
<td width="50%" valign="top">

For an idea that is not yet a task. Start a message with «فكرة:» or `idea:`, or say «مجلس» or «هات أفكار» (an ideas round: five ideas for the current project, ranked by value over effort).

Three sizes:

- **Quick:** Maestro alone, three seats in one reply, no agents.
- **Standard** (default): three independent `expert` agents on Sonnet; the criticism and the merge are done by Maestro.
- **Full:** four `expert` agents on Sonnet, an independent contrarian on Opus, a prior-art step, and an acceptance reviewer after the build. It shows the agent count and waits for your approval before spending.

The council sharpens the idea into five lines, seats specialists chosen for it, collects their proposals independently, criticises them, and returns **three alternatives** (safe, strong, unconventional) with one recommendation. The one you pick becomes an **execution prompt** with numbered acceptance criteria and the usual routing table, saved as a file. Then it **stops for your approval**. Alternatives you did not pick go to `~/.claude/maestro/ideas.md`, so a rejected idea is not offered again.

**Cost, measured:** one run on one idea (2026-11-29), subagent tokens only: standard size, 3 agents, 197,154 tokens, about 15 seconds; full size, 5 agents, 335,448 tokens, about 37 seconds. A single measurement, not an average; the quick size was not measured.

The seats are in `references/council-roster.md`: three fixed seats (contrarian, user advocate, cost keeper) and seats by field, including office work (submittals reviewer, consultant follow-up, ICT and low-current engineer, technical-office engineer, field user). You can add your own seats in `rules.md`. Seats are roles played by the same models, not people with experience. A text for a weekly ideas round is included; nothing is scheduled for you.

</td>
<td width="50%" valign="top" dir="rtl">

للفكرة اللي لسه مش مهمة. ابدأ الرسالة بـ «فكرة:» أو `idea:`، أو قول «مجلس» أو «هات أفكار» (جولة أفكار: 5 أفكار للمشروع الحالي مترتبة بالقيمة على المجهود).

3 أحجام:

- **سريع:** المايسترو لوحده، 3 مقاعد في رد واحد، من غير منفّذين.
- **عادي** (الافتراضي): 3 منفّذين `expert` مستقلين على Sonnet؛ النقد والتجميع عند المايسترو.
- **كامل:** 4 منفّذين `expert` على Sonnet، ومعارض مستقل على Opus، وخطوة سابقة الأعمال، ومراجع قبول بعد البناء. بيعرض عدد المنفّذين ويستنى موافقتك قبل الصرف.

المجلس بيصقل الفكرة في 5 سطور، ويشكّل مقاعد متخصصة ليها، ويجمع مقترحاتهم كل واحد لوحده، وينقدها، ويرجّعلك **3 بدائل** (الآمن، والقوي، والخارج عن المألوف) مع توصية واحدة. اللي تختاره بيبقى **برومبت تنفيذ** بمعايير قبول مرقّمة وجدول التوجيه المعتاد، ومحفوظ في ملف. وبعدها **بيقف ويستنى موافقتك**. البدائل اللي ما اخترتهاش بتتحفظ في `~/.claude/maestro/ideas.md`، فالفكرة المرفوضة ما بتتعرضش تاني.

**التكلفة، مقاسة:** تشغيل واحد على فكرة واحدة (2026-11-29)، tokens المنفّذين بس: الحجم العادي، 3 منفّذين، 197,154 token، حوالي 15 ثانية؛ الحجم الكامل، 5 منفّذين، 335,448 token، حوالي 37 ثانية. قياس واحد مش متوسط؛ الحجم السريع ما اتقاسش.

المقاعد في `references/council-roster.md`: 3 مقاعد ثابتة (المعارض، ومحامي المستخدم، وحارس التكلفة) ومقاعد حسب المجال، منها شغل المكتب (مراجع submittals، ومتابعة الاستشاري، ومهندس ICT والتيار الخفيف، ومهندس المكتب الفني، ومستخدم الموقع). تقدر تضيف مقاعدك في `rules.md`. المقاعد أدوار لنفس الموديلات، مش أشخاص عندهم خبرة. نص جولة أفكار أسبوعية موجود؛ ومفيش حاجة بتتجدول من نفسها.

</td>
</tr>
</table>

## Control page · لوحة الإدارة

<table>
<tr>
<td width="50%" valign="top">

A local page to see and manage Maestro without opening files by hand. Say «لوحة الإدارة», or run it yourself from the plugin folder:

- macOS / Linux: `python3 scripts/ui.py`
- Windows: `py -3 scripts\ui.py`

The command prints a link with a random token and opens the browser (`--no-open` only prints it, `--port N` picks a port). It opens on a Today page with three cards: spend and first-time pass rate, what is waiting for your decision, and what is worth a look in your setup. Four more sections follow: usage (charts, the ledger with filters, rating of unrated rows), ideas (cards with a status, a filter and an add form, plus saved execution prompts), your rules, preferences and lessons as items with add forms, and settings and security (install check, grouped inventory with search, council seats, bundled agents). Every file keeps an "Edit as text" switch. Arabic right-to-left by default, with an English switch; dark by default, light when the system asks for it.

Safety: the server listens on `127.0.0.1` only, refuses requests without the token or from another host or origin, and makes no outbound connection. It writes only `rules.md`, `owner.md`, `lessons.md` and `ideas.md`, with a backup before each save (the last 20 are kept) and a refusal to save over a file that changed on disk. A form changes only the line it targets and leaves every other byte of the file as it was; the one other write is a rating row appended to the ledger. Standard library only. See `references/ui.md`.

</td>
<td width="50%" valign="top" dir="rtl">

صفحة محلية تشوف وتدير منها المايسترو من غير ما تفتح الملفات بإيدك. قول «لوحة الإدارة»، أو شغّلها بنفسك من فولدر الـ plugin:

- macOS / Linux: `python3 scripts/ui.py`
- Windows: `py -3 scripts\ui.py`

الأمر بيطبع رابط فيه رقم سري عشوائي ويفتح المتصفح (`--no-open` بيطبع بس، و`--port N` بيحدد بورت). بتفتح على صفحة «النهارده» بثلاث بطاقات: الصرف ونسبة النجاح من أول مرة، واللي مستني قرارك، واللي يستاهل نظرة في إعداداتك. وبعدها أربع أقسام: الصرف (رسوم، والسجل بفلاتر، وتقييم الصفوف اللي من غير تقييم)، والأفكار (بطاقات بحالة وفلتر ونموذج إضافة، ومعاها برومبتات التنفيذ المحفوظة)، وقواعدك وتفضيلاتك ودروسك كبنود بنماذج إضافة، والإعدادات والأمان (فحص التركيب، وجرد متجمّع ببحث، ومقاعد المجلس، والمنفّذين المرفقين). كل ملف فيه زرار «عدّل كنص». عربي من اليمين لليسار افتراضيًا وفيه زرار للإنجليزي، وداكنة افتراضيًا وفاتحة لو النظام طالب كده.

الأمان: السيرفر على `127.0.0.1` بس، وبيرفض أي طلب من غير الرقم السري أو من مضيف أو مصدر غريب، ومبيفتحش أي اتصال لبرّه. بيكتب في `rules.md` و`owner.md` و`lessons.md` و`ideas.md` بس، بنسخة احتياطية قبل كل حفظ (آخر 20 بتتحفظ)، ويرفض الحفظ فوق ملف اتغيّر على القرص. النموذج بيغيّر السطر المقصود بس وباقي الملف بيفضل زي ما هو بالحرف؛ والكتابة الوحيدة التانية هي صف تقييم بيتضاف في آخر السجل. Standard library بس. التفاصيل في `references/ui.md`.

</td>
</tr>
</table>

## Ledger and report · السجل والتقرير

<table>
<tr>
<td width="50%" valign="top">

Every subagent run is logged automatically by a hook (see Hooks below) as one `unrated` row in `~/.claude/maestro/ledger.jsonl`: model, role, kind, tokens, duration and project, plus the session id when the hook has it, and the first 80 characters of the task unless you turn that off. The ledger counts subagent work only; Maestro's own tokens are not in it (see `/usage`).

```
ledger.py report [--prices FILE]
ledger.py unrated
ledger.py rate --agent-id ID --outcome pass|rework|escalated|fail
ledger.py export-store
```

`report` summarises by model and kind, by project, and with a cost estimate if you give it a price file. `unrated` lists rows nobody has judged yet. `rate` does not rewrite the ledger: it **appends a rating row**, and every reader merges it with the dispatch row, so a rating can never drop a row that a hook is appending at the same moment. `export-store` prints JSON batches for a shared dashboard store.

Two additions in the report: **Fable coverage** (how many sessions with two or more dispatches included an agent on the strongest model; it counts agent rows, not whether a decision was followed, and reads zero when the session itself runs on the strongest model or uses the advisor) and **priorities** (up to five model-and-kind groups ordered by rework rate, among those with enough rated runs). Plugin only. The full path of `ledger.py` is printed in the hook messages.

</td>
<td width="50%" valign="top" dir="rtl">

كل تشغيل لمنفّذ بيتسجّل لوحده بـ hook (شوف الـ hooks تحت) كصف `unrated` في `~/.claude/maestro/ledger.jsonl`: الموديل والدور والنوع والـ tokens والمدة والمشروع، ومعاهم الـ session id لو الـ hook لقيه، وأول 80 حرف من المهمة إلا لو وقفت ده. السجل بيعدّ شغل المنفّذين بس؛ tokens المايسترو نفسه مش فيه (شوفها في `/usage`).

```
ledger.py report [--prices FILE]
ledger.py unrated
ledger.py rate --agent-id ID --outcome pass|rework|escalated|fail
ledger.py export-store
```

`report` بيلخّص حسب الموديل والنوع، وحسب المشروع، ومعاه تقدير تكلفة لو إديته ملف أسعار. `unrated` بيعرض الصفوف اللي لسه ما اتحكمش عليها. `rate` ما بيعيدش كتابة السجل: بيضيف **صف تقييم** في الآخر، وكل قارئ بيدمجه مع صف التكليف، فالتقييم مش ممكن يضيّع صف hook بيتضاف في نفس اللحظة. `export-store` بيطبع دفعات JSON للوحة مشتركة.

إضافتين في التقرير: **تغطية Fable** (كام جلسة فيها تشغيلين أو أكتر ظهر فيها agent على أقوى موديل؛ بتعدّ صفوف الـ agents بس، مش بتقول إن قرار اتّبع، وبتبقى صفر لو الجلسة نفسها على أقوى موديل أو بتستخدم الـ advisor) و**الأولويات** (لحد 5 مجموعات موديل ونوع مترتبة بنسبة الإعادة، من اللي ليها تشغيلات متقيّمة كفاية). في الـ plugin بس. المسار الكامل لـ `ledger.py` بيتطبع في رسائل الـ hooks.

</td>
</tr>
</table>

## Inventory · الجرد

<table>
<tr>
<td width="50%" valign="top">

```
python3 scripts/inventory.py [--json] [--home DIR]
```

On Windows use `py -3`. Say «جرد الإضافات» and Maestro runs it and builds a keep, disable or your-call table from the output; it never disables or removes anything itself. The script is **read-only**: it prints to the terminal, writes nothing and never contacts an MCP server.

It lists plugins (synced from the app, installed from the terminal, and switched off in settings), personal skills, MCP servers per source (names only), hooks registered in `settings.json`, the size of the skill descriptions loaded into every session, skill names that appear in more than one place, and plugins installed twice.

A **«worth a look»** block at the end flags things that are easy to forget: an environment setting that redirects the API or sets a proxy, a user-level MCP server that points at the local machine, settings hooks that run on every tool call, and a status-line command. These are facts to check, not verdicts. Only program names and `scheme://host:port` are printed; a command line, argument, environment value, path or credential never is. See `references/audit.md`.

</td>
<td width="50%" valign="top" dir="rtl">

```
python3 scripts/inventory.py [--json] [--home DIR]
```

على ويندوز استخدم `py -3`. قول «جرد الإضافات» والمايسترو بيشغّله ويبني من الناتج جدول يفضل أو يتعطّل أو قرارك؛ وهو نفسه مبيعطّلش ولا بيشيل حاجة. السكريبت **للقراءة بس**: بيطبع على الـ terminal، وما بيكتبش حاجة، وما بيتصلش بأي سيرفر MCP.

بيعرض الـ plugins (المتزامنة من التطبيق، والمركّبة من الـ terminal، واللي مقفولة في الإعدادات)، والمهارات الشخصية، وسيرفرات MCP لكل مصدر (أسماء بس)، والـ hooks المسجّلة في `settings.json`، وحجم أوصاف المهارات اللي بتتحمّل في كل جلسة، وأسماء المهارات اللي ظاهرة في أكتر من مكان، والـ plugins المركّبة مرتين.

وفي الآخر كتلة **«worth a look»** بتنبّه على حاجات سهل تتنسي: إعداد بيئة بيحوّل الـ API أو بيحط proxy، وسيرفر MCP على مستوى المستخدم بيشاور على الجهاز نفسه، وhooks في الإعدادات بتشتغل على كل استدعاء أداة، وأمر شريط حالة. دي حاجات تتراجع، مش أحكام. بيطبع أسماء البرامج و`scheme://host:port` بس؛ سطر الأمر والـ arguments وقيم البيئة والمسارات وبيانات الدخول عمرها ما بتتطبع. شوف `references/audit.md`.

</td>
</tr>
</table>

## Requirements · المتطلبات

<table>
<tr>
<td width="50%" valign="top">

- Claude Code, because Maestro relies on the `Agent` and `SendMessage` tools and on worktrees.
- Works best with Fable for planning. Without it, Opus takes that role.
- Python 3.10 or newer, for the hooks and scripts (plugin install only; the standalone skill has none). The code targets 3.10 and the release checks run on 3.12. Standard library only, nothing to install.
- On Windows, where this README shows `python3`, use the `py -3` launcher. The hook commands fall back to it by themselves.

</td>
<td width="50%" valign="top" dir="rtl">

- Claude Code، لأن المايسترو بيعتمد على أدوات `Agent` و`SendMessage` والـ worktrees.
- أحسن مع Fable للتخطيط. من غيره، Opus بياخد الدور ده.
- Python 3.10 أو أحدث، للـ hooks والسكربتات (مع تركيب الـ plugin بس؛ الـ skill اللي لوحدها مفيهاش). الكود مستهدف 3.10 وفحوصات الإصدار بتشتغل على 3.12. Standard library بس، ومفيش حاجة تتركّب.
- على ويندوز، أي مكان هنا مكتوب فيه `python3` استخدم launcher `py -3`. أوامر الـ hooks بترجع له لوحدها.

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

Everything else is plain words, no command to remember · الباقي كله بكلام عادي، ومفيش أمر تحفظه:

| Say or type · قول | What happens | بيحصل إيه |
|---|---|---|
| maestro, «المايسترو» | With a task, it runs it. With a greeting or nothing specific, it shows a menu of choices | لو معاك مهمة بينفّذها. لو تحية أو كلام عام بيعرض قايمة خيارات |
| «القائمة» | The menu: new idea, new work (plan first), continue where you stopped, spend and maintenance | القايمة: فكرة جديدة، وشغل جديد (الخطة أولًا)، وكمّل اللي واقف، والاستهلاك والصيانة |
| «فكرة: ...» or `idea: ...`, «مجلس» | Council mode: three alternatives and an execution prompt, then it stops for approval | وضع المجلس: 3 بدائل وبرومبت تنفيذ، وبعدها بيقف ويستنى موافقتك |
| Any request that builds something new; «وسّع» to go deeper | Idea amplifier: your request as asked, a bigger version and a different angle, each with the move that produced it, as choices; «زي ما قلت» runs it as asked (`references/amplify.md`) | التطوير: طلبك زي ما هو، ونسخة أكبر وزاوية مختلفة، كل واحدة بالحركة اللي وصّلت لها، كخيارات؛ «زي ما قلت» بينفّذ طلبك زي ما هو (`references/amplify.md`) |
| A medium or large request; «حسّن الطلب» | Request sharpener: «فهمت طلبك كده» in four lines (goal, output, limits, what done means) with written assumptions; it is written to stop only when a wrong assumption would mean redoing the work, sending something outside, or something irreversible (instructions for the model, not yet tried on real use). Brief wording rules and a per-model table (`references/sharpen.md`) | تحسين الطلب: «فهمت طلبك كده» في 4 سطور (الهدف، الناتج، الحدود، «تم» يعني إيه) بافتراضات مكتوبة؛ مكتوب إنه يقف بس لو الافتراض الغلط معناه إعادة الشغل أو إرسال حاجة برّه أو حاجة ما يترجعش فيها (تعليمات للموديل، وما اتجرّبتش على استخدام حقيقي). قواعد صياغة البريف وجدول حسب الموديل (`references/sharpen.md`) |
| After choosing in the idea amplifier; or an idea with no order to execute («عندي فكرة»، «إيه رأيك لو») | Instant prompt: an execution prompt file in a fixed template (eight sections, assumptions marked «افتراض:»), without a council and without a second stop; the file says there was no independent critique (instructions for the model, not yet tried on real use) (`references/templates/prompt.md`) | برومبت فوري: ملف برومبت تنفيذ بقالب ثابت (8 أقسام، والافتراضات عليها «افتراض:») من غير مجلس ومن غير وقفة تانية؛ الملف بيقول إن مفيش نقد مستقل (تعليمات للموديل، وما اتجرّبتش على استخدام حقيقي) (`references/templates/prompt.md`) |
| «هات أفكار» | Five ideas for the current project, ranked by value over effort | 5 أفكار للمشروع الحالي مترتبة بالقيمة على المجهود |
| «ورّيني الخطة الأول» | Plan only: the task table and routing, no executors until you approve | الخطة بس: جدول المهام والتوجيه، ومن غير منفّذين لحد ما توافق |
| «صرفنا قد إيه» | Spend and quality report from the ledger | تقرير الاستهلاك والجودة من السجل |
| «ورّيني اللوحة» | Live dashboard of the ledger (built with the Claude artifact tool) | لوحة حيّة للسجل (بتتبني بأداة الـ artifacts بتاعة Claude) |
| «لوحة الإدارة» | Starts the local control page | بيشغّل صفحة الإدارة المحلية |
| «جرد الإضافات» | Runs the inventory and proposes what to keep or disable | بيشغّل الجرد ويقترح إيه يفضل وإيه يتعطّل |
| «ورّيني ملفي» | Shows your owner profile; you can edit or delete lines | بيعرض ملف المالك، وتقدر تعدّل أو تمسح سطور |
| «حدّث المايسترو» | Updates the plugin from evidence | تحديث الـ plugin من الأدلة |

## Files · الملفات

| Path · المسار | Contents | المحتوى |
|---|---|---|
| `skills/maestro/SKILL.md` | Core rules | القواعد الأساسية |
| `skills/maestro/references/documents.md` | Document mode | شغل المستندات |
| `skills/maestro/references/evidence.md` | Evidence for each kind of task | الدليل لكل نوع مهمة |
| `skills/maestro/references/routing.md`, `briefs.md`, `verify.md` | Routing, briefs and verification details | تفاصيل التوجيه والبريف والتحقق |
| `skills/maestro/references/council.md`, `council-roster.md` | Council mode and its seats | وضع المجلس ومقاعده |
| `skills/maestro/references/watch.md`, `dashboard.md`, `audit.md` | Spend and quality, live dashboard, audit of installed skills | الاستهلاك والجودة، واللوحة الحيّة، وجرد الإضافات |
| `skills/maestro/references/menu.md`, `owner.md`, `evolve.md`, `capabilities.md` | Menu, owner profile, updating from evidence, what the environment offers | القائمة، وملف المالك، والتحديث من الأدلة، واللي البيئة بتوفّره |
| `skills/maestro/references/ui.md` | The control page: tabs, what it can write, safety | صفحة الإدارة: الأقسام، واللي تقدر تكتبه، والأمان |
| `agents/` | Bundled agents: `runner`, `builder`, `reviewer`, `deep-reviewer`, `expert` (plugin only) | المنفّذين الجاهزين (في الـ plugin بس) |
| `scripts/ui.py`, `scripts/ui/index.html` | Local control page on 127.0.0.1: today, usage, ideas, your rules, settings and security (plugin only) | صفحة إدارة محلية: النهارده والصرف والأفكار وقواعدك والإعدادات والأمان (في الـ plugin بس) |
| `scripts/inventory.py` | Read-only inventory of installed skills, plugins, MCP servers and hooks | جرد للقراءة بس للمهارات والـ plugins وسيرفرات MCP والـ hooks المركّبة |
| `skills/maestro/references/templates/` | Empty templates for lessons and the run log | قوالب فاضية للدروس والسجل |
| `hooks/hooks.json`, `scripts/` | Hooks and the local ledger scripts (plugin only) | الـ hooks وسكربتات السجل المحلي (في الـ plugin بس) |
| `.claude/hooks/session-start.sh` | SessionStart hook for Claude Code cloud sessions of this repository: installs `pytest` and `ruff` when missing (for development, not part of the plugin) | hook بداية الجلسة لجلسات Claude Code السحابية على الريبو ده: بيركّب `pytest` و`ruff` لو مش موجودين (للتطوير، مش جزء من الـ plugin) |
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

- **Session start:** a banner (`المايسترو شغّال هنا`, with an English line for terminals that do not render right-to-left text), and your rules, owner profile and last lessons are added to the context.
- **Each subagent stops:** one line (model, role, new work, cache reads, duration), and one `unrated` row is appended to `~/.claude/maestro/ledger.jsonl`.
- **End of a run:** a one-time reminder to rate the new rows and, if `dashboard.md` exists, to sync the dashboard.

Each hook command tries `python3`, then `python`, then the `py -3` launcher. The commands are in the Ledger section above.

**Install note:** hooks work only when installed as the plugin, not as the standalone skill.

**Turn off or limit:**

- `MAESTRO_HOME`: environment variable that moves the data directory.
- `config.json` in the data directory: `{"nudge": false}` stops the end-of-run reminder; `{"log_task_text": false}` stops storing the first 80 characters of each agent's prompt.

**Optional status line** (a plugin cannot ship one, so add it to your own settings):

```json
{"statusLine":{"type":"command","command":"python3 \"<path to plugin>/scripts/hooks/statusline.py\""}}
```

On Windows the launcher is `py -3`: `"command":"py -3 \"<path to plugin>/scripts/hooks/statusline.py\""`.

**Windows:** the hooks, the session-start line, ledger rating and the inventory were each exercised on one Windows 11 machine with Claude Code 2.1.332. Details and what remains unverified are under Known limitations below.

</td>
<td width="50%" valign="top" dir="rtl">

من 2.3.0 الـ plugin معاه 3 سكربتات Python صغيرة على جهازك، Claude Code نفسه هو اللي بيشغّلها، فالتسجيل ما بيعتمدش إن الموديل يفتكر:

- **أول الجلسة:** بانر (`المايسترو شغّال هنا`، ومعاه سطر إنجليزي للـ terminals اللي ما بتعرضش العربي صح)، وقواعدك وملف المالك وآخر الدروس بتتحط في السياق.
- **لما كل منفّذ يخلّص:** سطر واحد (الموديل والدور والشغل الجديد وقراءة الكاش والمدة)، وصف `unrated` بيتضاف في `~/.claude/maestro/ledger.jsonl`.
- **آخر التشغيل:** تذكير مرة واحدة بتقييم الصفوف الجديدة، ولو فيه `dashboard.md` بيتزامن اللوحة.

كل أمر hook بيجرّب `python3`، وبعدين `python`، وبعدين launcher `py -3`. الأوامر في قسم السجل فوق.

**ملاحظة التركيب:** الـ hooks بتشتغل بس لما تركّب الـ plugin، مش الـ skill اللي لوحدها.

**إزاي توقفها أو تحدّها:**

- `MAESTRO_HOME`: متغير بيئة بينقل فولدر البيانات.
- `config.json` في فولدر البيانات: `{"nudge": false}` بيوقف تذكير آخر التشغيل؛ و`{"log_task_text": false}` بيمنع تسجيل أول 80 حرف من طلب كل منفّذ.

**شريط الحالة (اختياري)** (الـ plugin ما يقدرش يجيب واحد، فحطه في إعداداتك إنت):

```json
{"statusLine":{"type":"command","command":"python3 \"<path to plugin>/scripts/hooks/statusline.py\""}}
```

على ويندوز الـ launcher هو `py -3`: `"command":"py -3 \"<path to plugin>/scripts/hooks/statusline.py\""`.

**ويندوز:** الـ hooks وسطر أول الجلسة وتقييم السجل والجرد اتجرّب كل واحد منهم على جهاز Windows 11 واحد بـ Claude Code 2.1.332. التفاصيل واللي لسه ما اتجرّبش تحت في «حدود معروفة».

</td>
</tr>
</table>

## Known limitations · حدود معروفة

<table>
<tr>
<td width="50%" valign="top">

From the 3.6.0 to 3.9.0 changelogs:

- **Tests:** 251 automated tests on Linux, plus `ruff check` and `ruff format --check`.
- **Windows:** exercised on one Windows 11 machine only (hooks, session-start line, ledger rating, inventory). The main pages of the control page were opened there; its add forms, status changes, charts and inventory search have not been tested on Windows. Concurrent appends to the ledger from several processes are not guaranteed to be atomic on Windows.
- **Not verified:** the control page in browsers other than Chromium or over a long session; the acceptance reviewer of the full council size; the Fable coverage figure on a ledger with many sessions; hook commands written in PowerShell syntax or with single quotes in the inventory (the label may fall back to the first word); the SessionStart hook in a fresh cloud session.
- **By design:** hooks record and inform; they cannot make the model use a tool or follow a rule.

Listed as not verified in earlier releases, and not reported as checked since: how the desktop and web apps display hook messages; the status line outside the terminal; installing the hooks through a cloud plugin install; `export-store` against a real dashboard store; the modes that are instructions to the model (menu, plan only, watch, dashboard, audit, owner, evolve) run end to end.

</td>
<td width="50%" valign="top" dir="rtl">

من CHANGELOG بتاع 3.6.0 لـ 3.9.0:

- **الاختبارات:** 251 اختبار آلي على Linux، ومعاهم `ruff check` و`ruff format --check`.
- **ويندوز:** اتجرّب على جهاز Windows 11 واحد بس (الـ hooks وسطر أول الجلسة وتقييم السجل والجرد). صفحات اللوحة الأساسية اتفتحت عليه؛ نماذج الإضافة وتغيير الحالة والرسوم وبحث الجرد ما اتجرّبوش على ويندوز. الإضافة للسجل من أكتر من عملية في نفس الوقت مش مضمون إنها atomic على ويندوز.
- **ما اتجرّبش:** صفحة الإدارة في متصفحات غير Chromium أو في جلسة طويلة؛ مراجع القبول في حجم المجلس الكامل؛ رقم تغطية Fable على سجل فيه جلسات كتير؛ أوامر hooks مكتوبة بصيغة PowerShell أو بعلامات اقتباس مفردة في الجرد (الاسم ممكن يرجع لأول كلمة)؛ hook بداية الجلسة في جلسة سحابية جديدة.
- **بالتصميم:** الـ hooks بتسجّل وبتبلّغ، لكن ما تقدرش تخلّي الموديل يستخدم أداة أو يمشي على قاعدة.

اتسجّلت «ما اتجرّبش» في إصدارات أقدم، ومفيش في CHANGELOG إنها اتجرّبت بعد كده: شكل رسائل الـ hooks في تطبيق الديسكتوب والويب؛ شريط الحالة برا الـ terminal؛ تركيب الـ hooks من خلال تركيب plugin سحابي؛ و`export-store` على لوحة حقيقية؛ والأوضاع اللي هي تعليمات للموديل (القائمة، والخطة بس، والمراقبة، واللوحة، والجرد، وملف المالك، والتحديث) متشغّلة من أولها لآخرها.

</td>
</tr>
</table>

## Coming from fable-conductor · لو جاي من fable-conductor

<table>
<tr>
<td width="50%" valign="top">

The standalone `fable-conductor` skill is retired; Maestro includes what it had. Uninstall it and use this plugin only. Your files in `~/.claude/maestro/` are kept.

</td>
<td width="50%" valign="top" dir="rtl">

الـ skill القديمة `fable-conductor` اتقفلت، والمايسترو جواه اللي كان فيها. امسحها واستخدم الـ plugin ده بس. ملفاتك في `~/.claude/maestro/` بتفضل زي ما هي.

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
