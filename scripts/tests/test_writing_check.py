import subprocess
import sys
from pathlib import Path

import writing_check as w

SCRIPT = Path(w.__file__).resolve()
BEFORE = "في الحقيقة، أود أن أشير إلى أن الموضوع بالغ الأهمية. أتمنى أن يكون هذا مفيدًا"
AFTER = "محتاج الفاتورة قبل الخميس 12 ديسمبر عشان أقفل الحساب. لو فيه مشكلة قولي."


def kinds(text, **kw):
    return {k for _, k, _ in w.check(text, **kw)}


def test_machine_sounding_text_is_flagged():
    assert {"مقدمة", "قفلة"} <= kinds(BEFORE)


def test_plain_text_passes():
    assert w.check(AFTER, max_words=120) == []


def test_each_group_is_found():
    assert "فصحى متكلفة" in kinds("نرجو التكرم بالإحاطة")
    assert "ترجمة من الإنجليزي" in kinds("الإيميل خاصتي")
    assert "مش كذا بس كذا" in kinds("ده مش بس سريع")
    assert "تنسيق" in kinds("**مهم**")
    assert "مجاملة" in kinds("سؤال ممتاز")


def test_fandem_once_is_fine_twice_is_flagged():
    assert w.check("تحت أمرك يا فندم") == []
    assert "عامية مفتعلة" in kinds("أهلًا يا فندم. شكرًا يا فندم")


def test_length_limit():
    assert "طول" in kinds("كلمة " * 130, max_words=120)
    assert "طول" not in kinds("كلمة " * 100, max_words=120)


def test_length_ignores_the_notes():
    text = "كلمة " * 100 + "\n---ملاحظات---\n" + "نقطة " * 60
    assert "طول" not in kinds(text, max_words=120)


def test_line_numbers():
    assert w.check("سطر أول\nفي الحقيقة كده")[0][0] == 2


def test_cli_exit_codes(tmp_path):
    bad = tmp_path / "bad.txt"
    bad.write_text(BEFORE, encoding="utf-8")
    good = tmp_path / "good.txt"
    good.write_text(AFTER, encoding="utf-8")

    def run(f):
        cmd = [sys.executable, "-I", str(SCRIPT), str(f)]
        return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", check=False)

    r = run(bad)
    assert r.returncode == 1 and "مقدمة" in r.stdout
    assert run(good).returncode == 0
