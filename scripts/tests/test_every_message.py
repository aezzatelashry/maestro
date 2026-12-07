"""Every-message rules: the ladder, status line, lenses, goals, scope guard, counter and their wiring."""

import re
import subprocess
import sys

from helpers import LEDGER, REPO, SCRIPTS
from test_docs import missing_paths

REF = REPO / "skills" / "maestro" / "references"
FILE = REF / "every-message.md"
sys.path.insert(0, str(SCRIPTS / "hooks"))

import user_prompt


def text(path=FILE):
    return path.read_text(encoding="utf-8")


def section(title, nxt=None):
    body = text().split(title, 1)[1]
    return body.split(nxt, 1)[0] if nxt else body


def table_rows(block):
    rows = [r for r in block.splitlines() if r.startswith("|") and "---" not in r]
    return [[c.strip() for c in r.strip().strip("|").split("|")] for r in rows[1:]]


def ledger(*args):
    return subprocess.run(
        [sys.executable, LEDGER, *args], capture_output=True, text=True, encoding="utf-8", check=False
    )


def test_file_shape_paths_and_banned_words():
    t = text()
    assert t.startswith("<!-- Maestro · Copyright")
    assert 90 <= len(t.splitlines()) <= 145  # +9 lines for the top summary
    assert missing_paths(FILE) == []
    for word in ("جديد", "عبقري", "أعلى معايير"):
        assert word not in t, word
    for title in ("## 1. السلّم", "## 2. سطر الحالة", "## 3. عدسة التخصص", "## 4. الهدف الحالي والطابور"):
        assert title in t, title
    assert t.index("## 5. حارس السياق") < t.index("## 6. خريطة الهدف") < t.index("## 7. العدّاد")
    assert t.index("## 8. القفل") < t.index("## حدود لازم تتقال")


def test_ladder_has_three_tiers_that_point_at_the_existing_rules():
    s = section("## 1. السلّم", "## 2.")
    rows = table_rows(s)
    assert [r[0] for r in rows] == ["**سؤال**", "**صغير**", "**بناء**"]
    question, small, build = rows
    assert "إجابة على طول" in question[2] and "من غير تطوير ولا سطور أربعة ولا ملف" in question[2]
    assert "الحجم «صغير» في جدول الفقرة 1 من `SKILL.md`" in small[1]
    assert "تعديل واضح في ملف أو اتنين" in small[1] and "«نفّذ على طول»" not in small[1]
    assert "جملة «فهمت» في سطر الحالة وتنفيذ. من غير وقفة ومن غير السطور الأربعة" in small[2]
    assert "`references/sharpen.md`" in small[2]
    assert "أي شغل حجمه متوسط أو كبير" in build[1] and "رد على استشاري" in build[1]
    assert "ناتج لمرة واحدة حجمه متوسط أو كبير" in build[1] and "فكرة من غير أمر تنفيذ" in build[1]
    assert "التطوير (`references/amplify.md`)" in build[2]
    assert "«برومبت فوري» في الخطوة 7 من `references/council.md`" in build[2]
    assert "«زي ما قلت»، «بس نفّذ»، «كما هو»، `as is`" in s and "رسالة «فكرة:» لسه مجلس" in s
    assert "صفوف «نفّذ على طول» ومفاتيح التخطّي في `references/amplify.md` بتقرر **هل خيارات التطوير بتتعرض** بس" in s
    assert "ما بتقررش الدرجة ولا الطابور" in s
    assert "لكنه لسه «بناء»، ولو فيه هدف مفتوح بيروح الطابور" in s
    # the rules it points to still say what the ladder relies on
    a, sh = text(REF / "amplify.md"), text(REF / "sharpen.md")
    assert "| **نفّذ على طول** |" in a and "«زي ما قلت» / «بس نفّذ» / «كما هو» / `as is`" in a
    assert "الطلب الصغير اللي رايح لمنفّذ بياخد الجزء ب بس، من غير سطور ولا وقفة" in sh
    assert "### 7." in text(REF / "council.md") and "#### برومبت فوري (من غير مجلس)" in text(REF / "council.md")


