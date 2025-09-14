from telethon import TelegramClient
from telethon.sessions import StringSession
import os
from dotenv import load_dotenv
from database.fn import find_user_phone, save_session, load_session

load_dotenv()

api_id = int(os.getenv("API_ID"))
api_hash = os.getenv("API_HASH")

async def client(phone: str):
    user = find_user_phone(phone)
    if user is None:
        raise Exception("user does not exist in the database")
    
    session = load_session(user_id=user["user_id"])
    
    if session is None:
        cl = TelegramClient(StringSession(), api_id, api_hash)
        await cl.start(phone=phone)
    else:
        cl = TelegramClient(StringSession(session), api_id, api_hash)
        await cl.start(phone=phone)

    session = cl.session.save()
    save_session(user["user_id"], session)
    
    return cl


    