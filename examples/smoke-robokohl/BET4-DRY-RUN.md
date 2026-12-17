# Bet 4, dry run on the smoke test (doesn't count)

Run 2026-12-17, after the pre-registration (f959e7d), on RoboKohl's smoke landscape. That painting is a smoke test, so the result is a dry run of the harness and counts neither way. The full record, including the text the reader saw and its reply, is bet4-dry-run.json.

The reader got 3 of 6 (threshold 4): value key, darkest side and top hue right; lightest side, bottom hue and shape count wrong.

What the misses show about the harness, not about the log:
- **lightest_side.** The log talks about a sun on the right, and the reader said right. But the sun covers under 3% of the canvas, so by the pre-registered rule the lightest *large* shape is the sky, in the center. The rule measures something the log's author wasn't describing. Changing it for Eris's painting would need a new, dated pre-registration, and this dry run is the reason it might.
- **bottom_hue.** The reader said gray, and the bottom half is green. The log's seen lines describe the ground mostly by value, not color.
- **shape_count.** The reader counted the things the log names (hill, sun, tree, ...). Cortex counts large flat regions, and at 3% the small named things don't count.
