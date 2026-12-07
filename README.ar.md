<p align="center">
<img src="assets/banner.png" alt="Maestro: the strongest model plans and reviews, smaller models build" width="100%">
</p>

<p align="center">
<a href="LICENSE"><img src="assets/badges/license.svg" alt="License: Apache-2.0"></a>
<a href="https://github.com/aezzatelashry/maestro/releases/latest"><img src="assets/badges/version.svg" alt="Latest version"></a>
<a href="https://code.claude.com"><img src="assets/badges/claude-code.svg" alt="Claude Code plugin and skill"></a>
</p>

<div dir="rtl">

<p align="center">
توزيع الشغل على الموديلات حسب التكلفة في Claude Code
</p>

**Language:** [English](README.md) | العربية | [Français](README.fr.md) | [Español](README.es.md) | [简体中文](README.zh-CN.md)

<!-- source-hash: 3a9a2483830e8ab5 -->

**المايسترو** plugin لـ Claude Code. أقوى موديل متاح عندك (Fable، أو Opus لو Fable مش موجود) بيخطط ويوجّه ويراجع، والموديلات الأصغر (Opus وSonnet وHaiku) بتنفّذ. كل مهمة بتروح لأصغر موديل يعملها صح.

أغلب شغل التنفيذ ما يحتاجش أغلى موديل، لكن المراجعة والقرار محتاجينه. المايسترو بيفصل بينهم.

آخر إصدار: **3.10.1** (2026-12-07). التغييرات في كل إصدار موجودة في [CHANGELOG.md](CHANGELOG.md).

## إزاي بيشتغل

</div>

```mermaid
flowchart TD
    R["طلبك"] --> A["التطوير<br>3 خيارات"]
    A --> S["تحسين الطلب<br>4 سطور، بافتراضات"]
    S --> X["برومبت التنفيذ<br>محفوظ كملف<br>(متوسط أو كبير)"]
    R -.->|"فكرة: ..."| C["المجلس<br>3 بدائل"]
    C -.->|"وبعدها بيستنى موافقتك"| X
    X --> P["المايسترو بيخطط"]
    R -->|"إصلاح أو تعديل صغير"| P
    P --> O["Opus<br>المنطق الصعب"]
    P --> M["Sonnet<br>البناء العادي"]
    P --> H["Haiku<br>الشغل الآلي"]
    O --> V["المايسترو بيراجع"]
    M --> V
    H --> V
    V --> D["خلص، بالدليل"]

    classDef maestro fill:#E8B04B,stroke:#101A2E,color:#101A2E,font-weight:bold
    classDef worker fill:#F4EBD9,stroke:#101A2E,color:#101A2E
    classDef io fill:#101A2E,stroke:#E8B04B,color:#F4EBD9
    class A,S,P,V maestro
    class C,O,M,H worker
    class R,X,D io
```

<div dir="rtl">

## لوحة الإدارة

![لوحة إدارة المايسترو، صفحة «النهارده»، ببيانات عيّنة](assets/dashboard.ar.png)

الصورة اتولّدت بـ `scripts/readme_assets.py` من سجل عيّنة في `assets/sample/`. الأرقام بيانات عيّنة، مش قياسات.

صفحة محلية تشوف وتدير منها المايسترو من غير ما تفتح الملفات بإيدك. قول «لوحة الإدارة»، أو شغّل `python3 scripts/ui.py` من فولدر الـ plugin (ويندوز: `py -3 scripts\ui.py`). السيرفر على `127.0.0.1` بس، ومبيفتحش أي اتصال لبرّه. التفاصيل في [docs/ar/control-page.md](docs/ar/control-page.md).

## التركيب

طريقتين، اختار واحدة بس.

### أ. كـ plugin (المقترح)

جوه Claude Code:

</div>

```
/plugin marketplace add aezzatelashry/maestro
/plugin install elashry-maestro@maestro
```

<div dir="rtl">

التحديث بعدين:

</div>

```
/plugin marketplace update maestro
```

<div dir="rtl">

التشغيل: `/elashry-maestro:maestro`

### ب. كـ skill لوحدها

