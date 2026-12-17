# Acorn Orders · Fictional example · 17 December 2026

## Production keeps backups for 7 days instead of 30

If the team finds an order error after 8 days, the last correct backup may be gone.

Step 1 (application code) — Complete · Step 2 (deployed systems) — Complete

Main gap — The records do not show whether older daily copies remain available.

### What to do first

- Platform lead — Apply the 30-day rule in production.

## Findings and checks

### F01 · High priority · Open

The team closed both tickets. The next day's settings still showed the shorter period. Each day puts another backup at risk.

Before closing this finding, check that the active rule matches policy P3. After 30 days, confirm that all 30 daily copies are available.

## Evidence and limits

- Source control · Checked — In revision 74bc105, the application requests 30 days. The test confirms this value.
- Infrastructure · Checked — The 16 December export showed a 7-day rule. The last restore test met its target.
- Issue tracking · Checked — The December export listed two production backup tickets. ORD-47 duplicates ORD-42.
