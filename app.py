from quart_cors import cors
from quart import Quart
from tg.telegram_connect import client
from services.auth.auth import auth_bp
from services.process_file.process import file_bp
from services.vault.vault import vault_bp
from middleware.decode_jwt import decode_jwt_middleware

app = Quart(__name__)
app = cors(
    app,
    allow_origin="http://localhost:5173",
    allow_headers=["Authorization", "Content-Type"],
    allow_methods=["GET", "POST", "OPTIONS","DELETE"]
)

@app.after_serving
async def shutdown():
    await client.disconnect()

app.register_blueprint(auth_bp)
app.register_blueprint(file_bp)
app.register_blueprint(vault_bp)
app.before_request(decode_jwt_middleware)

@app.route("/")
async def home():
    return "Hello, world!"    

if __name__ == "__main__":
    app.run(debug=True)