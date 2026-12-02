"""Payment gateways behind one small interface (see base.py). Razorpay is the implemented provider."""

from app.payments.base import GatewayError, GatewayOrder, GatewayPayment, PaymentProvider, PaymentsNotConfigured
from app.payments.razorpay import RazorpayProvider


def get_provider() -> PaymentProvider:
    """The configured provider. Raises PaymentsNotConfigured when no gateway keys are set."""
    from app.config import get_settings

    settings = get_settings()
    if not (settings.razorpay_key_id.strip() and settings.razorpay_key_secret.strip()):
        raise PaymentsNotConfigured("Online payment is not configured (RAZORPAY_KEY_ID / RAZORPAY_KEY_SECRET).")
    return RazorpayProvider(
        key_id=settings.razorpay_key_id.strip(),
        key_secret=settings.razorpay_key_secret.strip(),
        webhook_secret=settings.razorpay_webhook_secret.strip(),
        api_base=settings.razorpay_api_base,
    )


__all__ = [
    "GatewayError",
    "GatewayOrder",
    "GatewayPayment",
    "PaymentProvider",
    "PaymentsNotConfigured",
    "RazorpayProvider",
    "get_provider",
]
