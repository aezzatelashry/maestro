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
    "## خارج النطاق",
    "## جدول المهام والموديلات",
    "## 3 طرق ممكن يفشل بيها في الواقع",
]


def text(path):
    return path.read_text(encoding="utf-8")


def step7():
    return text(REF / "council.md").split("### 7.")[1].split("### 8.")[0]


def test_template_has_the_eight_headings_in_order_and_paths_exist():
    t = text(REF / "templates" / "prompt.md")
    lines = [line for line in t.splitlines() if line.startswith("## ")]
    assert lines == HEADINGS
    assert "من غير مجلس: مفيش نقد مستقل" in t
    for name in ("council.md", "amplify.md", "sharpen.md"):
        assert missing_paths(REF / name) == [], name
    assert missing_paths(REF / "templates" / "prompt.md") == []


def test_step7_points_to_the_template_and_keeps_the_council_stop():
    s = step7()
    assert "`references/templates/prompt.md`" in s
    assert "#### برومبت فوري (من غير مجلس)" in s
    assert "ideas.md" in s
    assert "في المجلس، بعدها وقّف: اعرض الملف" in s
    assert "الفقرات اللي تحت دي للمجلس بس. البرومبت الفوري ما بيوقفش، وبيمشي بقاعدتي «المكان» و«الرد»" in s


def test_step7_pins_when_and_when_not():
    s = step7()
    assert "(أ) بعد اختيار المستخدم في التطوير لو حجم الطلب متوسط أو كبير" in s
    assert "(ب) رسالة فيها فكرة من غير أمر تنفيذ" in s and "الملف يتكتب ومفيش تنفيذ" in s
    assert "(ج) كل فكرة في جولة الأفكار" in s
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
    assert "ولا سؤال زيادة عن اختيار التطوير" in s
    assert "في نفس نداء الخيارات" in s
    assert "الاستثناء بتاع `sharpen.md` (برّه أو ما يترجعش فيه) زي ما هو" in s
    assert "**المايسترو بيقرر لوحده:** التوجيه، والحجم، والمراحل، والمعايير، وطرق الفشل، واسم الملف" in s
    assert "`docs/plans/<اسم>.md` والشغل يكمّل" in s
    assert "`~/.claude/maestro/councils/<تاريخ>-<اسم>.md` باسم ASCII" in s
    assert "مسار الملف، والسطور الأربعة، وقايمة الافتراضات، وعدد المعايير. مش الملف كله" in s
    assert "نفّذ دلوقتي / سيبه في البنك / دخّله المجلس" in s and "197 ألف token" in s


def test_amplify_and_sharpen_link_to_step7_and_keep_the_single_stop_rule():
    a, s = text(REF / "amplify.md"), text(REF / "sharpen.md")
    link = "بعد الاختيار يتكتب برومبت فوري بقاعدة الخطوة 7 في `references/council.md`"
    assert a.count(link) == 2
    assert a.index("3. التوصية بتتحط أول خيار") < a.index(f"4. {link}") < a.index("## الحركات")
    assert a.index("## العميق") < a.index(f"5. {link}")
    assert "السطور الأربعة هي أول قسم فيه وما بتتعرضش مرة تانية لوحدها" in s
    assert "ما يبقاش فيه وقفتين ورا بعض" in s


def test_skill_row_mentions_the_prompt_file_without_a_new_line():
    skill = text(REF.parent / "SKILL.md")
    row = next(r for r in skill.splitlines() if r.startswith("| التطوير |"))
    assert "وبعد الاختيار برومبت تنفيذ في ملف" in row
    assert len(skill.splitlines()) == 209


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