الـ skill اللي لوحدها اسمها **Elashry Pro Maestro-skill** (`elashry-pro-maestro-skill`). نزّل `elashry-pro-maestro-skill.zip` من [آخر release](https://github.com/aezzatelashry/maestro/releases/latest) وفكّه جوه `~/.claude/skills/`، أو شغّل الأوامر اللي تحت.

للتحديث، امسح `~/.claude/skills/elashry-pro-maestro-skill` وكرّر نفس الخطوات.

macOS / Linux:

</div>

```bash
curl -L -o /tmp/elashry-pro-maestro-skill.zip https://github.com/aezzatelashry/maestro/releases/latest/download/elashry-pro-maestro-skill.zip
mkdir -p ~/.claude/skills && unzip -o /tmp/elashry-pro-maestro-skill.zip -d ~/.claude/skills
```

<div dir="rtl">

ويندوز (PowerShell):

</div>

```powershell
Invoke-WebRequest https://github.com/aezzatelashry/maestro/releases/latest/download/elashry-pro-maestro-skill.zip -OutFile "$env:TEMP\elashry-pro-maestro-skill.zip"
Expand-Archive "$env:TEMP\elashry-pro-maestro-skill.zip" "$HOME\.claude\skills" -Force
```

<div dir="rtl">

التشغيل: `/elashry-pro-maestro-skill`

المايسترو محتاج Claude Code. الـ plugin محتاج كمان Python 3.10 أو أحدث، standard library بس. شوف [المتطلبات والتركيب](docs/ar/requirements-and-install.md). الـ hooks اللي بتكتب الـ ledger، والـ 5 منفّذين الجاهزين، جايين مع الـ plugin بس، مش مع الـ skill اللي لوحدها.

## أول استخدام

قول «المايسترو» أو "maestro"، أو شغّل الأمر حسب طريقة التركيب. الباقي كله بكلام عادي، ومفيش أمر تحفظه.

- لو معاك مهمة، المايسترو بينفّذها. لو تحية أو كلام عام، بيعرض قايمة خيارات («القائمة»).
- أي طلب بيبني حاجة جديدة بيعرض التطوير الأول: طلبك زي ما هو، ونسخة أكبر وزاوية مختلفة. «زي ما قلت» بينفّذه زي ما هو.
- «فكرة: ...» أو `idea: ...` بيبدأ وضع المجلس: 3 بدائل وبرومبت تنفيذ، وبعدها بيقف ويستنى موافقتك.
- «ورّيني الخطة الأول» بيدّيك الخطة بس، ومن غير منفّذين لحد ما توافق. «صرفنا قد إيه» بيدّيك تقرير الاستهلاك والجودة من السجل.

## بيعمل إيه

| الوضع | بيعمل إيه | التفاصيل |
|---|---|---|
| التخطيط والمراجعة | بيحدد حجم الطلب، ويكتب خطة بجدول مهام، ويوجّه كل مهمة لأصغر موديل يعملها صح، ويراجع الشغل بنفسه: الـ diff والفحوصات، مش تقرير المنفّذ | [الأوضاع](docs/ar/modes.md) |
| التطوير | أي طلب بيبني حاجة جديدة: طلبك زي ما هو، ونسخة أكبر وزاوية مختلفة، كل واحدة بالحركة اللي وصّلت لها، كخيارات (`references/amplify.md`) | [الأوضاع](docs/ar/modes.md) |
| تحسين الطلب | «فهمت طلبك كده» في 4 سطور (الهدف، الناتج، الحدود، «تم» يعني إيه) بافتراضات مكتوبة؛ مكتوب إنه يقف بس لو الافتراض الغلط معناه إعادة الشغل أو إرسال حاجة برّه أو حاجة ما يترجعش فيها (`references/sharpen.md`) | [الأوضاع](docs/ar/modes.md) |
| البرومبت الفوري | ملف برومبت تنفيذ بقالب ثابت (9 أقسام، فيهم التسليم)، من غير مجلس ومن غير وقفة تانية؛ الملف بيقول إن مفيش نقد مستقل (`references/templates/prompt.md`) | [الأوضاع](docs/ar/modes.md) |
| كل رسالة | hook بيفكّر الموديل مع كل رسالة إنه يصنّفها سؤال أو تعديل صغير أو بناء، ويبدأ الرد بسطر حالة؛ هدف واحد في المرة والباقي في طابور، وبيقف قبل أي شغل برّه الهدف إنت ما طلبتوش. وعدّاد تنفيذ بيعرض تقديرات ومصدر كل رقم مكتوب جنبه (`references/every-message.md`)؛ دي تعليمات للموديل وما اتجرّبتش على استخدام حقيقي، و`{"every_message": false}` بيقفلها | [الأوضاع](docs/ar/modes.md) |
| وضع المجلس | الفكرة بتتحوّل لـ 3 بدائل وبرومبت تنفيذ، بـ 3 أحجام: سريع وعادي وكامل | [المجلس](docs/ar/council.md) |
| المستندات | مناقصات، وsubmittals، وتقارير مشاريع، وعروض، وBOQ. كل رقم ليه مصدر، ومفيش حاجة بتتألّف | [الأوضاع](docs/ar/modes.md) |
| لوحة الإدارة | صفحة محلية للسجل والأفكار وقواعدك وفحص الإعداد | [لوحة الإدارة](docs/ar/control-page.md) |
| السجل والتقرير | كل تشغيل لمنفّذ بيتسجّل بـ hook كصف في `~/.claude/maestro/ledger.jsonl`؛ والتقرير بيلخّص حسب الموديل والنوع | [السجل](docs/ar/ledger.md) |
| الجرد | قايمة للقراءة بس بالـ plugins والمهارات وسيرفرات MCP والـ hooks المركّبة | [الجرد](docs/ar/inventory.md) |

## التوثيق

كل صفحة موجودة بالعربي هنا وبالإنجليزي كمان.

| الصفحة | فيها إيه | English |
|---|---|---|
| [بيعمل إيه والاستخدام](docs/ar/modes.md) | كل وضع والكلام اللي بيشغّله | [en](docs/modes.md) |
| [وضع المجلس](docs/ar/council.md) | الأحجام والمقاعد والتكلفة مقاسة | [en](docs/council.md) |
| [لوحة الإدارة](docs/ar/control-page.md) | الأقسام والأمان واللي تقدر تكتبه | [en](docs/control-page.md) |
| [السجل والتقرير](docs/ar/ledger.md) | أوامر السجل وتغطية Fable والأولويات | [en](docs/ledger.md) |
| [الجرد](docs/ar/inventory.md) | اللي الجرد بيعرضه وقسم «يستاهل نظرة» | [en](docs/inventory.md) |
| [المتطلبات والتركيب](docs/ar/requirements-and-install.md) | المتطلبات وطريقتين التركيب | [en](docs/requirements-and-install.md) |
| [الـ Hooks](docs/ar/hooks.md) | الـ hooks الأربعة وإزاي تقفلها وشريط الحالة | [en](docs/hooks.md) |
| [الملفات والملفات الخاصة](docs/ar/files.md) | اللي في الريبو واللي في `~/.claude/maestro/` | [en](docs/files.md) |
| [حدود معروفة](docs/ar/limitations.md) | القايمة الكاملة | [en](docs/limitations.md) |
| [لو جاي من fable-conductor](docs/ar/migrating.md) | الانتقال من الـ skill اللي اتوقّفت | [en](docs/migrating.md) |

## حدود معروفة

- كذا وضع عبارة عن تعليمات للموديل، مش كود بيتنفّذ غصب. التطوير وتحسين الطلب والبرومبت الفوري وتحديث «كل رسالة» ما اتجرّبوش على استخدام حقيقي، والقائمة والخطة بس والمراقبة واللوحة والجرد وملف المالك والتحديث ما اتشغّلوش من أولهم لآخرهم.
- الـ hooks بتسجّل وبتبلّغ، لكن ما تقدرش تخلّي الموديل يستخدم أداة أو يمشي على قاعدة.
- ويندوز: مجموعة الاختبارات كاملة اشتغلت على runner ويندوز بتاع GitHub Actions في 2026-12-07 (Python 3.10 و3.12 و3.14)، والـ hooks اتجرّبت بإيد على جهاز Windows 11 واحد. ما اتجرّبش: جهاز ويندوز حقيقي في استخدام يومي، وفولدر على OneDrive أو مشاركة شبكة، ومضاد فيروسات بيمسك الملفات، وmacOS. الفحص بيشتغل على ويندوز بس.
- الترجمات غير الإنجليزي والعربي (الفرنساوي والإسباني والصيني) ترجمة آلية ما راجعهاش حد بيتكلم اللغة. الإنجليزي هو المرجع.

352 اختبار آلي بتشتغل على Windows في GitHub Actions، ومعاهم `ruff check` و`ruff format --check`. القايمة الكاملة في [docs/ar/limitations.md](docs/ar/limitations.md).

## الترخيص

حقوق النشر 2026 لـ أحمد عزت العشري (Ahmed Elashry). مرخّص بـ [Apache License 2.0](LICENSE).

تقدر تستخدم المايسترو وتعدّل عليه وتنشره، حتى للاستخدام التجاري. لو نشرت نسخة منه أو نسخة معدّلة، لازم:

- تحط معاها ملفات [LICENSE](LICENSE) و[NOTICE](NOTICE)، وفيهم اسم المؤلف؛
- توضّح الملفات اللي غيّرتها.

</div>
