import unittest
from datetime import datetime, timezone

from issued import H, WINDOW, cutoff, evaluate, observed_indices, select_vintages
from replay import EAST


def stamp(year, month, day, hour):
    return int(datetime(year, month, day, hour, tzinfo=EAST).timestamp())


def row(issue, target, mw=500, area="RTO"):
    def raw(t):
        return datetime.fromtimestamp(t, timezone.utc).strftime("%m/%d/%Y %I:%M:%S %p")
    return dict(evaluated_at_utc=raw(issue), forecast_hour_beginning_utc=raw(target),
                forecast_area=area, forecast_load_mw=str(mw))


class IssuedTests(unittest.TestCase):
    def test_cutoff_boundary_and_revision_order(self):
        t = stamp(2026, 7, 2, 17)
        c = stamp(2026, 7, 1, 16)
        selected, counts = select_vintages([
            row(t, t), row(c, t, 600), row(c+1, t),
            row(c-H, t), row(t+H, t)])
        self.assertEqual(selected, {t+H: (c, 600)})
        self.assertEqual(counts["at_or_after_target_start"], 2)
        self.assertEqual(counts["after_cutoff_before_target_start"], 1)

    def test_midnight_end_labels_previous_beginning_date(self):
        self.assertEqual(cutoff(stamp(2026, 7, 2, 0)), stamp(2026, 6, 30, 16))

    def test_daylight_saving_cutoff_is_local_clock(self):
        # Noon EDT follows a previous-day cutoff in EST.
        t = stamp(2026, 3, 8, 12)
        self.assertEqual(cutoff(t), stamp(2026, 3, 7, 16))
        self.assertEqual((t - cutoff(t)) // H, 19)

    def test_conflicting_vintage_and_wrong_area_rejected(self):
        t = stamp(2026, 7, 2, 17)
        c = cutoff(t+H)
        for rows in ([row(c, t, 400), row(c, t, 401)], [row(c, t, area="OTHER")]):
            with self.assertRaises(ValueError):
                select_vintages(rows)

    def test_observation_window_excludes_late_actual(self):
        t = stamp(2026, 7, 2, 17)
        visible = cutoff(t) - H
        ordered = [visible-WINDOW, visible-WINDOW+H, visible, visible+H]
        self.assertEqual(observed_indices(ordered, t, 1), (1, 3))

    def test_incomplete_match_not_silently_dropped(self):
        with self.assertRaisesRegex(ValueError, "incomplete"):
            evaluate({}, {}, 1, [stamp(2026, 7, 2, 17)])


if __name__ == "__main__":
    unittest.main()
