from database.fn import get_active_vault
from tg.telegram_connect import client

async def get_channel_entity(user_id: str):
    """
    Fetch the active channel entity for a given user.
    Returns None if no active vault is set or fetching fails.
    """
    active_vault = get_active_vault(user_id)
    if not active_vault:
        print(f"[User {user_id}] No active vault set")
        return None
    print(f"active_vault: {active_vault}")
    try:
        await client.connect()
        entity = await client.get_entity(active_vault)
        print(f"[User {user_id}] Fetched channel entity: {entity.id}")
        return entity
    except Exception as e:
        print(f"[User {user_id}] Error fetching channel entity: {e}")
        return None
    
async def create_channel_entity(user_id):
    active_vault = get_active_vault(user_id)
    if not active_vault:
        print(f"[User {user_id}] No active vault set")
        return None
    print(f"active_vault: {active_vault}")
    try:
        await client.connect()
        entity = await client.get_entity(active_vault)
        print(f"[User {user_id}] Fetched channel entity: {entity.id}")
        # we store the entity into the database
        
       
    except Exception as e:
        print(f"[User {user_id}] Error fetching channel entity: {e}")
        return None

    
    
