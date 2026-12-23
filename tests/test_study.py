import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from netzanschluss import grid, plant, profiles, storage, study  # noqa: E402

C = study.load()
NET = grid.load_grid(C["grid"]["network"])


class ParkTest(unittest.TestCase):
    def test_storage_share_and_duration(self):
        park = study.park(C)
        self.assertAlmostEqual(park.storage_share, 0.25)
        self.assertGreaterEqual(park.storage_mwh / park.storage_mw, 2.0)
        self.assertAlmostEqual(park.p_emax, 14.2)

    def test_q_of_u(self):
        p = 14.2
        q = study.q_of_u(C, p, [1.02, 1.06, 1.10, 0.98, 1.04])
        np.testing.assert_allclose(q, [0.0, -0.33 * p, -0.33 * p, 0.33 * p, -0.165 * p], atol=1e-12)


class ProfileTest(unittest.TestCase):
    def test_yield_and_clipping(self):
        potential, ac = profiles.pv_available(NET, C)
        self.assertAlmostEqual(potential.sum() / 4 / C["pv"]["module_mwp"], 1080.0, places=6)
        self.assertLessEqual(ac.max(), 10.2 + 1e-12)
        self.assertTrue((ac <= potential + 1e-12).all())
        self.assertLess((potential - ac).sum() / potential.sum(), 0.01)

    def test_time_index(self):
        t = grid.utc_index(NET)
        self.assertEqual(len(t), 35136)
        self.assertEqual(len(t), len(NET.profiles["renewables"]))


class StorageTest(unittest.TestCase):
    def test_hand_example(self):
        charge, discharge, level = storage.dispatch([6, 6, 2, 2, 2], 4, power=2, energy=1, efficiency=1.0)
        np.testing.assert_allclose(charge, [2, 2, 0, 0, 0])
        np.testing.assert_allclose(discharge, [0, 0, 2, 2, 0])
        np.testing.assert_allclose(level, [0.5, 1.0, 0.5, 0.0, 0.0])

    def test_energy_balance(self):
        rng = np.random.default_rng(1)
        available = rng.uniform(0, 10, 2000)
        allowed = rng.uniform(3, 8, 2000)
        eta = 0.95
        charge, discharge, level = storage.dispatch(available, allowed, 4, 8, eta)
        stored = (eta * charge.sum() - discharge.sum() / eta) * storage.DT
        self.assertAlmostEqual(stored, level[-1], places=9)
        self.assertTrue((charge <= np.maximum(available - allowed, 0) + 1e-12).all())
        self.assertTrue((discharge <= np.maximum(allowed - available, 0) + 1e-12).all())
        self.assertTrue(((charge == 0) | (discharge == 0)).all())
        self.assertLessEqual(level.max(), 8 + 1e-9)


class PlantTest(unittest.TestCase):
    def setUp(self):
        self.park = study.park(C)
        self.network = plant.network(C, self.park, plant.cable("NA2XS2Y 1x120 RM/25 12/20 kV", 1, 1.0))

    def test_against_pandapower(self):
        for u, p, q, p_st in [(1.0, 7.0, 0.0, 0.0), (1.04, 7.4, -2.2, -1.5), (0.97, 5.0, 2.0, 2.5)]:
            r = plant.from_nap(self.network, u, p, q, p_st)
            p_pp, q_pp = plant.pandapower_model(
                C, self.network, u, float(r["p_pv"]), float(r["q_pv"]), p_st, float(r["q_st"])
            )
            self.assertAlmostEqual(p_pp, p, places=8)
            self.assertAlmostEqual(q_pp, q, places=8)

    def test_inverse(self):
        r = plant.to_nap(self.network, 1.03, -1.0, 6.0, 1.0)
        back = plant.from_nap(self.network, 1.03, r["p_nap"], -1.0, 1.0)
        self.assertAlmostEqual(float(back["p_pv"]), 6.0, places=9)
        self.assertLess(float(r["p_nap"]), 7.0)

    def test_cable_selection(self):
        cab, row = plant.select_cable(C, 1.0, 7.4, 4.686, 7.1)
        self.assertGreaterEqual(row["rated_a"], row["required_a"])
        smaller = [t for t in C["cable"]["types"] if plant.cable(t, 1, 1).mm2 < row["total_mm2"]]
        for t in smaller:
            self.assertLess(plant.cable(t, 1, 1.0).rated_a, row["required_a"])


class GridTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ts = grid.TimeSeriesGrid(grid.load_grid(C["grid"]["network"]), 1.02)
        cls.s = cls.ts.injections()

    def test_busbar_control(self):
        net = grid.study_case(NET, "lPV")
        grid.run_controlled(net, 1.02)
        self.assertAlmostEqual(net.res_bus.vm_pu.at[grid.busbar(net)], 1.02, places=9)

    def test_fixed_point_against_newton(self):
        cols = [0, 17000, 30000]
        v, _, _ = self.ts.solve(self.s[:, cols], bus=35, p=np.array([0.0, 5.0, 7.4]))
        for k, p in enumerate([0.0, 5.0, 7.4]):
            u_error, i_error = self.ts.validate(self.s[:, cols[k]], 35, p, 0.0, v[:, k])
            self.assertLess(u_error, 1e-8)
            self.assertLess(i_error, 1e-6)

    def test_study_case_matches_simbench(self):
        net = grid.study_case(NET, "lW")
        self.assertAlmostEqual(net.ext_grid.vm_pu.iat[0], 1.015)
        wind = net.sgen[net.sgen.type == "Wind_MV"]
        np.testing.assert_allclose(wind.p_mw, NET.sgen.loc[wind.index, "p_mw"])


class ResultTest(unittest.TestCase):
    def test_tables(self):
        tables = study.TABLES
        if not (tables / "annual.csv").exists():
            self.skipTest("results not generated")
        annual = pd.read_csv(tables / "annual.csv")
        self.assertLess(annual.balance_mwh.abs().max(), 1e-6)
        self.assertTrue(annual.ratings_ok.all())
        self.assertEqual(annual.band_violations.sum(), 0)
        self.assertEqual(annual.overloads.sum(), 0)
        self.assertTrue((annual.p_nap_max_mw <= annual.p_av_e_mw + 1e-6).all())
        self.assertEqual(annual.pv_curtailed_while_discharging.sum(), 0)
        connection = pd.read_csv(tables / "connection.csv").set_index("site")
        self.assertTrue((connection.p_av_e_mw <= connection.hosting_mw + 1e-9).all())
        # P_AV,E is the smallest grid limit of all study cases, rounded down to the configured step.
        hosting = pd.read_csv(tables / "hosting.csv")
        step = C["criteria"]["hosting_step_mw"]
        for site, limits in hosting.groupby("site").hosting_mw:
            expected = min(np.floor(limits.min() / step + 1e-9) * step, study.park(C).p_emax)
            self.assertAlmostEqual(connection.at[site, "p_av_e_mw"], expected, places=9)
        limit = pd.read_csv(tables / "hosting_check.csv")
        self.assertTrue((limit.du_newton <= C["criteria"]["du_max"] + 1e-9).all())
        # Where the grid limits the park, the next point searched above the limit must fail
        # and lie within the search resolution.
        curve = pd.read_csv(tables / "hosting_curve.csv")
        for row in hosting[hosting.hosting_mw < hosting.searched_to_mw].itertuples():
            points = curve[(curve.site == row.site) & (curve.case == row.case)]
            above = points[points.p_mw > row.hosting_mw + 1e-9].sort_values("p_mw").iloc[0]
            self.assertFalse(above.passed)
            self.assertLessEqual(above.p_mw - row.hosting_mw, C["criteria"]["hosting_resolution_mw"] + 1e-9)
        check = pd.read_csv(tables / "annual_check.csv")
        self.assertLess(check.grid_u_error_pu.max(), 1e-8)
        self.assertFalse(check.duplicated(["site", "time_utc"]).any())
        self.assertLess(check.park_p_error_mw.max(), 1e-8)
        base = pd.read_csv(tables / "base_grid.csv")
        self.assertEqual(int(base.band_violations.iat[0]), 0)


if __name__ == "__main__":
    unittest.main()
