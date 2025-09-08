from quart import Blueprint, request, jsonify, g, Response
from utils.size_to_byte import size_to_byte
from utils.encrypt_chunk import Encode
from datetime import datetime, timezone
from cache.redis_tp import r
from tg.telg import upload_file, download_chunk, delete_chunks
from database.fn import create_file, find_files, find_file_by_id, delete_metadata_by_id
from services.vault.channel_service import get_channel_entity
import json
import math
import base64

file_bp = Blueprint("file", __name__, url_prefix="/file")
metadata = {}
metadata["chunks"] = []

@file_bp.route("/file_exists", methods=['GET'])
async def check_file_exists():
    file_id = request.args.get('fileId')
    try:
        isFile = find_file_by_id(file_id)
        if isFile is None:
            return jsonify({"isFound": False})
        return jsonify({"isFound": True})
    except Exception as e:
        return jsonify(f"errors: {str(e)}"), 500


@file_bp.route("/upload", methods=['POST'])
async def process_file():
    """this handles file upload"""
    try:
        user_id = g.user['user_id']
        
        forms = await request.form
        files = await request.files 

        chunk = files.get("chunk")
        fileId = forms.get("fileId")
        unique_chunk_id = forms.get("unique_chunk_id")
        index = int(forms.get("chunkIndex"))
        chunk_size = int(forms.get("chunkSize"))
        file_size = int(forms.get("fileSize"))
        split_size = int(forms.get("splitSize"))
        chunk_amount = index + 1
        file_name = forms.get("fileName")

        metadata["file_id"] = fileId
        metadata["file_name"] = file_name
        metadata["file_size"] = file_size
        metadata["split_size"] = split_size
        metadata["status"] = "pending"
        metadata["encryption"] = "AES-GCM"
        metadata["n_of_chunks"] = chunk_amount

        encoding = Encode(user_id, fileId)
        nonce, encrypted = encoding.encrypt(chunk.read())

        print(f"fileId: {fileId}")
        uploaded = await upload_file(chunk=encrypted,file_id=fileId,filename=file_name,index=index,user_id=user_id)

        metadata["chunks"].append({"index": index, "nonce": base64.b64encode(nonce).decode(), "size": chunk_size, "telegram_file_id": uploaded.id, "created_at": datetime.now(timezone.utc).isoformat(), "chunk_uuid": unique_chunk_id})
        r.set(f"{user_id}:{fileId}", json.dumps(metadata))

        ideal_chunk_amount = math.ceil(file_size / size_to_byte())
        if chunk_amount == ideal_chunk_amount:
            data = r.get(f"{user_id}:{fileId}")
            key = r.get(f"key:{user_id}:{fileId}")

            if not data:
                raise Exception("File metadata not found in Redis")
            if not key:
                raise Exception("File key not found in Redis")
            
            metadata_dict = json.loads(data)
            metadata_dict["status"] = 'finished'

            print(f"chunk: {metadata_dict}")
            create_file(file_id=fileId, metadata=json.dumps(metadata_dict), user_id=user_id, key=key)
            r.delete(f"key:{user_id}:{fileId}")
            r.delete(f"{user_id}:{fileId}")
           

            return jsonify({"status": "ok", "message": "success"}), 200
                                    
        return jsonify({"status": "ok", "chunk_idex": index})
    
    except RuntimeError as re:
        print("Uploading failed:", re)
        return jsonify({"Uploading failed": str(re)}), 500
    except Exception as e:
        return jsonify({"errors": str(e)}), 500
    
@file_bp.route("/files", methods=['GET'])
async def files():
    user_id = g.user['user_id']
    try:
        files = find_files(user_id=user_id)
        print(f"files: {files}")
        return jsonify({"status": "ok", "files": files}), 200
    except Exception as e:
        return jsonify({"errors": str(e)}), 500
    
@file_bp.route("/download", methods=['GET'])
async def download():
    file_id = request.args.get("fileId")
    if not file_id:
        return jsonify({"error": "Missing fileId"}), 400
    
    user_id = g.user['user_id']
    
    try:
        file = find_file_by_id(file_id=file_id)
        if file["status"] != 'FINISHED':
            return jsonify({"message": "you can only download finished file"}), 400
        
        key = file["key"]
        chunks = file["metadata"]["chunks"]
        file_name = file["metadata"]["file_name"]

        async def file_generator():
            for chunk in chunks:
                chunk_bytes = await download_chunk(chunk["telegram_file_id"], key, chunk["nonce"], user_id)

                if chunk_bytes:
                    yield chunk_bytes

        headers = {
            "Content-Disposition": f"attachment; filename={file_name}"
        }

        return Response(file_generator(), headers=headers, mimetype="application/octet-stream")

    except FileNotFoundError as fe:
        print("File not Found:", fe)
        return jsonify({"File not Found": str(fe)}), 500
    except RuntimeError as re:
        print("Downloading failed:", re)
        return jsonify({"Downloading failed": str(re)}), 500
    except Exception as e:
        return jsonify({"errors": str(e)}), 500
    
@file_bp.route("/delete", methods=['DELETE'])
async def delete():
    file_id = request.args.get("fileId")
    if not file_id:
        return jsonify({"error": "Missing fileId"}), 400
        
    user_id = g.user['user_id']

    try:
        entity = await get_channel_entity(user_id)
        if not entity:
            return jsonify({"message": "No active vault or failed to fetch channel entity"}), 400
        
        file = find_file_by_id(file_id)  
        if not file:
            return jsonify({"error": "file not found"}), 404

        chunks = file.get("metadata", {}).get("chunks", [])
        message_ids = [int(chunk["telegram_file_id"]) for chunk in chunks]

        deleted = delete_metadata_by_id(file_id)
        if not deleted:
            return jsonify({"error": "file not found"}), 404
        
        deleted_chunks = await delete_chunks(message_ids, user_id)

        if deleted_chunks:
            return jsonify({"message": "file has been deleted successfully"}), 200
    except ValueError as ve:
        print("Invalid input:", ve)
        return jsonify({"Invalid input": str(ve)}), 500
    except RuntimeError as re:
        print("Deletion failed:", re)
        return jsonify({"Deletion failed": str(re)}), 500
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    
@file_bp.route("/chunk_size", methods=['GET'])
async def get_chunk_size():
    try:
        return jsonify({"chunk_size": size_to_byte()})
    except Exception as e:
        return jsonify({"error": str(e)}), 500
