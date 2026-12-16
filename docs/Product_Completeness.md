# JungleBuk — Product Completeness Update

![JungleBuk Logo](../public/logo.jpg)

## Added
- **License keys**: Activation endpoint and UI. Self-hosted use remains free by default. Set `REQUIRE_LICENSE=1` to enforce keys.
- **Backup & Restore**: Full JSON backup download and restore from the dashboard (beyond CSV).
- **One-click installers**: `install.sh` (macOS/Linux) and `install.bat` (Windows).
- **Edge-case handling**: Restore validates the file; license activation is logged; existing error logging remains.
- **Email templates**: Welcome and license-key emails with official branding (see `app/templates/emails/`).

## Still manual (acceptable for first sales)
- Real Stripe checkout still needs your live payment link (placeholder remains).
- Automatic email delivery of license keys after payment requires an external tool (Lemon Squeezy, Gumroad, or a small Stripe webhook).
- Hosted multi-user version: the app already supports multiple accounts on one database. Deploy it with Docker on a VPS and point a domain at it for a simple hosted tier.

## How to sell now
1. Replace the Stripe placeholder on the landing page with a real payment link.
2. After payment, email the buyer the app zip + a license key (or let them self-activate any key on the free tier).
3. Point buyers to the install scripts for the easiest setup.

The self-hosted product is now complete enough for paid distribution.

## Stripe webhook (automatic key delivery)

Endpoint: `POST /api/stripe/webhook`

### Environment variables
```
STRIPE_SECRET_KEY=sk_live_...
STRIPE_WEBHOOK_SECRET=whsec_...
SMTP_HOST=smtp.example.com          # optional, for email delivery
SMTP_PORT=587
SMTP_USER=...
SMTP_PASS=...
SMTP_FROM=noreply@yourdomain.com
```

### Behavior
- Listens for `checkout.session.completed`
- Generates a unique `JB-XXXX-XXXX` key
- Stores it in the licenses table linked to the customer email
- Prints the key to the console
- Emails the key if SMTP is configured

### Setup
1. In Stripe Dashboard create a webhook pointing to `https://your-domain/api/stripe/webhook`
2. Select the event `checkout.session.completed`
3. Copy the signing secret into `STRIPE_WEBHOOK_SECRET`
4. Restart the app

Buyers receive the key automatically and activate it in the dashboard.
