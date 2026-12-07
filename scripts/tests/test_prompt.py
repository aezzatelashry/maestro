"""Instant prompt: the template, the step 7 rules, the wiring in the amplifier and sharpener, the weekly text."""

from helpers import REPO
from test_docs import missing_paths

REF = REPO / "skills" / "maestro" / "references"
HEADINGS = [
    "## الفكرة والبديل المختار",
    "## اللي اتحقق منه واللي لأ",
    "## القيود الثابتة",
    "## اللي يتبني",
    "## معايير القبول",
    "## التسليم",
    "## خارج النطاق",
    "## جدول المهام والموديلات",
    "## 3 طرق ممكن يفشل بيها في الواقع",
]


def text(path):
    return path.read_text(encoding="utf-8")


def step7():
    return text(REF / "council.md").split("### 7.")[1].split("### 8.")[0]


def test_template_has_the_nine_headings_in_order_and_paths_exist():
    t = text(REF / "templates" / "prompt.md")
    lines = [line for line in t.splitlines() if line.startswith("## ")]
    assert lines == HEADINGS
    assert "من غير مجلس: مفيش نقد مستقل" in t
    assert "ورقم آخر commit في المشروع لو فيه مشروع" in t
    assert "السطور الأربعة بتاعة «فهمت طلبك كده» (`references/sharpen.md`) بافتراضاتها" in t
    assert "القسم ما ينفعش يتساب فاضي: لو مفيش حاجة اتحققت يتكتب كده صريح" in t
    for name in ("council.md", "amplify.md", "sharpen.md"):
        assert missing_paths(REF / name) == [], name
    assert missing_paths(REF / "templates" / "prompt.md") == []


def test_step7_points_to_the_template_and_keeps_the_council_stop():
    s = step7()
    assert "`references/templates/prompt.md`" in s
    assert "#### برومبت فوري (من غير مجلس)" in s
    assert "ideas.md" in s
    assert "في المجلس، بعدها وقّف: اعرض الملف" in s
    assert "في المجلس `docs/plans/<اسم>.md` جوه المشروع، أو `~/.claude/maestro/councils/<اسم>.md` لو مفيش مشروع" in s
    assert "قاعدتا «المكان» و«الرد» اللي فوق بتاعة البرومبت الفوري بس" in s
    assert "المجلس بيكتب برومبته في مسار الملف الفوري نفسه" in s


def test_step7_pins_when_and_when_not():
    s = step7()
    assert "(أ) بعد اختيار المستخدم في التطوير لو حجم الخيار اللي اتاختار متوسط أو كبير" in s
    assert "(ب) رسالة فيها فكرة من غير أمر تنفيذ" in s and "الملف يتكتب ومفيش تنفيذ" in s
    assert "(ج) كل فكرة في جولة الأفكار العادية (المجدولة ممنوع تكتب ملفات" in s
    assert "ولما بتطلب رأي في حاجة موجودة فده سؤال" in s
    assert "لو الإعداد `مقفول`: مفيش خيارات تطوير، فحالة (أ) بتمشي بخطة الفقرة 2 العادية" in s
    assert "**مش:** طلب صغير بأمر تنفيذ، ولا صفوف «نفّذ على طول» ومفاتيح التخطّي في `amplify.md`، ولا «فكرة:»" in s


def test_step7_pins_what_may_and_may_not_be_assumed():
    s = step7()
    assert "اللي ينفع يتملى بـ «افتراض:»" in s
    assert "اللي ما ينفعش يتفترض: أي ادعاء عن كود المشروع أو بياناته (يتقري أو يتكتب «ما اتحققش»)" in s
    assert "أي رقم أو سعر أو التزام في مستند" in s and "أي حاجة هتتبعت برّه أو ما يترجعش فيها" in s
    assert "«من غير مجلس: مفيش نقد مستقل»" in s
    assert "5 قراءات أو أوامر للقراءة بس قبل الكتابة" in s
    assert "«المرحلة 0: تحقق» أول مهمة للمنفّذ" in s


