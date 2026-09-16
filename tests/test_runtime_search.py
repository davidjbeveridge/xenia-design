import sys
import unittest
import random
import itertools
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parents[1] / "skills/xenia-design-director"))

from runtime.search import SearchError, build_reference_index, choose_maximin, lexical_retrieve, mutate_candidate, sample_candidates, search


class SearchTests(unittest.TestCase):
    def test_stratified_coverage_exceeds_random_on_fixed_structural_fixture(self):
        axes = {name: ["a", "b", "c", "d"] for name in ("topology", "timing", "focus", "material")}
        names = sorted(axes)
        cartesian = [dict(zip(names, values)) for values in itertools.product(*(axes[n] for n in names))]
        score = lambda rows: sum(len({row[name] for row in rows}) for name in names)
        stratified_total = random_total = 0
        for seed in range(20):
            rows = sample_candidates(axes, seed=seed, count=6)
            self.assertEqual(score(rows), 16)
            self.assertEqual(len({tuple(sorted(row.items())) for row in rows}), 6)
            baseline = list(cartesian); random.Random(seed).shuffle(baseline)
            stratified_total += score(rows); random_total += score(baseline[:6])
        self.assertGreater(stratified_total, random_total)
        for seed in (True, -1, 2**64):
            with self.assertRaises(SearchError): sample_candidates(axes, seed=seed, count=6)
        with self.assertRaises(SearchError): sample_candidates(axes, seed=1, count=65)

    def test_seed_replay_and_cartesian_bound(self):
        axes = {"color": ["a", "b"], "layout": ["x", "y"]}
        self.assertEqual(sample_candidates(axes, seed=3, count=4), sample_candidates(axes, seed=3, count=4))
        self.assertEqual(len({tuple(sorted(x.items())) for x in sample_candidates(axes, seed=3, count=4)}), 4)

    def test_maximin_covers_dimensions(self):
        pool = [{"a": a, "b": b} for a in (0, 1) for b in (0, 1)]
        chosen = choose_maximin(pool, count=3)
        self.assertEqual({x["a"] for x in chosen}, {0, 1}); self.assertEqual({x["b"] for x in chosen}, {0, 1})

    def test_rights_and_mutation(self):
        index = build_reference_index([{"id": "owned", "medium": "web", "mechanism": "grid", "tags": ["grid"], "source": "x", "rights": "owned"}, {"id": "unknown", "medium": "web", "mechanism": "grid", "tags": ["grid"], "source": "x", "rights": "unknown"}])
        self.assertEqual([x.id for x in lexical_retrieve(index, "grid", production_only=True)], ["owned"])
        with self.assertRaises(SearchError): mutate_candidate({"a": 1}, axis="a", values=[2], seed=1, protected=["a"])

    def test_invalid_bounds(self):
        with self.assertRaises(SearchError): sample_candidates({"a": []}, seed=1)
        with self.assertRaises(SearchError): sample_candidates({"a": [1]}, seed=1, count=2)
        with self.assertRaises(SearchError): choose_maximin([{"a": 1}], weights={"a": 0}, count=1)
        with self.assertRaises(SearchError): sample_candidates({"x": ["a", "a"]}, seed=1, count=2)
        with self.assertRaises(SearchError): choose_maximin([{"a": "x"}], weights={"a": float("nan")}, count=1)
        with self.assertRaises(SearchError): choose_maximin([{"a": "x"}], dimensions=["missing"], count=1)

    def test_reference_fields_and_single_use_protected_generator(self):
        bad = {"id": "x", "medium": None, "mechanism": "m", "tags": [], "source": "s", "rights": "owned"}
        with self.assertRaises(SearchError): build_reference_index([bad])
        protected = (item for item in ["a"])
        with self.assertRaises(SearchError): mutate_candidate({"a": 1}, axis="a", values=[2], seed=1, protected=protected)


if __name__ == "__main__": unittest.main()
