from .database import cursor, connection
from telethon.tl.types import InputPeerChannel
import uuid
import json
import sqlite3

async def create_user(phone: str, vault_url: str):
    try:
        if not phone:
            raise Exception("phone is required")
        
        if not vault_url:
            raise Exception('vault url is required')

        user = find_user_phone(phone)
        if user:
            return user
        
        user_id = str(uuid.uuid4())
        cursor.execute('INSERT INTO User (phone, user_id, active_vault_url) values (?, ?, ?)', (phone, user_id, vault_url))
        connection.commit()

        active_vault_url = await d_create_vault(user_id,vault_url)

        if active_vault_url == None:
            print("active vault failed to set")

        print(f"active_vault_url: {active_vault_url}")

        cursor.execute("SELECT * FROM User WHERE phone = ?", (phone,))
        print("successfully created user")
        user = cursor.fetchone()
        return parse_user(user)

    except Exception as e:
        connection.rollback()
        raise e

def find_user_phone(user_id):
    cursor.execute("SELECT * FROM User WHERE user_id = ?", (user_id,))
    user = cursor.fetchone()
    if user == None:
        return user
    return  parse_user(user)

def load_session(user_id):
    conn = sqlite3.connect("sessions.db")
    cursor = conn.cursor()
    cursor.execute("SELECT session FROM User WHERE user_id = ?", (user_id,))
    row = cursor.fetchone()
    return row[0] if row else None

def save_session(user_id, session_string):
    cursor.execute("UPDATE User SET session = ? WHERE user_id = ?", (session_string, user_id))
    connection.commit()

def create_file(metadata, user_id, file_id, key):
    """Create a file record in the database"""

    if not metadata:
        raise Exception("metadata is required")
    
    if not file_id:
        raise Exception("file_id is required")
    
    try:
        active_vault = get_active_vault(user_id)
        encode_vault = bytes(active_vault, "utf-8")
        vault = check_vault_exists(encode_vault, by="url")
        print(f"vault: {vault}")
        if vault == None:
            raise Exception("Vault does not exist")   
        cursor.execute("""
            INSERT INTO File (file_id, key, metadata, vault_id, status) 
            VALUES (?, ?, ?, ?, ?)
        """, (file_id, key, metadata, vault[1], "FINISHED"))
        connection.commit()
    except sqlite3.IntegrityError as e:
        connection.rollback()
        if "UNIQUE constraint failed" in str(e):
            raise Exception(f"File with file_id '{file_id}' already exists")
        else:
            raise Exception(f"Database integrity error: {e}")
    except Exception as e:
        connection.rollback()
        raise e
    
def update_file(file_id, metadata):
    if not file_id:
        raise Exception("file_id is required")

    json_metadata = json.dumps(metadata)

    cursor.execute("""
        UPDATE File 
        SET metadata = ? 
        WHERE file_id = ?
    """, (json_metadata, file_id))

    connection.commit()
    return True

def find_files(user_id: str):
    print(1)
    vault_url: str = get_active_vault(user_id)
    print(2)
    encoded_vault_url = bytes(vault_url, "utf-8")
    vault = check_vault_exists(encoded_vault_url, by="url")
    print(f"vault: {vault}")
    print(3) 
    vault_id = vault[1]
    print(f"vault_id: {vault[1]}")
    cursor.execute("SELECT * FROM File WHERE vault_id = ?", (vault_id,))
    print(4) 
    rows = cursor.fetchall()

    print(f"vault: {type(vault)}")

    files = []
    for row in rows:
        file_dict = {
            "id": row[0],
            "file_id": row[1],
            "metadata": json.loads(row[3]),
            "user_id": row[4],
            "status": row[5],
        }
        files.append(file_dict)

    return files

def find_file_by_id(file_id):
    cursor.execute("SELECT * FROM File WHERE file_id = ?", (file_id,))
    file = cursor.fetchone()
    
    if not file: 
        return None

    file_dict = {
        "id": file[0],
        "file_id": file[1],
        "key": file[2],
        "metadata": json.loads(file[3]),
        "user_id": file[4],
        "status": file[5]
    }
    return file_dict

def delete_metadata_by_id(file_id):
    cursor.execute("SELECT * FROM File WHERE file_id = ?", (file_id,))
    file = cursor.fetchone()
    if not file:
        return None

    cursor.execute("DELETE FROM File WHERE file_id = ?", (file_id,))
    connection.commit()

    return file

