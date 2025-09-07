from quart import Blueprint, request, jsonify, g
from database.fn import d_create_vault, activate_vault, fetch_vaults, d_remove_vault

# d_create_vault, activate_vault, fetch_vaults, d_remove_vault

vault_bp = Blueprint("vault", __name__, url_prefix="/vault")

@vault_bp.route("/vault", methods=['POST'])
async def create_vault():
    vault_url = request.args.get('vaultUrl')
    user_id = g.user['user_id']
    try:
        store = d_create_vault(user_id, vault_url)
        if store is None:
            return jsonify({"error": "error uploading to database"})
        
        return jsonify({"message": "successfully added channel to vault"})
        
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    
@vault_bp.route("/activate_vault", methods=['POST'])
async def activate():
    vault_url = request.args.get('vaultUrl')
    user_id = g.user['user_id']
    try:
        active = activate_vault(user_id, vault_url)
        if active is None:
            return jsonify({"error": "error uploading to database"})
        
        return jsonify({"message": "successfully activated the vault"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    
@vault_bp.route("/vault", methods=['GET'])
async def get_vault():
    user_id = g.user['user_id']
    try:
        return jsonify({"message": "successfully fetched vaults", "data": fetch_vaults(user_id)})
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    
@vault_bp.route("/vault", methods=['DELETE'])
async def remove_vault():
    user_id = g.user['user_id']
    vault_url = request.args.get('vaultUrl')
    try:
        return jsonify({"message": "successfully fetched vaults", "data": d_remove_vault(user_id,vault_url)})
    except Exception as e:
        return jsonify({"error": str(e)}), 500