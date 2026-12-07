"""Request sharpener: the reference file, its wiring, the rules that decide behaviour, the model table."""

import re

from helpers import REPO
from test_docs import missing_paths

REF = REPO / "skills" / "maestro" / "references"
BASE = "https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/"


def text(path):
    return path.read_text(encoding="utf-8")


def skip_words(doc):
    segment = re.search(r"الرسالة فيها (.+?)(?: \||\s\()", doc).group(1)
    return {a or b for a, b in re.findall(r"«([^»]+)»|`([^`]+)`", segment)}


def test_sharpen_is_wired_and_its_paths_exist():
    skill = text(REPO / "skills" / "maestro" / "SKILL.md")
    modes = text(REF / "modes.md")
    assert "`references/sharpen.md`" in skill and "| تحسين الطلب |" in modes
    assert len(skill.encode("utf-8")) <= 10_000
    assert "`references/sharpen.md` الجزء أ" in text(REF / "before-dispatch.md")
    assert "`references/sharpen.md` الجزء ب" in text(REF / "briefs.md")
    assert "references/sharpen.md" in text(REF / "briefs.md")
    for name in ("sharpen.md", "briefs.md", "amplify.md"):
        assert missing_paths(REF / name) == [], name
    assert text(REF / "sharpen.md").startswith("<!-- Maestro · Copyright")
    assert 55 <= len(text(REF / "sharpen.md").splitlines()) <= 95


def test_amplify_says_sharpening_comes_after_the_choice_without_a_second_stop():
    a = text(REF / "amplify.md")
    assert "بييجي بعد الاختيار ومن غير وقفة تانية" in a and "references/sharpen.md" in a


def test_sharpen_pins_when_and_when_not():
    s = text(REF / "sharpen.md")
    assert "طلب حجمه متوسط أو كبير" in s and "«حسّن الطلب» على أي حجم" in s
    assert "الطلب الصغير اللي رايح لمنفّذ بياخد الجزء ب بس، من غير سطور ولا وقفة" in s
    assert "لو السطور الأربعة كلها اتقالت صراحة في الرسالة فدي مواصفات" in s
    assert "صفوف «نفّذ على طول» في `amplify.md`" in s and "طلب الرأي أو المراجعة سؤال" in s
    assert "**مش:** للطلب الصغير، ولا للسؤال" in s
    assert "ولا لما الطلب جاي بمواصفات ومعايير قبول" in s
    assert "بتتحسب بس لما تكون أمر تنفيذ" in s


def test_sharpen_skip_words_are_the_same_as_amplify():
    a, s = skip_words(text(REF / "amplify.md")), skip_words(text(REF / "sharpen.md"))
    assert a == {"زي ما قلت", "بس نفّذ", "كما هو", "as is"}
    assert s == a


def test_sharpen_names_the_four_lines_and_marks_assumptions():
    s = text(REF / "sharpen.md")
    assert "«فهمت طلبك كده» في 4 سطور" in s
    for line in ("**الهدف وليه.**", "**الناتج وشكله:**", "**الحدود:**", "**«تم» يعني إيه:**"):
        assert line in s, line
    assert "تتملى بافتراض مكتوب قدامه كلمة «افتراض:»" in s
    assert s.count("افتراض:") >= 3, "the worked example carries assumptions"


def test_sharpen_pins_the_stop_rule():
    s = text(REF / "sharpen.md")
    assert "بس لو الافتراض لو طلع مش صح: الشغل هيتعمل من الأول، أو حاجة هتتبعت لحد برّه، أو حاجة ما يترجعش فيها" in s
    assert "افتراض عن الشكل أو التنسيق يتصلّح بعدين، فمش سبب للوقفة" in s
    assert "غير كده اعرض السطور الأربعة وكمّل" in s
    assert "ما يبقاش فيه وقفتين ورا بعض" in s
    only = "حاجة هتتبعت برّه أو ما يترجعش فيها"
    assert f"ومن غير وقفة تانية، والافتراض يتكتب «افتراض:» ويتنبّه عليه في الرد. الاستثناء الوحيد: {only}" in s
    assert only in text(REF / "amplify.md"), "both files state the same single exception"
    assert "التطوير بيعرض خياراته وما تسألش عن الافتراضات تاني" in s
    assert "تمام نفّذ / عدّل افتراض / زي ما قلت بالحرف" in s


def test_sharpen_part_b_rules_carry_their_reason():
    s = text(REF / "sharpen.md")
    part = s.split("## ب.")[1].split("### حسب الموديل")[0]
    assert "claude-prompting-best-practices" in part and s.count("claude-prompting-best-practices") == 1
    rules = [line for line in part.splitlines() if line.startswith("- ")]
    assert len(rules) >= 8
    for rule in rules:
        assert "،" in rule or "عشان" in rule or "لأن" in rule, rule
    for needle in ("`<example>`", "`<context>`", "«CRITICAL»", "«نفّذ» مش «اقترح»", "معيار نجاح واضح", "بالاسم"):
        assert needle in part, needle


def test_model_table_has_a_row_per_model_with_a_link_or_unread_and_a_date():
    s = text(REF / "sharpen.md")
    table = s.split("### حسب الموديل")[1]
    assert "2026-12-04" in table and "ممكن تشاور على إصدار تاني" in table
    for model in ("haiku", "sonnet", "opus"):
        row = next(r for r in table.splitlines() if r.startswith(f"| {model} |"))
        assert f"{BASE}prompting-claude-{model}-5-5" in row or "ما اتقراش" in row, model


def test_sharpen_never_judges_the_user_or_promises():
    s = text(REF / "sharpen.md")
    for word in ("طلبك ناقص", "غلط", "ضعيف", "عبقري", "جديد"):
        assert word not in s, word
    assert "من غير مجاملة ولا تقييم لطريقة كتابة المستخدم" in s
    assert "—" not in s
