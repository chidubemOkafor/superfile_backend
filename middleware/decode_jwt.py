from quart import request, jsonify, g
from dotenv import load_dotenv
import jwt, os
from cache.redis_tp import r 

load_dotenv()
secret = str(os.getenv('SECRET_KEY'))

async def decode_jwt_middleware():
    public_routes = [
        "/",
        "/auth/validatenumber", 
        "/auth/two_steps_verification",
        "/auth/logout",
        "/auth/token",
        "/file/chunk_size",
        "/file/file_exists"
    ]
    
    if request.method == "OPTIONS":
        return
    
    if request.path in public_routes:
        return

    auth_header = request.headers.get("Authorization")
    if not auth_header or not auth_header.startswith("Bearer "):
        return jsonify({"error": "Missing or invalid Authorization header"}), 401

    token = auth_header.split(" ")[1]

    try:
        payload = jwt.decode(token, secret, algorithms=["HS256"])
    except jwt.ExpiredSignatureError:
        return jsonify({"error": "Token expired"}), 401
    except jwt.InvalidTokenError:
        return jsonify({"error": "Invalid token"}), 401

    if r.get(f"blacklist:{token}"):
        return jsonify({"error": "Token has been revoked"}), 401

    g.user = payload
    g.token = token
    g.jwt_payload = payload
