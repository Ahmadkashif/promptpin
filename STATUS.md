# Status: done

- Tests, from a clean copy: `25 passed in 2.16s` (`uv run pytest -q`)
- Demo: `uv run promptpin demo`, offline, 2 seconds, writes `demo/index.html`

| Criterion | Evidence |
|---|---|
| 1. Broken and fixed cases shown separately | `test_moves_in_both_directions_are_shown_even_when_the_average_stands_still` |
| 2. Honest interval | `test_interval_matches_the_published_formula`, `test_interval_holds_the_truth_about_95_times_in_100`. On real prompt changes it held the truth 96% to 99% of the time (`bench/results/small-tests.json`) |
| 3. Says when the test is too small | `test_a_small_test_with_no_visible_change_is_not_called_safe`, `test_power_promise_is_kept`, `test_plan` |
| 4. Groups, worst first | `test_groups_are_worst_first_and_wider` |
| 5. Points out format problems | `test_format_breaks_and_new_wording_are_told_apart` |
| 6. Bad, missing and repeated cases | `test_bad_lines_are_named`, `test_missing_cases_are_counted_not_hidden`, `test_repeats_of_a_case_do_not_count_as_more_cases` |
| 7. Gate | `test_gate_stops_a_drop_and_a_test_that_is_too_small` |
| 8. Offline demo page | `test_demo_is_offline_and_self_contained`, viewed at 1280 and 375 pixels wide |

## Known gaps

- HELM states no licence for its recorded results, so only scores and answers cut to 24 characters are in the repo.
- On tests of 20 cases it catches no more real drops than an ordinary interval.
- The format hint cannot see answers that were cut off.
- It relies on scores the user brings.
