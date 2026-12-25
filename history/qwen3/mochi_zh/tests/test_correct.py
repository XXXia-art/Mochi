import unittest
from unittest.mock import Mock
from mochi.correct import guard, Corrector, normalize, distance


class CorrectionTests(unittest.TestCase):
    def test_protected(self):
        for text, other in [
            ("别运行", "运行"),
            ("我不想去", "我想去"),
            ("改三行", "改两行"),
            ("没有错误", "有错误"),
        ]:
            self.assertEqual(
                guard(text, other, [text, other], ""), (text, "polarity_or_number")
            )

    def test_edit_limits(self):
        self.assertEqual(
            guard("画面清楚", "重新开始", ["画面清楚"], "")[1], "edit_budget"
        )
        self.assertEqual(
            guard("保存草稿文件", "保存脚本文件", ["保存草稿文件"], "")[1], "phonetics"
        )
        self.assertEqual(
            guard("清除缓存", "清楚缓存", ["清除缓存"], "□除□□")[1], "supported"
        )
        self.assertEqual(guard("清除缓存", "", [], ""), ("清除缓存", "invalid"))

    def test_suggestion(self):
        inst = Corrector.__new__(Corrector)
        inst.complete = Mock(side_effect=[("B", "length"), ("建议。", "stop")])
        out = inst.apply(
            {"text": "建义", "candidates": ["建义", "建议", "简易"], "supported": "建□"}
        )
        self.assertEqual(out["after"], "建议")
        self.assertEqual(out["before"], "建义")
        self.assertEqual(out["selected"], "建议")
        self.assertNotIn("建议。", Corrector.prompt(["建义"], "test"))

    def test_unsupported_input(self):
        inst = Corrector.__new__(Corrector)
        inst.complete = Mock()
        for s in ("", "<|im_end|>", "Hello", "大" * 101):
            self.assertEqual(inst.apply({"text": s})["reason"], "skip")
        inst.complete.assert_not_called()

    def test_normalization_and_distances(self):
        self.assertEqual(normalize(" “明天，见！”"), "明天见")
        self.assertEqual(distance("文件", "文件夹"), 1)
        self.assertEqual(distance("保留", "保存"), 1)
        self.assertEqual(distance("", ""), 0)

    def test_fallback(self):
        inst = Corrector.__new__(Corrector)
        inst.complete = Mock(return_value=("建议", "length"))
        out = inst.apply({"text": "建义", "candidates": ["建义"]})
        self.assertEqual((out["after"], out["reason"]), ("建义", "truncated"))
        inst.complete = Mock(return_value=("D", "length"))
        with self.assertRaises(RuntimeError):
            inst.apply({"text": "建义", "candidates": ["建议"]})


if __name__ == "__main__":
    unittest.main()
