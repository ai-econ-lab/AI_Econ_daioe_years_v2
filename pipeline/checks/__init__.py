"""Checks a new dataset has to pass, and what they share."""

KEY = ["year", "level", "ssyk_code", "age", "sex"]
# The military is excluded, so every SSYK1 group has a DAIOE score. A missing
# one means unscored occupations are propagating again.
GUARD_METRIC = "daioe_allapps_wavg"
CARRIED_FORWARD = "daioe_carried_forward"
REQUIRED = [*KEY, "occupation", "count", "weight_sum", GUARD_METRIC, CARRIED_FORWARD]
# Failures that can affect many groups or columns name only the first few.
EXAMPLES = 5
