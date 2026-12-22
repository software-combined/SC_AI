# Security audit: Example Bookings (fictional)

17 December 2026 · Private · Reviewed by AI agents

## In short

Someone who finds an old password reset email could take over a customer's account. If nobody notices damaged booking data for a week, the last good copy is gone.

| Critical | High | Medium | Low |
| --- | --- | --- | --- |
| Act today | Fix within days | Plan the fix | Fix when convenient |
| 0 | 2 | 1 | 1 |

- **Requested scope** — Full
- **Step 1, application code:** Checked
- **Step 2, deployed systems:** Partly checked · 6 of 9 areas fully checked
- **Fact check:** Done
- **Coverage review** — Done · The reviewer matched both inventories and checked all three access limits.
- **Biggest gap:** We could not see who can release new code. The engineering lead can give read access.

## Fix these first

| Issue | Rating | What to do | Owner |
| --- | --- | --- | --- |
| 1 | High | Make password reset links expire after 30 minutes and work once only. | Engineering lead |
| 2 | High | Keep production backups for 30 days, as the policy says. | Platform lead |
| 3 | Medium | Close the two unused admin accounts. | IT lead |

## Issues found

### 1. Password reset links never expire

**High** · Confirmed

- **Problem:** A reset link keeps working for ever, even after it has been used.
- **Why it matters:** Anyone who sees an old email can set a new password and open the account.
- **Fix:** Store an expiry time with each link. Delete the link after its first use.
- **Done when:** A used link and a 31-minute-old link both fail in the test system.
- **Owner:** Engineering lead
- **Evidence:** `accounts/reset.py`, lines 22 to 31, version a1b2c3d.

### 2. Backups are deleted after 7 days instead of 30

**High** · Confirmed

- **Problem:** Production deletes each daily backup after 7 days. The policy requires 30 days. The team closed the ticket for this, but the live setting did not change.
- **Why it matters:** If an error is found after a week, the last good copy is already gone.
- **Fix:** Change the live backup rule to 30 days.
- **Done when:** The live rule says 30 days, and 30 daily copies exist a month later.
- **Owner:** Platform lead
- **Evidence:** Production backup rule, seen 16 December 2026. Ticket BK-42, closed 2 December 2026.

### Smaller issues

| Issue | Rating | What is wrong | Fix | Evidence | Owner |
| --- | --- | --- | --- | --- | --- |
| 3 | Medium · Likely | Nobody has used 2 of the 14 admin accounts since May. | Close both accounts. Check the list each month. | Admin list, 16 December 2026. The IT lead can confirm that nobody needs them. | IT lead |
| 4 | Low · Confirmed | Error pages show the software version. | Hide the version. | `web/errors.py`, line 9, version a1b2c3d. | Engineering lead |

## What we checked

### Scope inventory

| Step | Targets | In scope | Reviewed | Blocked | Source |
| --- | --- | --- | --- | --- | --- |
| 1 | Booking site and service | 2 | 2 | 0 | Release list, 17 December |
| 2 | Production account | 1 | 0 | 1 | Hosting register, 17 December |
| 2 | Security tracker | 1 | 1 | 0 | Service register, 17 December |

### Step 1, application code

| Area | Result | Details | Remaining work |
| --- | --- | --- | --- |
| Customer data separation | Checked | Every booking query filters by customer. | None |
| Admin actions | Checked | The server checks the role on all 12 admin actions. | None |
| Sign-in and sessions | Checked | High · Issue 1. Passwords are stored safely. | None |
| Untrusted input | Checked | User input never becomes part of a database query, command, page or file path. | None |
| Files and uploads | Not applicable | The product does not accept files. | None |
| Secrets and private data | Checked | Low · Issue 4. No secrets in the current code or its history. | None |
| Integrations | Checked | The payment service signs its messages and the code checks them. | None |
| Libraries and build | Checked | No open library alerts. The build uses fixed versions. | None |

### Step 2, deployed systems

| Area | Result | Details | Remaining work |
| --- | --- | --- | --- |
| Admin access | Checked | Medium · Issue 3. Every admin uses a second sign-in step. | None |
| Network exposure | Checked | Only the website is open to the internet. | None |
| Data storage | Checked | All storage is private and encrypted. | None |
| Backups and recovery | Partly checked | High · Issue 2. Read retention settings. Neither the console nor the register showed a restore test. | Blocked · Restore records unavailable · Platform lead to supply the latest result. |
| Logging and alerts | Checked | Activity logs are on. Alerts reach the on-call team. | None |
| Updates and support | Checked | All systems are in support and up to date. | None |
| Stored keys and passwords | Not checked | The key store and the access report both refused our reads. | Blocked · Access denied · Platform lead to provide the access review. |
| Release controls | Not checked | Tried the build system and checked available release records. | Blocked · Build records unavailable · Engineering lead to supply approvals. |
| Security tickets | Checked | 5 closed tickets. 4 fixes are live. The fix for issue 2 is not. | None |

## About this audit

- **Covered:** The booking website, its API and the production cloud account.
- **Code version:** a1b2c3d, the latest main branch. We assumed it is live.
- **How we looked:** Read-only code and cloud access, 15 to 17 December 2026.
- **Limits:** We did not try to break in. Other problems may exist.
