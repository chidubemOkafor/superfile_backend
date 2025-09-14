import datetime
from pydantic import ValidationError
from quart import Blueprint, request, jsonify, g, make_response
from validations.valid import ValidatePhone, ValidateToken, ValidatePassword
from telethon.errors import SessionPasswordNeededError, PhoneCodeInvalidError, PhoneCodeExpiredError
from utils.jwt import gen_jwt
from quart_cors import cors
from database.fn import create_user, find_user_phone
from cache.redis_tp import r
from tg.telegram_connect import client

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")

PHONE_HASH_TTL = 900
CODE_ATTEMPTS_LIMIT = 3

@auth_bp.route('/validatenumber', methods=['POST'])
async def authorize():
    try:
        data = await request.get_json()
        validated_number = ValidatePhone(**data)
        phone = validated_number.phone

        # create the user in the database

        if not client.is_connected():
            await client.connect()

        attempts_key = f"code_attempts:{phone}"
        current_attempts = r.get(attempts_key)
        if current_attempts and int(current_attempts) >= CODE_ATTEMPTS_LIMIT:
            return jsonify({"error": "Too many code requests. Please try again later."}), 429

        # Check if user is already authorized (optional - you might want to allow re-auth)
        if await client.is_user_authorized():
            return jsonify({"error": "Already logged in"}), 400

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
    try:
        req = await request.get_json()
        validated_token = ValidateToken(**req)
        phone = validated_token.phone
        code = validated_token.code
        vault_url = validated_token.vault_url

        if not client.is_connected():
            await client.connect()

        phone_hash_key = f"phone_hash:{phone}"
        phone_hash = r.get(phone_hash_key)
        
        if not phone_hash:
            return jsonify({"error": "Verification session expired or invalid"}), 400

        if isinstance(phone_hash, bytes):
            phone_hash = phone_hash.decode('utf-8')

        # Store vault_url temporarily for potential 2FA
        vault_url_key = f"vault_url:{phone}"
        r.setex(vault_url_key, 600, vault_url)
        
        try:
            await client.sign_in(
                phone=phone,
                code=code,
                phone_code_hash=phone_hash
            )
            
            # If we get here, sign-in was successful (no 2FA)
            r.delete(phone_hash_key)
            r.delete(f"code_attempts:{phone}")

            token = await generate_user_token(phone, vault_url)

            # Clean up temporary vault_url storage
            r.delete(vault_url_key)

            return jsonify({
                "message": "Authentication successful",
                "access_token": str(token)
            }), 200
            
        except SessionPasswordNeededError:
            # Don't delete keys here - we need them for 2FA
            return jsonify({
                "error": "two_factor_required",
                "message": "Two-step verification is enabled. Please provide your password."
            }), 403

    except PhoneCodeInvalidError:
        return jsonify({"error": "Invalid verification code"}), 400
    except PhoneCodeExpiredError:
        r.delete(f"phone_hash:{phone}")
        return jsonify({"error": "Verification code expired"}), 400
    except ValidationError as e:
        return jsonify({"error": "Invalid request data", "details": e.errors()}), 400
    except Exception as e:
        print(f"Error in verify_token: {str(e)}")
        return jsonify({"error": "Authentication failed"}), 500

@auth_bp.route('/two_step_verification', methods=['POST'])
async def two_step_verification():
    try:
        req = await request.get_json()
        validate_password = ValidatePassword(**req)
        phone = validate_password.phone

        if not client.is_connected():
            await client.connect()

        try:
            await client.sign_in(password=validate_password.password)

            vault_url_key = f"vault_url:{phone}"
            vault_url = r.get(vault_url_key)

            if isinstance(vault_url, bytes):
                vault_url = vault_url.decode('utf-8')

            token = await generate_user_token(phone, vault_url)

            r.delete(vault_url_key)
            r.delete(f"phone_hash:{phone}")
            r.delete(f"code_attempts:{phone}")

            response = make_response(jsonify({
                "message": "Two-step verification successful"
            }), 200)

            response.set_cookie(
                "access_token", str(token),
                httponly=True,  
                secure=True,   
                samesite="Strict"    
            )

            return response

        except Exception as auth_error:
            print(f"2FA authentication failed: {str(auth_error)}")
            return jsonify({"error": "Invalid password"}), 401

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

        # Only logout if user is actually authorized
        try:
            if await client.is_user_authorized():
                await client.log_out()
        except Exception as logout_error:
            print(f"Telegram logout error (continuing anyway): {str(logout_error)}")

        # Always blacklist the JWT token regardless of Telegram logout success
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
        print(f"Generating token for phone: {phone}, vault_url: {vault_url}")
        
        # Try to find existing user (assuming this returns tuple/list)
        user = find_user_phone(phone)
        print(f"Found existing user: {user}")
        
        if not user:
            print("Creating new user...")
            # Create new user (assuming this is sync function)
            user = create_user(phone, vault_url)
            print(f"Created user: {user}")
        
        # Handle both tuple/list and dict return types
        if isinstance(user, dict):
            user_id = user.get("user_id") or user.get("id")
            phone_number = user.get("phone")
        else:
            # Assuming tuple/list format: (id, user_id, phone, ...)
            if len(user) < 3:
                raise ValueError(f"Invalid user data format: {user}")
            user_id = user[1]  # or user[0] depending on your schema
            phone_number = user[2]
        
        if not user_id or not phone_number:
            raise ValueError(f"Missing required user data: user_id={user_id}, phone={phone_number}")
        
        print(f"Generating JWT for user_id: {user_id}, phone: {phone_number}")
        return gen_jwt(user_id=user_id, phone=phone_number)
        
    except Exception as e:
        print(f"Error generating user token: {str(e)}")
        print(f"User data: {user if 'user' in locals() else 'Not defined'}")
        raise

# JWT Middleware for protected routes
async def jwt_required():
    """Extract and validate JWT token from Authorization header"""
    auth_header = request.headers.get('Authorization')
    
    if not auth_header:
        return jsonify({"error": "Missing or invalid Authorization header"}), 401
    
    try:
        if not auth_header.startswith('Bearer '):
            return jsonify({"error": "Invalid Authorization header format"}), 401
            
        token = auth_header.split(' ')[1]
        
        # Check if token is blacklisted
        if r.exists(f"blacklist:{token}"):
            return jsonify({"error": "Token has been invalidated"}), 401
        
        # Verify JWT token
        from utils.jwt import jwt_decode
        payload = jwt_decode(token)
        
        # Store in g for use in routes
        g.token = token
        g.jwt_payload = payload
        g.user_id = payload.get('user_id')
        g.phone = payload.get('phone')
        
    except Exception as e:
        return jsonify({"error": "Invalid or expired token"}), 401

@auth_bp.before_request
async def apply_jwt_middleware():
    """Apply JWT middleware to protected routes"""
    protected_endpoints = ['auth.logout']
    
    if request.endpoint in protected_endpoints:
        result = await jwt_required()
        if result:
            return result