import io
import sys
import unittest

sys.path.insert(0, "..")
sys.path.insert(0, ".")

from simulator import CoherenceSimulator, parse_config


class BenchmarkTestCase1(unittest.TestCase):
    def setUp(self):
        self.operations = [
            "P: Read (X)",
            "Q: Read (X)",
            "Q: Write (X, 10)",
            "Q: Read (X)",
            "Q: Write (X, 15)",
            "P: Write (X, 20)",
            "Q: Read (X)",
        ]
        self.config_text = "\n".join([
            "MEMORY: X=5",
            "PROCESSORS: P, Q",
            *self.operations,
        ])

    def run_protocol(self, protocol):
        config = parse_config("PROTOCOL: {}\n{}".format(protocol, self.config_text))
        simulator = CoherenceSimulator(config)
        simulator.run()
        return simulator

    def test_write_through_benchmark(self):
        simulator = self.run_protocol("WRITE_INVALIDATE_WRITE_THROUGH")
        stats = simulator.bus.stats
        self.assertEqual(simulator.memory.read("X"), 20)
        self.assertEqual(simulator.caches["P"].block("X").value, 20)
        self.assertEqual(simulator.caches["P"].block("X").state, "VALID")
        self.assertEqual(simulator.caches["Q"].block("X").value, 20)
        self.assertEqual(stats.read_hits, 1)
        self.assertEqual(stats.read_misses, 3)
        self.assertEqual(stats.write_hits, 2)
        self.assertEqual(stats.write_misses, 1)
        self.assertEqual(stats.invalidations, 3)
        self.assertEqual(stats.writebacks, 0)

    def test_ownership_benchmark(self):
        simulator = self.run_protocol("WRITE_INVALIDATE_WRITE_BACK")
        stats = simulator.bus.stats
        events = [row["event"] for row in simulator.trace]
        self.assertIn("Q updates X=10 (Write-Hit)", events)
        self.assertIn("P updates X=20 (Write-Miss)", events)
        self.assertEqual(simulator.memory.read("X"), 20)
        self.assertEqual(simulator.caches["P"].block("X").state, "RO")
        self.assertEqual(simulator.caches["Q"].block("X").state, "RO")
        self.assertEqual(stats.read_hits, 1)
        self.assertEqual(stats.read_misses, 3)
        self.assertEqual(stats.write_hits, 2)
        self.assertEqual(stats.write_misses, 1)
        self.assertEqual(stats.invalidations, 2)
        self.assertEqual(stats.writebacks, 2)

    def test_write_once_benchmark(self):
        simulator = self.run_protocol("WRITE_ONCE")
        stats = simulator.bus.stats
        self.assertEqual(simulator.memory.read("X"), 20)
        self.assertEqual(simulator.caches["P"].block("X").state, "VALID")
        self.assertEqual(simulator.caches["Q"].block("X").state, "VALID")
        self.assertEqual(stats.read_hits, 1)
        self.assertEqual(stats.read_misses, 3)
        self.assertEqual(stats.write_hits, 2)
        self.assertEqual(stats.write_misses, 1)
        self.assertEqual(stats.invalidations, 2)
        self.assertEqual(stats.writebacks, 0)


class BenchmarkTestCase2(unittest.TestCase):
    def test_three_processor_two_variable_ownership(self):
        text = """PROTOCOL: WRITE_INVALIDATE_WRITE_BACK
MEMORY: X=10, Z=80
PROCESSORS: P1, P2, P3
P1: Read (X)
P2: Read (X)
P3: Read (X)
P1: Write (X, 35)
P1: Read (Z)
P2: Read (X)
P3: Write (X, 15)
P1: Write (Z, 81)
"""
        config = parse_config(text)
        simulator = CoherenceSimulator(config)
        simulator.run()
        stats = simulator.bus.stats

        self.assertEqual(simulator.memory.read("X"), 35)
        self.assertEqual(simulator.memory.read("Z"), 80)
        self.assertEqual(simulator.caches["P1"].blocks["X"].value, 35)
        self.assertEqual(simulator.caches["P1"].blocks["X"].state, "INV")
        self.assertEqual(simulator.caches["P2"].blocks["X"].state, "INV")
        self.assertEqual(simulator.caches["P3"].blocks["X"].state, "RW")
        self.assertEqual(simulator.caches["P1"].block("Z").state, "RW")
        self.assertEqual(simulator.caches["P1"].block("Z").value, 81)
        self.assertEqual(stats.read_misses, 5)
        self.assertEqual(stats.write_hits, 2)
        self.assertEqual(stats.write_misses, 1)
        self.assertEqual(stats.invalidations, 3)
        self.assertEqual(stats.writebacks, 1)


class ParserAndBonusTests(unittest.TestCase):
    def test_parser_rejects_unknown_variable(self):
        text = """PROTOCOL: WRITE_ONCE
MEMORY: X=1
PROCESSORS: P1
P1: Read (Z)
"""
        with self.assertRaises(ValueError):
            parse_config(text)

    def test_replacement_writeback(self):
        config = parse_config("""PROTOCOL: WRITE_INVALIDATE_WRITE_BACK
MEMORY: X=1
PROCESSORS: P1
P1: Read (X)
P1: Write (X, 7)
P1: Replace (X)
""")
        simulator = CoherenceSimulator(config)
        simulator.run()
        self.assertEqual(simulator.memory.read("X"), 7)
        self.assertEqual(simulator.bus.stats.writebacks, 1)
        self.assertIsNone(simulator.caches["P1"].block("X"))

    def test_partial_write_update(self):
        config = parse_config("""PROTOCOL: WRITE_UPDATE_PARTIAL_WRITE_THROUGH
MEMORY: X=1
PROCESSORS: P1, P2
P1: Read (X)
P2: Read (X)
P1: Write (X, 9)
""")
        simulator = CoherenceSimulator(config)
        simulator.run()
        self.assertEqual(simulator.memory.read("X"), 9)
        self.assertEqual(simulator.caches["P1"].block("X").value, 9)
        self.assertEqual(simulator.caches["P2"].block("X").value, 9)
        self.assertEqual(simulator.bus.stats.update_broadcasts, 1)

    def test_write_update_write_back(self):
        config = parse_config("""PROTOCOL: WRITE_UPDATE_WRITE_BACK
MEMORY: X=1
PROCESSORS: P1, P2
P1: Read (X)
P1: Write (X, 8)
P1: Replace (X)
""")
        simulator = CoherenceSimulator(config)
        simulator.run()
        self.assertEqual(simulator.memory.read("X"), 8)
        self.assertEqual(simulator.bus.stats.writebacks, 1)


if __name__ == "__main__":
    unittest.main()