def test_status_line_shape_and_omission_rule():
    s = section("## 2. سطر الحالة", "## 3.")
    line = (
        "`المايسترو · <الدرجة> · <العدسة لو فيه شغل> · فهمت: <جملة واحدة> · "
        "الهدف الحالي: <الاسم، المرحلة i من n> · في الطابور: <k>`"
    )
    assert line in s
    assert "سطر واحد مش أكتر" in s and "أول سطر في كل رد" in s
    assert "مفيش هدف مفتوح يبقى «الهدف الحالي» و«في الطابور» يتشالوا" in s
    assert "واقف عند المرحلة i" in s
    assert "الدرجة «متابعة»" in s and "الطابور الفاضي ما يتكتبش «0»" in s
    assert "جزء «فهمت» يتشال" in s
    assert "`· العدسة: <كذا> (افتراض)` جوه السطر نفسه" in s
    assert "بالشكل العربي ده دايمًا، حتى لو سطر الهدف جاي من الـ hook بالإنجليزي" in s


def test_every_lens_is_a_real_roster_seat():
    roster = text(REF / "council-roster.md")
    seats = {r[0] for r in table_rows(roster) if len(r) == 3}
    block = section("## 3. عدسة التخصص", "## 4.")
    rows = table_rows(block)
    domains = [r[0] for r in rows]
    assert domains == ["برمجة", "مستند هندسي", "تحليل بيانات", "واجهة أو تصميم", "كتابة", "بحث"]
    named = [name for r in rows for name in re.findall(r"«([^»]+)»", r[1])]
    assert len(named) >= 12
    for name in named:
        assert name in seats, name
    assert "قواعد `references/documents.md`" in rows[1][2]
    assert "من غير قايمة تانية" in block
    assert "اختار واحد واكتبه في سطر الحالة بـ «(افتراض)»" in block
    assert "العدسة دور لنفس الموديل مش خبير حقيقي" in block
    assert "حتى لو المالك ما قالوش" in block
    assert "الجزء ب في `references/sharpen.md`" in block
    assert "دور لنفس الموديل" in text(REF / "council.md") or "المقاعد أدوار لنفس الموديلات" in text(REF / "council.md")


def test_goal_commands_in_the_file_exist_in_ledger_help():
    s = section("## 4. الهدف الحالي والطابور", "## 5.")
    used = re.findall(r"ledger\.py goal (\w+)", s)
    assert set(used) == {"set", "phase", "queue", "done", "switch", "show"}
    top = ledger("goal", "--help").stdout
    choices = re.search(r"\{([^}]*)\}", top).group(1).split(",")
    assert set(used) <= set(choices)
    for cmd, flags in (("set", ["--name", "--phases", "--phase", "--prompt"]), ("queue", ["--name", "--prompt"])):
        help_text = ledger("goal", cmd, "--help").stdout
        for flag in flags:
            assert flag in help_text and flag in s, (cmd, flag)
    assert ledger("goal", "phase", "--help").returncode == 0
    assert "`ledger.py goal set --name NAME --phases N [--phase i] [--prompt PATH]`" in s
    assert "`ledger.py goal queue --name NAME [--phases N] [--prompt PATH]`" in s


def test_queue_rule_and_one_goal_at_a_time():
    s = section("## 4. الهدف الحالي والطابور", "## 5.")
    assert "هدف واحد في المرة" in s
    assert "بيتسجّل (`goal set`) لما برومبت يبدأ يتنفّذ" in s
    assert "يتكتب له برومبت بالقاعدة العادية" in s and "بـ `goal queue` وما يبدأش" in s
    assert "`goal switch` بس لما المالك يقول صريح «بدّل» أو «وقّف الحالي»" in s
    assert "السؤال والتعديل الصغير اللي جوه الهدف بيتنفّذوا عادي" in s
    assert "المايسترو ما يبدأش هدف من عنده" in s
    assert "قاعدة الطابور بتمشي الأول قبل «المكان» و«الرد» في `references/council.md`" in s
    assert "والشغل **ما يكمّلش**" in s and "بدّل ونفّذه دلوقتي (الهدف الحالي يتوقّف عند مرحلته)" in s
    assert "فكرة من غير أمر تنفيذ ما تدخلش الطابور غير لو المالك اختار تنفيذها" in s
    assert "خيار `--project` لأوامر `goal` بس، و`estimate` و`unrated` مالهمش" in text()


