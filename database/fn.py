from .database import cursor, connection
import uuid
import json
import sqlite3

def create_user(phone: str, vault_url: str):
    try:
        if not phone:
            raise Exception("phone is required")
        
        if not vault_url:
            raise Exception('vault url is required')

        user = find_user_phone(phone)
        if user:
            return user
        
        print(2)
        
        user_id = str(uuid.uuid4())
        
        d_create_vault(user_id,vault_url)
        print(3)
        
        cursor.execute('INSERT INTO User (phone, user_id, active_vault_url) values (?, ?, ?)', (phone, user_id, vault_url))
        connection.commit()
        print(4)
        cursor.execute("SELECT * FROM User WHERE phone = ?", (phone,))
        print("successfully created user")
        return cursor.fetchone()

    except Exception as e:
        connection.rollback()
        raise e

def find_user_phone(phone):
    cursor.execute("SELECT * FROM User WHERE phone = ?", (phone,))
    user = cursor.fetchone()
    return user

def create_file(metadata, user_id, file_id, key):
    """Create a file record in the database"""

    if not metadata:
        raise Exception("metadata is required")
    
    if not file_id:
        raise Exception("file_id is required")
    
    try:
        active_vault = get_active_vault(user_id)

        vault = check_vault_exists(active_vault, by="url")
        if vault is None:
            raise Exception("Vault does not exist")
               
        cursor.execute("""
            INSERT INTO File (file_id, key, metadata, vault_id, status) 
            VALUES (?, ?, ?, ?, ?)
        """, (file_id, key, metadata, vault[1], "FINISHED"))
        
        connection.commit()
        print(f"File {file_id} created successfully")
        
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
    active_vault = get_active_vault(user_id)
    vault_url: str = active_vault[1]
    vault = check_vault_exists(vault_url, by="url")
    vault_id = vault[1]

    cursor.execute("SELECT * FROM File WHERE vault_id = ?", (vault_id,))
    rows = cursor.fetchall()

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

def d_create_vault(user_id: str, vault_url: str) -> str:
    """
    Create a new vault for a given user.
    Raises an exception if the vault already exists or user is invalid.
    Returns the vault_id of the newly created vault.
    """
    check_user_by_id(user_id)
    try:
        if check_vault_exists(vault_url, by="url"):
            raise Exception(f"Vault with url '{vault_url}' already exists")
        
        vault_id = str(uuid.uuid4())
        
        cursor.execute("""
            INSERT INTO Vault (vault_id, user_id, vault_url) 
            VALUES (?, ?, ?)
        """, (vault_id, user_id, vault_url))
        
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
        raise e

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
            "UPDATE User SET active_vault = ? WHERE user_id = ?",
            (vault_url, user_id)
        )
        connection.commit()
        print("vault has been activated successfully")
        return vault_url
    except Exception as e:
        connection.rollback()
        raise e

def fetch_vaults(user_id: str) -> list[dict]:
    check_user_by_id(user_id)

    cursor.execute("SELECT vault_id, vault_url FROM Vault WHERE user_id = ?", (user_id,))
    rows = cursor.fetchall()

    vaults = [{"vault_id": row[0], "vault_url": row[1]} for row in rows]
    return vaults
    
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
        
        check_user_by_id(user_id) 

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
    active_vault = row[2]   
    return active_vault

def check_user_by_id(user_id: str):
    cursor.execute("SELECT 1 FROM User WHERE user_id = ?", (user_id,))
    row = cursor.fetchone()
    if not row:
        raise Exception(f"User with user_id '{user_id}' does not exist. Create user first.")
    return row

def check_vault_exists(value: str, by: str = "id"):
    """
    Check if a vault exists in the Vault table by either vault_id or vault_url.
    by: "id" or "url"
    """
    if by == "id":
        cursor.execute("SELECT 1 FROM Vault WHERE vault_id = ?", (value,))
    elif by == "url":
        cursor.execute("SELECT 1 FROM Vault WHERE vault_url = ?", (value,))
    else:
        raise ValueError("Invalid 'by' parameter. Use 'id' or 'url'.")

    return cursor.fetchone() is not None