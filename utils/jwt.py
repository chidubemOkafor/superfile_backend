import os
from dotenv import load_dotenv
import jwt
import datetime

load_dotenv()
secret = os.getenv('SECRET_KEY')

def gen_jwt(user_id, phone): 
    payload = {
        "user_id": user_id,
        "phone": phone,
        "exp": datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=48)
    }

    token = jwt.encode(payload, secret, algorithm="HS256")
    return token