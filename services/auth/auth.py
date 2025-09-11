import datetime
from pydantic import ValidationError
from quart import Blueprint, request, jsonify, g
from validations.valid import ValidatePhone, ValidateToken, ValidatePassword
from telethon.errors import SessionPasswordNeededError, PhoneCodeInvalidError, PhoneCodeExpiredError
from utils.jwt import gen_jwt
from quart_cors import cors
from database.fn import create_user, find_user_phone
from cache.redis_tp import r
from tg.telegram_connect import client

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")

PHONE_HASH_TTL = 300  # 5 minutes
CODE_ATTEMPTS_LIMIT = 3

@auth_bp.route('/validatenumber', methods=['POST'])
async def authorize():
    try:
        data = await request.get_json()
        validated_number = ValidatePhone(**data)
        phone = validated_number.phone

        if not client.is_connected():
            await client.connect()

        attempts_key = f"code_attempts:{phone}"
        current_attempts = r.get(attempts_key)
        if current_attempts and int(current_attempts) >= CODE_ATTEMPTS_LIMIT:
            return jsonify({"error": "Too many code requests. Please try again later."}), 429

        sent = await client.send_code_request(phone)
        
        phone_hash_key = f"phone_hash:{phone}"
        r.setex(phone_hash_key, PHONE_HASH_TTL, sent.phone_code_hash)
        
        r.incr(attempts_key)
        r.expire(attempts_key, PHONE_HASH_TTL)
        
        return jsonify({
            "message": "Verification code sent successfully",
            "expires_in": PHONE_HASH_TTL
        }), 200

    except ValidationError as e:
        return jsonify({"error": "Invalid phone number format", "details": e.errors()}), 400
    except Exception as e:
        print(f"Error in authorize: {str(e)}")
        return jsonify({"error": "Failed to send verification code"}), 500

@auth_bp.route('/token', methods=['POST'])
async def verify_token():
    print(1)
    try:
        req = await request.get_json()
        validated_token = ValidateToken(**req)
        phone = validated_token.phone
        code = validated_token.code
        vault_utl = validated_token.vault_url

        if not client.is_connected():
            await client.connect()

        phone_hash_key = f"phone_hash:{phone}"
        phone_hash = r.get(phone_hash_key)
        
        if not phone_hash:
            return jsonify({"error": "Verification session expired or invalid"}), 400

        if isinstance(phone_hash, bytes):
            phone_hash = phone_hash.decode('utf-8')

        r.setex(f"auth:{phone}", 600, vault_utl)
        await client.sign_in(
            phone=phone,
            code=code,
            phone_code_hash=phone_hash
        )

        r.delete(phone_hash_key)
        r.delete(f"code_attempts:{phone}")

        token = await generate_user_token(phone, vault_utl)

        return jsonify({
            "message": "Authentication successful",
            "access_token": str(token)
        }), 200

    except SessionPasswordNeededError:
        return jsonify({
            "error": "two_factor_required",
            "message": "Two-step verification is enabled. Please provide your password."
        }), 403
    except PhoneCodeInvalidError:
        return jsonify({"error": "Invalid verification code"}), 400
    except PhoneCodeExpiredError:
        r.delete(f"phone_hash:{validated_token.phone}")
        return jsonify({"error": "Verification code expired"}), 400
    except ValidationError as e:
        return jsonify({"error": "Invalid request data", "details": e.errors()}), 400
    except Exception as e:
        print(f"Error in verify_token: {str(e)}")
        return jsonify({"error": "Authentication failed"}), 500

@auth_bp.route('/two_step_verification', methods=['POST'])
async def two_step_verification():
    """Handle two-step verification when enabled"""
    try:
        req = await request.get_json()
        validate_password = ValidatePassword(**req)

        # Ensure client is connected
        if not client.is_connected():
            await client.connect()

        # Verify password
        await client.sign_in(password=validate_password.password)
        
        phone = validate_password.phone
        vault_url = r.get(f"auth:{phone}")
       
        token = await generate_user_token(phone, vault_url)
        r.delete(f"auth:{phone}")

        return jsonify({
            "message": "Two-step verification successful",
            "access_token": str(token)
        }), 200

    except ValidationError as e:
        return jsonify({"error": "Invalid request data", "details": e.errors()}), 400
    except Exception as e:
        print(f"Error in two_step_verification: {str(e)}")
        return jsonify({"error": "Two-step verification failed"}), 500

@auth_bp.route('/logout', methods=['POST'])
async def logout():
    try:
        if not hasattr(g, 'jwt_payload'):
            return jsonify({"error": "Authentication required"}), 401

        if not client.is_connected():
            await client.connect()

        if await client.is_user_authorized():
            await client.log_out()

        token = g.token
        expiry = g.jwt_payload["exp"]
        current_time = int(datetime.datetime.now(datetime.timezone.utc).timestamp())
        ttl = max(expiry - current_time, 1)
        
        r.setex(f"blacklist:{token}", ttl, "1")

        return jsonify({"message": "Logout successful"}), 200

    except Exception as e:
        print(f"Error in logout: {str(e)}")
        return jsonify({"error": "Logout failed"}), 500

async def generate_user_token(phone, vault_url=None):
    """Generate token for user, creating user record if necessary"""
    try:
        
        user = find_user_phone(phone)
        print(f"user: {user}")
        if not user:
            print(1)
            user = await create_user(phone, vault_url)
            print(f"userrr: {user}")
        print('dubem')
        if not user or len(user) < 3:
            raise ValueError("Invalid user data returned")
            
        return gen_jwt(user_id=user["user_id"], phone=user["phone"])
        
    except Exception as e:
        print(f"Error generating user token: {str(e)}")
        raise
