from .telegram_connect import client
from utils.encrypt_chunk import decrypt
from typing import List, Union
from services.vault.channel_service import get_channel_entity
import io

async def upload_file(chunk: bytes, file_id, index, filename, user_id):
    """Sends encrypted chunk bytes to a Telegram channel"""
    try:
        print(1)
        entity = await get_channel_entity(user_id)
        print(f"entity: {entity}")
        if not entity:
            raise RuntimeError(f"No active vault set for user {user_id}")
        
        chunk_file = io.BytesIO(chunk)
        chunk_file.name = f"{file_id}_chunk{index}.bin"

        caption = f"{file_id}:{index}"

        result = await client.send_file(
            entity=entity,
            file=chunk_file,
            caption=caption,
            force_document=True
        )
        
        print(f"Successfully uploaded chunk {index} for file {file_id}")
        return result
        
    except Exception as e:
        raise RuntimeError(f"Failed to delete chunks for {filename}: {e}")

async def download_chunk(message_id, key, nonce, user_id):
    """Download a chunk from Telegram by message_id"""
    try:
        entity = await get_channel_entity(user_id)
        if not entity:
            raise RuntimeError(f"No active vault set for user {user_id}")
        
        message = await client.get_messages(entity, ids=message_id)

        if message and message.media:
            chunk = await message.download_media(bytes)
            new_chunk = decrypt(key, nonce, chunk)
            return new_chunk
        else:
            print("No media found in this message")
            raise FileNotFoundError("Failed to locate file")
        
    except Exception as e:
        raise RuntimeError(f"Failed to download chunks {message_id}: {e}")

async def delete_chunks(message_ids: Union[List[int], int], user_id):
    """Delete one or more Telegram messages by their message_id(s) using Telethon."""

    entity = await get_channel_entity(user_id)

    if not entity:
        raise RuntimeError(f"No active vault set for user {user_id}")

    if not message_ids:
        raise ValueError("No message IDs provided to delete")

    try:
        result = await client.delete_messages(entity, message_ids)
        return result
    except Exception as e:
        raise RuntimeError(f"Failed to delete chunks {message_ids}: {e}")

    