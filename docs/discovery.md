# Discovery: failed delivery rescue

## Users
- **Customer:** missed or refused a cash-on-delivery parcel. Wants a quick fix in their own language.
- **Ops agent:** chases failed deliveries and needs to see only the cases that need a person.
- **Ops head:** answers to brands for return-to-origin (RTO).

## Today
About 18% of COD orders fail on the first attempt. Each return costs Rs 150 to 200. Failed deliveries are followed up by the ops team; reaching customers takes time and attempts run out.

*Assumption to verify with ops: follow-up is mostly phone calls, many unanswered.*

## Success metrics
| Metric | Now | Target |
|---|---|---|
| RTO rate | 31% | below 24% |
| Re-attempt success | not measured here | above 70% |
| Median time to resolve | not measured here | under 2 hours |

Also watch: reply rate, share handed to ops, wrong reschedules, opt-outs.

## Scope
Contact after a failed attempt; four languages; new slot, corrected address, landmark, prepaid or return; confirmation before writing; one reminder; ops takeover.

## Not in scope
Refunds, discounts or free delivery; a real WhatsApp number; voice calls; rider routing; messages before the first attempt.

A pre-delivery "are you available?" message could prevent some failures. It is a sensible next experiment, but the brief is about rescuing failed attempts.

## Risks
| Risk | Response |
|---|---|
| Message misunderstood, wrong reschedule | Read back and require yes; full timeline; ops takeover |
| TMS slow, failing or losing responses | Retries, rate limit, idempotency keys; hand to ops if unsure |
| Double booking | Same key for the same request |
| Messaging after STOP | Opt-out recorded before calling the TMS, retried until saved |
| Courier remark is wrong (no real attempt) | Customer's answer is logged; ops reviews patterns by rider |
| Personal data exposure | No AI service used; production needs masking and access control |

## Week 1 measurements
Reply rate by language, share resolved without ops, re-attempt success for agent bookings against the rest, every message the rules did not understand.
