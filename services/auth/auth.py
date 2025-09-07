import datetime
from pydantic import ValidationError
from quart import Blueprint, request, jsonify, g
from validations.valid import ValidatePhone, ValidateToken, ValidatePassword
from telethon.errors import SessionPasswordNeededError
from utils.jwt import gen_jwt
from quart_cors import cors
from database.fn import create_user, find_user_phone
from cache.redis_tp import r
from tg.telegram_connect import client

# create_user, 

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")

@auth_bp.route('/validatenumber', methods=['POST'])
async def authorize():
    try:
        data = await request.get_json()
        validated_number = ValidatePhone(**data)

        if not client.is_connected():
            await client.connect()

        if not await client.is_user_authorized():
            sent = await client.send_code_request(validated_number.phone)
            r.delete(validated_number.phone)
            r.set(validated_number.phone, sent.phone_code_hash)
            return jsonify({"message": "token has been sent to the user"})
        else:
            return jsonify({"message": "user is already logged in"})

    except ValidationError as e:
        return jsonify({"errors": e.errors()}), 400
    except Exception as e:
        return jsonify({"error": str(e)}), 500

    
@auth_bp.route('/logout', methods=['POST'])
async def logout():
    try:
        if await client.is_user_authorized():
            await client.log_out()

            # Blacklist JWT
            token = g.token
            expiry = g.jwt_payload["exp"]
            ttl = expiry - int(datetime.now(datetime.timezone.utc).timestamp())
            r.setex(f"blacklist:{token}", ttl, "1")

            if not await client.is_user_authorized():
                return jsonify({"message": "you have successfully logged out"}), 200
            else:
                return jsonify({"error": "logout failed"}), 500
        else:
            return jsonify({"message": "you need to login to logout"}), 400

    except Exception as e:
        return jsonify({"error": str(e)}), 500

@auth_bp.route('/token', methods=['POST'])
async def token():
    try:
        req = await request.get_json()

        if not client.is_connected():
            await client.connect()

        validated_token = ValidateToken(**req)

        phone_hash = r.get(validated_token.phone)
        if not phone_hash:
            raise Exception("phone hash cannot be empty")

        await client.sign_in(
            phone=validated_token.phone, 
            code=validated_token.code, 
            phone_code_hash=phone_hash
        )

        token = gen_tk(validated_token.phone, validated_token.vault_url)

        return jsonify({"message": "token verified successfully", "access_token": str(token)}), 200

    except SessionPasswordNeededError:
        return jsonify({"errors": "Two-step verification enabled. Provide password."}), 403
    except ValidationError as e:
        return jsonify({"errors": e.errors()}), 400
    except Exception as e:
        return jsonify({"errors": str(e)}), 500
    
@auth_bp.route('/two_steps_verification', methods=['POST'])
async def two_steps_verification():
    """this handles two steps verification if it is enabled"""
    try:
        req = await request.get_json()

        if not client.is_connected():
            await client.connect()
        
        validate_password = ValidatePassword(**req)

        await client.sign_in(password=validate_password.password)
        user = find_user_phone(validate_password.phone)
        print(f"user: {user}")
        token = gen_jwt(user_id=user[1],phone=user[2])

        return jsonify({"message": "successfully signed in", "access_token": str(token)})
    except ValidationError as e:
        return jsonify({"errors": e.errors()}), 400
    except Exception as e:
        return jsonify({"errors": str(e)}), 500
    
def gen_tk(phone, vault_url):
    print(1)
    user = create_user(phone, vault_url)
    
    return gen_jwt(user_id=user[1], phone=user[2])
