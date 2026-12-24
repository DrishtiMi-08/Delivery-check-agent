"""Everything the agent can change in the TMS. A new action starts here."""
# action name (also the TMS endpoint) -> message key used to read it back to the customer
ACTIONS = {
    "reattempt": "s_reattempt",
    "address": "s_address",
    "payment-mode": "s_prepaid",
    "rto": "s_rto",
}
