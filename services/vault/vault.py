from quart import Blueprint, request, jsonify, g
from database.fn import d_create_vault, activate_vault, fetch_vaults, d_remove_vault, get_active_vault
import json

# d_create_vault, activate_vault, fetch_vaults, d_remove_vault

vault_bp = Blueprint("vault", __name__, url_prefix="/vault")

@vault_bp.route("", methods=['POST'])
async def create_vault():
    vault_url = request.args.get('vaultUrl')
    user_id = g.user['user_id']
    try:
        encoded_vault_url = bytes(vault_url, "utf-8")
        store = await d_create_vault(user_id, encoded_vault_url)
        if store is None:
            return jsonify({"error": "error uploading to database"})
        
        return jsonify({"message": "successfully added channel to vault"})
        
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    
@vault_bp.route("/activate", methods=['POST'])
async def activate():
    user_id = g.user['user_id']
    data = await request.get_json()
    vault_url = data.get('vaultUrl')

    try:
        active = activate_vault(user_id, vault_url)
        if active is None:
            return jsonify({"error": "error uploading to database"})
        
        return jsonify({"message": "successfully activated the vault"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    
@vault_bp.route("/active", methods=['GET'])
async def active():
    user_id = g.user['user_id']
    try:
        vault = get_active_vault(user_id)
        
        return jsonify({"message": "successfully fetched active vault", "data": vault})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

    
@vault_bp.route("", methods=['GET'])
async def get_vault():
    user_id = g.user['user_id']
    try:
        vaults = fetch_vaults(user_id)
        return jsonify({"message": "successfully fetched vaults", "data": vaults})
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    
@vault_bp.route("", methods=['DELETE'])
async def remove_vault():
    user_id = g.user['user_id']
    data = await request.get_json()
    vault = data.get('vaultUrl')
    vault_url = vault["vault_url"]
    try:
        return jsonify({"message": "successfully fetched vaults", "data": d_remove_vault(user_id,vault_url)})
    except Exception as e:
        return jsonify({"error": str(e)}), 500