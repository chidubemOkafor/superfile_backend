from dotenv import load_dotenv
import os
import re

load_dotenv()

units = {
    "b": 1,
    "kb": 1024,
    "mb": 1024**2,
    "gb": 1024**3,
    "tb": 1024**4,
}

def size_to_byte():
    chunk_size = str(os.getenv('CHUNK_SIZE', '12mb'))
    match = re.match(r"(\d+)([a-zA-Z]+)", chunk_size)
    if not match:
        raise ValueError("Invalid string type") 
    
    value = int(match.group(1))
    unit = match.group(2).lower()
    
    if not units[unit]: raise ValueError("Invalid size string")
    return value * units[unit]

print(size_to_byte())