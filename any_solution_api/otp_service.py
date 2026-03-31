import random
import string
import hashlib
import logging
from django.core.cache import cache
from django.conf import settings

logger = logging.getLogger(__name__)


def generate_otp(length=6):
    return ''.join(random.choices(string.digits, k=length))


def get_cache_key(phone):
    return f'otp:{phone}'


def get_rate_limit_key(phone):
    return f'otp_rate:{phone}'


def hash_otp(otp, phone):
    return hashlib.sha256(f'{otp}{phone}'.encode()).hexdigest()


def store_otp(phone, otp):
    key = get_cache_key(phone)
    hashed = hash_otp(otp, phone)
    cache.set(key, hashed, timeout=300)
    return True


def verify_otp_cache(phone, otp):
    key = get_cache_key(phone)
    stored_hash = cache.get(key)
    if not stored_hash:
        return False, 'OTP expired or not found'
    submitted_hash = hash_otp(otp, phone)
    if stored_hash != submitted_hash:
        return False, 'Invalid OTP'
    cache.delete(key)
    return True, 'Valid'


def check_rate_limit(phone, max_requests=10, window=3600):
    key = get_rate_limit_key(phone)
    count = cache.get(key, 0)
    if count >= max_requests:
        return False
    cache.set(key, count + 1, timeout=window)
    return True


def reset_rate_limit(phone):
    key = get_rate_limit_key(phone)
    cache.delete(key)


def is_dev_mode():
    sid = settings.TWILIO_ACCOUNT_SID or ''
    return (
        not sid or
        'xxxx' in sid.lower() or
        sid == 'ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx' or
        settings.DEBUG
    )


def send_otp_whatsapp(phone, otp):
    if is_dev_mode():
        print(f'\n{"="*40}')
        print(f'DEV OTP for {phone}: {otp}')
        print(f'{"="*40}\n')
        logger.info(f'[DEV] OTP for {phone}: {otp}')
        return True, 'dev_mode'

    try:
        from twilio.rest import Client
        client = Client(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN)
        msg = client.messages.create(
            from_=settings.TWILIO_WHATSAPP_FROM,
            to=f'whatsapp:{phone}',
            body=f'Your Any Solution OTP: {otp}. Valid 5 mins.',
        )
        return True, msg.sid
    except Exception as e:
        logger.error(f'Twilio error: {str(e)}')
        print(f'\n[FALLBACK] OTP for {phone}: {otp}\n')
        return True, 'fallback'


def process_send_otp(phone):
    if not check_rate_limit(phone):
        return False, 'Too many requests. Wait before trying again.'
    otp = generate_otp(6)
    store_otp(phone, otp)
    success, message = send_otp_whatsapp(phone, otp)
    if not success:
        return False, f'Failed: {message}'
    return True, 'OTP sent'