def test_step7_pins_the_question_location_and_reply_rules():
    s = step7()
    assert "ولا نداء خيارات زيادة عن نداء التطوير، لا قبل الملف ولا بعده" in s
    assert "ويتحط سؤال تاني جوه نفس النداء" in s
    assert "ويبقى في «المرحلة 0: تحقق»، من غير نداء جديد" in s
    assert "الاستثناء بتاع `sharpen.md` (برّه أو ما يترجعش فيه) زي ما هو" in s
    assert "**المايسترو بيقرر لوحده:** التوجيه، والحجم، والمراحل، والمعايير، وطرق الفشل، واسم الملف" in s
    assert "`docs/plans/<اسم>.md` والشغل يكمّل" in s
    assert "`~/.claude/maestro/councils/<تاريخ>-<اسم>.md` باسم ASCII" in s
    assert (
        "مسار الملف، والسطور الأربعة، وقايمة الافتراضات، وعدد المعايير، وعدد اللي اتحقق واللي ما اتحققش. مش الملف كله"
        in s
    )
    assert "وفي حالة (ب) و(ج) الرد بيخلص بسطور الخطوة الجاية، مكتوبة سطور عادية مرقّمة من غير نداء خيارات" in s
    assert "في (أ) مفيش سطور بعد الملف: الشغل بيكمّل" in s
    assert "نفّذ دلوقتي / سيبه في البنك / دخّله المجلس" in s and "197 ألف token" in s


def test_amplify_and_sharpen_link_to_step7_and_keep_the_single_stop_rule():
    a, s = text(REF / "amplify.md"), text(REF / "sharpen.md")
    link = (
        "بعد الاختيار النهائي («وسّع أكتر» مش اختيار نهائي)، لو الحالة من حالات «إمتى» في فقرة «برومبت فوري» "
        "في الخطوة 7 من `references/council.md`، يتكتب برومبت فوري بقاعدتها. الحجم هو حجم الخيار اللي اتاختار."
    )
    assert a.count(link) == 2
    assert a.index("3. التوصية بتتحط أول خيار") < a.index(f"4. {link}") < a.index("## الحركات")
    assert a.index("## العميق") < a.index(f"5. {link}")
    assert "السطور الأربعة هي أول قسم فيه وما بتتعرضش مرة تانية لوحدها" in s
    assert "ما يبقاش فيه وقفتين ورا بعض" in s


def test_skill_row_mentions_the_prompt_file_without_a_new_line():
    modes = text(REF / "modes.md")
    row = next(r for r in modes.splitlines() if r.startswith("| التطوير |"))
    assert "وبعد الاختيار برومبت تنفيذ في ملف" in row
    assert "(متوسط أو كبير، أو فكرة من غير أمر تنفيذ)" in row
    assert len(text(REF.parent / "SKILL.md").encode("utf-8")) <= 10_000


def test_weekly_text_asks_for_short_prompts_and_keeps_the_safety_sentence():
    c = text(REF / "council.md")
    assert (
        "ممنوع تعدّل أي ملف في المشروع، أو تعمل commit أو push، أو تفتح PR أو تدمج، أو تنشئ مهمة مجدولة، أو تبعت أي حاجة خارج الجهاز."
        in c
    )
    block = c.split("### نص المهمة المجدولة")[1].split("```")[1]
    assert block.lstrip().startswith("دي جولة أفكار أسبوعية للمشروع الحالي، اقتراح فقط. ممنوع تعدّل أي ملف في المشروع")
    assert "برومبت مختصر" in block and "12 سطر بالكتير" in block
    assert "3 معايير قبول" in block and "أكبر طريقة فشل ومكان كشفها" in block
    assert "الملف الكامل بيتكتب لما المستخدم يختار" in block
    assert "كل فكرة معاها ملف برومبت كامل في `~/.claude/maestro/councils/`" in c
    ideas = c.split("## جولة الأفكار")[1].split("### نص المهمة المجدولة")[0]
    assert "يدخل المجلس من الخطوة 1" not in ideas
    assert "واللي يتختار ياخد سطور الخطوة الجاية في قاعدة «الرد»" in ideas
    assert "ملفها الكامل بيتكتب بقاعدة «برومبت فوري» وياخد نفس سطور الخطوة الجاية" in c
