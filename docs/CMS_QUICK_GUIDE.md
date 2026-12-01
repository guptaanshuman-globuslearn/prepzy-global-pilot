# CMS quick guide (for the owner)

The CMS is the page at `/cms`. The same steps are in the app under **Quick guide**.

**The one rule:** nobody approves their own work. Every change needs two different people. Even you, the Owner.

## Sign in
1. Enter email and password.
2. First time only: add the setup key (shown once) to an authenticator app, then type the 6-digit code.
3. Lost phone or locked out: run `python -m prepzy_check.cms_admin reset-totp --email you@...` on the server. Five wrong tries lock you out for a while; wait and try again.
4. A new colleague gets a temporary password from Staff and must change it at first sign-in.

## Edit a question
Items > open the question > **Edit** > change it > Save. This creates a draft. Students see nothing yet.

## Submit for review
Open the draft > **Submit for review**. The page always shows a "Next step" line.

## Review (a second person)
Review queue > open it > **Pass to approval**, **Request changes** or **Reject**. If the validator shows warnings you must tick that you accept them. You cannot review your own draft.

## Approve and publish
A Content lead or the Owner (not the author) opens the reviewed revision > **Approve and publish**. It goes live within seconds. If the live item changed in the meantime, the author presses **Rebase** and it goes round again.

**Owner override** (on by default, can be turned off in Platform): the Owner can tick the override to publish a draft that skipped review, has validator warnings, or whose answer key code cannot prove. Your name is written as the approval in `cartridges/<bank>/review/decisions.jsonl` (only when the publish succeeds). You still cannot approve something you wrote.

## Retire (and restore) a question
Serving > item > **Pull**, or Control room > Change requests > new request. A different Content lead or Owner approves it. Restoring works the same way.

## Edit website wording
Site copy > change the text > give a reason > **Request this change**. The Owner (or any second Owner) approves it in **Change requests**. A Marketing editor can request but cannot approve. If you are the only Owner, ask a Marketing editor to request, then you approve. Claims such as numbers, rankings and guarantees are refused. "Request a return to the previous copy" undoes the last change.

## Feature flags
Feature flags (Owner only): switch a feature on, off or pause it. Pausing is immediate.

## AI settings
AI settings (Owner only): choose a provider and a dated model name for each feature. The API key is set on the server and is never shown or typed in the CMS. A provider with no key on the server is refused with a clear message.

## Audit
Audit lists every sign-in, edit, review, approval, retirement and setting change with who and when. Nothing there contains passwords or keys.

## Who can do what
| Role | Can |
|---|---|
| Writer | edit and submit drafts |
| Reviewer | review, record verdicts |
| Content lead | approve and publish, retire/restore, usage limits, audit |
| Marketing editor | request site copy changes |
| Owner | everything, including staff, flags, AI settings, override |