async def d_create_vault(user_id: str, vault_url: str) -> str:
    """
    Create a new vault for a given user.
    Raises an exception if the vault already exists or user is invalid.
    Returns the vault_id of the newly created vault.
    """
    from services.vault.channel_service import create_channel_entity 

    user = check_user_by_id(user_id)
    if user is None:
        raise Exception("This user does not exist")

    try:
        if check_vault_exists(vault_url, by="url"):
            raise Exception(f"Vault with url '{vault_url}' already exists")
        
        vault_id = str(uuid.uuid4())
        decoded_vault_url = vault_url.decode("utf-8")
        entity = await create_channel_entity(decoded_vault_url, user_id)

        channel_id = entity.id
        access_hash = entity.access_hash
        title = entity.title

        cursor.execute("""
            INSERT INTO Vault (vault_id, user_id, vault_url, channel_id, access_hash, title) 
            VALUES (?, ?, ?, ?, ?, ?)
        """, (vault_id, user_id, vault_url, channel_id, access_hash, title))
        
        connection.commit()
        print(f"Vault with id: {vault_id} created successfully")

        return vault_id

    except sqlite3.IntegrityError as e:
        connection.rollback()
        if "UNIQUE constraint failed" in str(e):
            raise Exception(f"Vault with url '{vault_url}' already exists")
        else:
            raise Exception(f"Database integrity error: {e}")
    except Exception as e:
        connection.rollback()
        raise

def activate_vault(user_id: str, vault_url: str) -> str:
    try:
        if not user_id:
            raise Exception("metadata is required")
        
        if not vault_url:
            raise Exception("file_id is required")

        active_vault = get_active_vault(user_id)  
                
        if active_vault == vault_url:
            return active_vault 
        
        vaults = fetch_vaults(user_id)
        
        if not any(v["vault_url"] == vault_url for v in vaults):
            raise Exception("You don not have this vault")
        
        cursor.execute(
            "UPDATE User SET active_vault_url = ? WHERE user_id = ?",
            (vault_url, user_id)
        )
        connection.commit()
        print("vault has been activated successfully")
        return vault_url
    except Exception as e:
        connection.rollback()
        raise e
    
def fetch_vaults(user_id: str) -> list[dict]:
    user = check_user_by_id(user_id)
    if user == None:
        raise Exception("This user does not exists")

    cursor.execute("SELECT vault_id, vault_url, title FROM Vault WHERE user_id = ?", (user_id,))
    rows = cursor.fetchall()

    print(f"rows: {rows}")

    vaults = []
    for row in rows:
        vaults.append({
            "vault_id": row[0],
            "vault_url": row[1],
            "title": row[2]
        })
    
    return parse_bytes_fields(vaults, ["vault_url"])

def fetch_vault_entity(user_id: str):
    active_vault_url = get_active_vault(user_id)

    cursor.execute("SELECT channel_id, access_hash FROM Vault WHERE TRIM(vault_url) = ?",(active_vault_url,))
    vault = cursor.fetchone() 

    if not vault:
        raise Exception("this vault does not exist")
    
    channel_id = int(vault[0])
    access_hash = int(vault[1])
    
    return InputPeerChannel(channel_id=channel_id, access_hash=access_hash)
    

def d_remove_vault(user_id: str, vault_url: str):
    """
    Remove a vault belonging to a user.
    Raises if the vault does not exist or is active.
    """
    try:
        if not user_id:
            raise Exception("user_id is required")
        
        if not vault_url:
            raise Exception("vault_url is required")
        
        user = check_user_by_id(user_id) 
        if user == None:
            raise Exception("This user does not exists")

        active_vault = get_active_vault(user_id)
        if vault_url == active_vault:
            raise Exception("You cannot delete an active vault")
        
        vault = check_vault_exists(vault_url, by="url")

        if vault == None:
            raise Exception("This vault does not exist in your list")

        try:
            cursor.execute("DELETE FROM Vault WHERE user_id = ? AND vault_url = ?", (user_id, vault_url))
            connection.commit()
        except sqlite3.Error as e:
            connection.rollback()
            raise Exception(f"Failed to delete vault: {e}")

        updated_vaults = fetch_vaults(user_id)
        return {
            "updated_vaults": updated_vaults,
            "active_vault": active_vault
        }
    
    except Exception as e:
        connection.rollback()
        raise e

def get_active_vault(user_id: str):
    row = check_user_by_id(user_id)  
    if row is None:
        raise Exception("This user does not exist")

    active_vault = row[2]
    if isinstance(active_vault, bytes):
        active_vault = active_vault.decode("utf-8")

    return active_vault

def check_user_by_id(user_id: str):
    cursor.execute("SELECT * FROM User WHERE user_id = ?", (user_id,))
    row = cursor.fetchone()
    if not row:
        return None
    return row

def check_vault_exists(value: str, by: str = "id"):
    """
    Return the vault row if it exists, otherwise None.
    """
    if by == "id":
        cursor.execute("SELECT * FROM Vault WHERE vault_id = ?", (value,))
    elif by == "url":
        cursor.execute("SELECT * FROM Vault WHERE vault_url = ?", (value,))
    else:
        raise ValueError("Invalid 'by' parameter. Use 'id' or 'url'.")

    row = cursor.fetchone()
    return row

def parse_user(user):
    user_dict = {
        "id": user[0],
        "user_id": user[1],
        "active_vault_url": user[2],
        "phone": user[3]
    }
    return user_dict

def parse_bytes_fields(data, fields):
    """
    Converts bytes fields in a list of dicts to strings.
    
    Args:
        data: list of dicts (from DB)
        fields: list of field names to decode
    """
    for item in data:
        for field in fields:
            if field in item and isinstance(item[field], bytes):
                item[field] = item[field].decode('utf-8')
    return data
