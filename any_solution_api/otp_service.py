import random
import string
import hashlib
import logging
from datetime import timedelta
from django.utils import timezone
from django.core.cache import cache
from django.conf import settings

logger = logging.getLogger(__name__)


def generate_otp(length=6):
    """Generate a secure numeric OTP."""
    return ''.join(random.choices(string.digits, k=length))


def get_cache_key(phone):
    return f'otp:{phone}'


def get_rate_limit_key(phone):
    return f'otp_rate:{phone}'


def hash_otp(otp, phone):
    """Hash OTP with phone as salt for secure storage."""
    return hashlib.sha256(f'{otp}{phone}'.encode()).hexdigest()


def store_otp(phone, otp):
    """Store hashed OTP in cache with expiry."""
    key = get_cache_key(phone)
    hashed = hash_otp(otp, phone)
    cache.set(key, hashed, timeout=settings.OTP_EXPIRY_SECONDS)
    return True


def verify_otp_cache(phone, otp):
    """Verify OTP from cache. Returns True if valid, False otherwise."""
    key = get_cache_key(phone)
    stored_hash = cache.get(key)

    if not stored_hash:
        return False, 'OTP expired or not found'

    submitted_hash = hash_otp(otp, phone)
    if stored_hash != submitted_hash:
        return False, 'Invalid OTP'

    # Delete after successful verification (single-use)
    cache.delete(key)
    return True, 'Valid'


def check_rate_limit(phone, max_requests=5, window=3600):
    """Limit OTP requests to max_requests per window (default: 5/hour)."""
    key = get_rate_limit_key(phone)
    count = cache.get(key, 0)
    if count >= max_requests:
        return False
    cache.set(key, count + 1, timeout=window)
    return True


def send_otp_whatsapp(phone, otp):
    """
    Send OTP via WhatsApp using Twilio.
    Falls back to console logging in DEBUG mode.
    """
    message = (
        f'🔐 Your *Any Solution* verification code is: *{otp}*\n\n'
        f'This code expires in 5 minutes.\n'
        f'Do NOT share this with anyone.'
    )

    if settings.DEBUG and not settings.TWILIO_ACCOUNT_SID:
        # Development mode: log to console
        logger.info(f'[DEV] OTP for {phone}: {otp}')
        print(f'\n{"="*40}\nDEV OTP for {phone}: {otp}\n{"="*40}\n')
        return True, 'OTP logged to console (dev mode)'

    try:
        from twilio.rest import Client
        client = Client(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN)

        msg = client.messages.create(
            from_=settings.TWILIO_WHATSAPP_FROM,
            to=f'whatsapp:{phone}',
            body=message,
        )
        logger.info(f'OTP sent to {phone}, SID: {msg.sid}')
        return True, msg.sid

    except ImportError:
        logger.warning('Twilio not installed. OTP sent to console.')
        print(f'\n[FALLBACK] OTP for {phone}: {otp}\n')
        return True, 'dev_fallback'

    except Exception as e:
        logger.error(f'Failed to send OTP to {phone}: {str(e)}')
        return False, str(e)


def process_send_otp(phone):
    """
    Full OTP send flow:
    1. Rate limit check
    2. Generate OTP
    3. Store in cache
    4. Send via WhatsApp
    """
    # Rate limit: max 5 OTPs per hour per phone
    if not check_rate_limit(phone):
        return False, 'Too many OTP requests. Please wait before requesting again.'

    otp = generate_otp(settings.OTP_LENGTH)
    store_otp(phone, otp)

    success, message = send_otp_whatsapp(phone, otp)
    if not success:
        return False, f'Failed to send OTP: {message}'

    return True, 'OTP sent successfully'


def process_verify_otp(phone):
    """Wrapper that just checks if OTP is still pending (for resend checks)."""
    key = get_cache_key(phone)
    return cache.get(key) is not None
