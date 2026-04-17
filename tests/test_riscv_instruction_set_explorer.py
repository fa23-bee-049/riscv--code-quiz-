import unittest

from riscv_instruction_set_explorer import (
    build_shared_instruction_edges,
    extract_manual_extensions_from_text,
    group_instructions_by_extension,
    instructions_in_multiple_extensions,
    normalize_json_extension_tag,
    parse_rv_isa_string,
)


class RiscVExplorerTests(unittest.TestCase):
    def setUp(self):
        self.sample_instr = {
            "add": {"extension": ["rv_i"]},
            "sh1add": {"extension": ["rv_zba"]},
            "andn": {"extension": ["rv_zbb", "rv_zk"]},
            "xperm8": {"extension": ["rv_zbkx", "rv_zbkb"]},
            "amocas_b": {"extension": ["rv_zabha_zacas"]},
        }

    def test_grouping(self):
        grouped = group_instructions_by_extension(self.sample_instr)
        self.assertEqual(grouped["rv_i"], {"add"})
        self.assertEqual(grouped["rv_zba"], {"sh1add"})
        self.assertEqual(grouped["rv_zbb"], {"andn"})
        self.assertEqual(grouped["rv_zk"], {"andn"})

    def test_multi_extension_instructions(self):
        multi = instructions_in_multiple_extensions(self.sample_instr)
        self.assertIn("andn", multi)
        self.assertEqual(sorted(multi["andn"]), ["rv_zbb", "rv_zk"])
        self.assertNotIn("add", multi)

    def test_parse_rv_isa_string(self):
        got = parse_rv_isa_string("RV64IMAFDC_Zicsr_Zifencei")
        self.assertEqual(got, {"I", "M", "A", "F", "D", "C", "Zicsr", "Zifencei"})

    def test_normalize_json_extension_tag(self):
        self.assertEqual(normalize_json_extension_tag("rv_zba"), {"Zba"})
        self.assertEqual(normalize_json_extension_tag("rv64_zknd"), {"Zknd"})
        self.assertEqual(normalize_json_extension_tag("rv_zabha_zacas"), {"Zabha", "Zacas"})

    def test_manual_extension_extraction(self):
        text = """
        This chapter covers RV64IMAFDC_Zicsr_Zifencei.
        It also includes Zba and Zbb and custom Xfoo.
        """
        exts = extract_manual_extensions_from_text(text)
        self.assertTrue({"I", "M", "A", "F", "D", "C"}.issubset(exts))
        self.assertIn("Zicsr", exts)
        self.assertIn("Zifencei", exts)
        self.assertIn("Zba", exts)
        self.assertIn("Zbb", exts)
        self.assertIn("Xfoo", exts)

    def test_shared_graph_edges(self):
        edges = build_shared_instruction_edges(self.sample_instr)
        self.assertEqual(edges[("rv_zbb", "rv_zk")], 1)
        self.assertEqual(edges[("rv_zbkb", "rv_zbkx")], 1)


if __name__ == "__main__":
    unittest.main()
