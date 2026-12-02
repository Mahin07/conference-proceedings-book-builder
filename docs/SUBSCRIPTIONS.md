# Public site, annual subscriptions and Razorpay payments

The public site at `/` introduces ConferenceBookManager and lists the annual plans. A visitor chooses a
plan, registers their organization (a university or an independent conference organizer) at
`/university/register`, and pays at `/university/register/payment`. The account is activated only
after the server has verified the payment with Razorpay. The contact person then receives an email
with a one-time link to set their password (`/activate`).

The original admin-reviewed request form is still available at `/university/register?mode=request`,
and administrators can still create universities by hand.

## How payment is verified

The browser is never trusted. A payment counts only when one of these happens:

1. **Checkout callback.** The server checks `razorpay_signature` (HMAC-SHA256 of
   `<stored order id>|<payment id>` with the key secret). It then fetches the payment from Razorpay's
   API and requires that it is `captured`, belongs to that order, and has exactly the stored amount
   and currency.
2. **Webhook** (`payment.captured`, `order.paid`, `payment.failed`). The server checks
   `X-Razorpay-Signature` (HMAC-SHA256 of the raw body with the webhook secret). Each
   `x-razorpay-event-id` is stored once, so a repeated delivery is acknowledged without being
   processed again.

Both paths lock the payment row and activate the organization at most once. These cases never
activate anything; they are recorded on the payment and alerted to operators (`ALERT_WEBHOOK_URL`):

- the amount or currency does not match;
- a second payment arrives after activation;
- the signature is invalid.

Amounts always come from the plan stored in the database, never from the browser.

## Setting it up

1. **Razorpay account.** Create API keys (Dashboard → Account & Settings → API Keys). Start with
   **test mode** keys (`rzp_test_…`). In Payment capture settings, choose **automatic capture**.
   Payments that are only `authorized` are treated as pending until Razorpay captures them.
2. **Webhook.** Dashboard → Webhooks → Add:
   - URL: `https://<SITE_ADDRESS>/api/subscriptions/payments/razorpay/webhook`
   - Events: `payment.captured`, `order.paid`, `payment.failed`
   - Secret: a long random value. This is `RAZORPAY_WEBHOOK_SECRET`, not the key secret.
3. **Environment** (`.env.production`):

   | Variable | Purpose |
   |---|---|
   | `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET` | API keys. Empty = online payment off; registration still works. |
   | `RAZORPAY_WEBHOOK_SECRET` | Webhook signing secret. Without it, webhooks are rejected and only the checkout callback can confirm payments. |
   | `ACTIVATION_LINK_HOURS` | Lifetime of the "set your password" link (default 72). |
   | `SUPPORT_EMAIL` | Shown in the public site's contact section. |
   | `SMTP_*` | Required for the registration and activation emails (see DEPLOYMENT.md). |

4. **Real prices.** Migration `0015` installs three plans with **sample prices**. The site labels
   them "Sample prices", and they cannot be charged with live (`rzp_live_…`) keys. Set the real
   values as a platform admin, prices in paise (₹74,999 = `7499900`):

   ```bash
   curl -s https://<site>/api/platform-admin/subscription-plans -H "Authorization: Bearer <admin token>"
   curl -s -X PATCH https://<site>/api/platform-admin/subscription-plans/<plan id> \
        -H "Authorization: Bearer <admin token>" -H "Content-Type: application/json" \
        -d '{"price_minor": 7499900, "is_placeholder": false}'
   ```

   You can also change `name`, `summary`, `features`, `limits`, `duration_months`, `is_active`,
   `is_featured` and `sort_order`. Recent payments are listed at
   `GET /api/platform-admin/payments` for reconciliation.

5. **Go live.** Once a test payment works end to end, switch to live keys and a live webhook.

## States a registrant can see

| State | Meaning |
|---|---|
| Awaiting payment | Registered, not paid. The private link in the "Continue your registration" email reopens it at any time. |
| Payment cancelled | The checkout window was closed. Nothing was charged; pay again whenever ready. |
| Payment failed | Razorpay declined the payment. The reason is shown; retrying reuses the same registration and order. |
| Payment pending verification | Paid, but Razorpay has not confirmed the capture yet. The page keeps checking; the webhook finishes it. |
| Payment needs checking | Amount mismatch or duplicate payment. Nothing is activated; operators are alerted; the page asks not to pay again. |
| Payment received | Organization activated: organization ID, transaction reference, subscription dates. |
| Email delivery pending | Activated, but the activation email could not be sent (for example SMTP not configured). "Send the activation email again" issues a new link. |

## Rules worth knowing

- **One organization per email.** A second registration with an email that is already waiting for
  payment is refused, and a fresh private link is emailed to that address instead. An email that
  already has an account is refused, with a pointer to sign in or reset the password.
- **No passwords by email.** The owner account is created without a usable password. The
  activation link is a single-use, expiring token, and only its hash is stored.
- **Subscriptions run for the plan's duration** from the verified payment. Renewal, expiry
  enforcement, refunds and invoices (GST) are **not implemented**. Plan limits (conferences, staff
  seats) are shown on the site but **not enforced** by the application yet.
- **Rate limits.** Public registration is limited to 5 requests per hour per address (shared with the
  request-access form). Guessing private links is rate limited, and activation emails are limited
  to 3 per hour per registration.

## Testing without real money

- Backend: `tests/test_subscriptions.py` covers the full flow, forged signatures, duplicate
  webhooks, wrong amount or currency, a failed then retried payment, a second payment after
  activation, an expired activation link, duplicate registrations, and checkout without keys. It
  uses a fake Razorpay server.
- Browser: `e2e/subscription_e2e.js` with `e2e/razorpay_stub.py` (a local stand-in for Razorpay's
  API, for tests only). See the comments at the top of each file. Razorpay's own payment window
  is replaced by a scripted double, so a real Razorpay test-mode payment should still be made once
  before going live.