def test_scope_guard_text_options_and_the_two_examples():
    s = section("## 5. حارس السياق", "## 6.")
    assert "برّه مراحل الهدف الحالي **المالك ما طلبوش في رسالته**" in s
    assert "الحارس على مبادرة المايسترو والمنفّذين، مش على طلبات المالك" in s
    assert "المعيار بين الاتنين هو معيار قبول المرحلة الحالية" in s
    assert "فهي جزء من الهدف" in s and "فهي اكتشاف جانبي" in s
    assert "`goal set ... --phases` والعدّاد يتحدّث ويتقال في سطر" in s
    assert "«خروج عن السياق» في 4 سطور: هو إيه، وليه محتاجه، وتكلفته التقريبية" in s
    assert "وإيه اللي يحصل لو ما اتعملش" in s
    assert "**كمّل جوه الهدف** / **اسمح بالخروج ده** / **حطّه في البنك**" in s
    assert "التوصية أول خيار" in s
    rows = table_rows(s)
    side, needed = rows[0], rows[1]
    assert "اكتشاف جانبي" in side[0] and "عيب في حتة تانية" in side[1]
    assert "`parked` في `ideas.md`" in side[2] and "ما يتنفّذش، ومن غير وقفة" in side[2]
    assert "ما يكملش من غيرها" in needed[0] and "جزء من الهدف مش خروج" in needed[2]
    assert "بتتقال في سطر الحالة" in needed[2]
    assert "رسالة المالك نفسه بتطلب حاجة برّه الهدف بتتصنّف عادي" in s
    assert "بناء يروح الطابور بقاعدة البند 4، وسؤال أو صغير يتنفّذ" in s
    assert "الهدف لسه مفتوح وواقف عند مرحلته" in s
    assert "وقفة الحارس هي الوحيدة اللي الملف ده بيضيفها" in s
    assert "الفقرة 6 في `SKILL.md`" in s and "قاعدة «الرد» في `references/council.md`" in s
    assert "ما يبقاش فيه وقفتين ورا بعض" in text(REF / "sharpen.md")
    assert "إلا الاستثناء المكتوب في قاعدة" in s
    assert "ده استثناء من قاعدة أداة الخيارات في الفقرة 6 من `SKILL.md`" in text(REF / "council.md")
    assert (REF / "templates" / "ideas.md").is_file()


def test_goal_map_rules():
    s = section("## 6. خريطة الهدف", "## 7.")
    assert "كل منفّذ بيتشغّل وكل ملف بيتكتب وكل PR بيتفتح يتنسب لمرحلة" in s
    assert "«الباقي عشان الهدف يتقفل: ...»" in s
    assert "PR مسودة، أو فرع ما اترفعش، أو معيار «ماتجرّبش»" in s
    assert "من غير قرار" in s and "`goal done`" in s
    assert "الدفاتر مش خروج وبتتعمل من غير وقفة" in s
    for ledger_item in ("برومبت الهدف اللي في الطابور", "سطور `ideas.md`", "`docs/STATUS.md` و`state.json`"):
        assert ledger_item in s, ledger_item


def test_counter_sources_default_table_and_limits():
    s = section("## 7. العدّاد", "## 8.")
    assert "«الحالة» و«تقدير tokens» و«تقدير الوقت»" in s and "سطر إجمالي وسطر المصدر" in s
    assert (
        "`المرحلة 2 من 5 · خلص: ... · باقي: ... · tokens: 180 ألف من تقدير 420 ألف (تخمين × 1.5) · "
        "الباقي حوالي 40 دقيقة (تخمين)`"
    ) in s
    assert "الفعلي قدام التقدير في جدول، وسبب الفرق في سطر" in s
    assert "**المصدر إجباري.**" in s and "ممنوع رقم تقدير من غير وسم" in s
    assert "`ledger.py estimate --model M --role R`" in s
    assert "«من سجلك (ن تشغيلة)»" in s and "(5 تشغيلات أو أكتر)" in s
    assert "`not enough data`" in s and "اكتب «تخمين»" in s
    assert "2026-12-06" in s and "قياس جلسة واحدة" in s
    assert [r[:2] for r in table_rows(s.split("لو رجّع `not enough data`")[1])] == [
        ["builder (Sonnet)", "60 إلى 160 ألف"],
        ["reviewer (Sonnet)", "50 إلى 60 ألف"],
        ["deep-reviewer (Opus)", "80 إلى 130 ألف"],
        ["Haiku", "40 إلى 60 ألف"],
        ["expert", "10 إلى 20 ألف"],
    ]
    assert "استهلاك الجلسة الرئيسية مش داخل في العدّاد، لأن السجل بيقيس المنفّذين بس" in s
    assert "الفعلي في الجلسة اللي اتقاست طلع حوالي مرة ونص التقدير" in s and "أقل من الفعلي" not in s
    assert "اضرب أرقام الجدول في 1.5 واكتب إنك عملت كده" in s
    assert "المدة قاعدة واحدة: لو `estimate` رجّع المدة `not enough data`، اكتب «ما اتقدّرش»" in s
    assert "لحد ما أول منفّذ في الهدف يخلص" in s and s.count("ما اتقدّرش") == 1


