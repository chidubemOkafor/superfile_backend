from database.fn import get_active_vault
from tg.telegram_connect import client

async def get_channel_entity(user_id: str):
    """
    Fetch the active channel entity for a given user.
    Returns None if no active vault is set or fetching fails.
    """
    try:
        if not client.is_connected():
            await client.connect()
            
        from database.fn import fetch_vault_entity
        entity = fetch_vault_entity(user_id)
        print(f"[User {user_id}] Fetched channel entity: {entity.channel_id}")

        return entity
    except Exception as e:
        print(f"[User {user_id}] Error fetching channel entity: {e}")
        return None
    
async def create_channel_entity(vault_url, user_id):
    print(f"active_vault: {vault_url}")
    try:
        await client.connect()
        entity = await client.get_entity(vault_url)
        print(f"[User {user_id}] Fetched channel entity: {entity.id}")
        return entity
        
    except Exception as e:
        print(f"[User {user_id}] Error fetching channel entity: {e}")
        return None

    
    