def test_estimate_command_matches_the_rule(tmp_path):
    help_text = ledger("estimate", "--help").stdout
    assert "--model" in help_text and "--role" in help_text
    ledger_file = tmp_path / "ledger.jsonl"
    empty = ledger("estimate", "--model", "sonnet", "--role", "builder", "--file", str(ledger_file))
    assert empty.stdout.startswith("not enough data")
    for i in range(5):
        done = ledger(
            *("add", "--model", "sonnet", "--role", "builder", "--outcome", "pass", "--task", f"t{i}"),
            *("--tokens", "1000", "--duration-ms", "60000", "--file", str(ledger_file)),
        )
        assert done.returncode == 0, done.stderr
    enough = ledger("estimate", "--model", "sonnet", "--role", "builder", "--file", str(ledger_file))
    assert "n=5" in enough.stdout and "avg 1000" in enough.stdout


def test_lock_and_limits():
    s = section("## 8. القفل", "## حدود")
    assert '`{"every_message": false}` في `config.json`' in s
    assert "«من غير مايسترو» في الرسالة بيقفله للرسالة دي بس" in s
    assert "من غير مايسترو" in user_prompt.OPT_OUT
    limits = section("## حدود لازم تتقال")
    for sentence in (
        "الـ hook بيفكّره وما بيجبرش",
        "ما اتجرّبتش على استخدام حقيقي",
        "التقديرات تقريبية",
        "العدسة دور لنفس الموديل مش خبير حقيقي",
        "الـ hook بيشتغل لما الإضافة متركّبة كـ plugin بس",
    ):
        assert sentence in limits, sentence


def test_hook_rule_points_at_the_file_and_uses_the_same_three_tiers():
    assert "references/every-message.md" in user_prompt.RULE
    assert FILE.is_file()
    tiers = re.search(r"as (\w+), (\w+) or (\w+)", user_prompt.RULE).groups()
    assert tiers == ("question", "small", "build")
    ladder = {r[0].strip("*") for r in table_rows(section("## 1. السلّم", "## 2."))}
    assert ladder == {"سؤال", "صغير", "بناء"}
    assert "«خروج عن السياق»" in user_prompt.RULE and "«خروج عن السياق»" in text()
    assert "queued as a prompt, not started" in user_prompt.RULE
    assert "that the user did not request" in user_prompt.RULE
    assert len(user_prompt.RULE.split()) <= 60


def test_prompt_template_keeps_nine_headings_and_names_the_counter():
    t = text(REF / "templates" / "prompt.md")
    assert len([x for x in t.splitlines() if x.startswith("## ")]) == 9
    fill = t.split("## جدول المهام والموديلات")[1].split("## 3 طرق")[0]
    for part in (
        "«الحالة»",
        "«تقدير tokens»",
        "«تقدير الوقت»",
        "سطر إجمالي",
        "سطر المصدر",
        "«من سجلك (ن تشغيلة)»",
        "«تخمين»",
    ):
        assert part in fill, part
    assert "اسم العدسة" in t.split("## الفكرة والبديل المختار")[0]
    assert missing_paths(REF / "templates" / "prompt.md") == []


def test_skill_and_council_point_at_the_file_without_growing():
    skill = text(REF.parent / "SKILL.md")
    assert skill.count("references/every-message.md") >= 1
    assert "references/every-message.md" in text(REF / "modes.md")
    assert len(skill.encode("utf-8")) <= 10_000
    assert "`references/every-message.md`" in text(REF / "council.md")
    assert missing_paths(REF.parent / "SKILL.md") == [] and missing_paths(REF / "council.md") == []


def test_summary_at_the_top_is_short_and_covers_the_basics():
    t = text(REF / "every-message.md")
    top = t.split("## 1.")[0]
    summary = top.split("## ملخص")[1]
    assert len([ln for ln in ("## ملخص" + summary).splitlines() if ln.strip()]) <= 12
    for needle in (
        "3 درجات",
        "سطر الحالة",
        "هدف واحد في المرة",
        "حارس السياق",
        "اقرا باقي الملف لبناء أو لما يكون فيه هدف مفتوح بس",
    ):
        assert needle in summary, needle
