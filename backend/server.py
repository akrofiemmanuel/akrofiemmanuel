from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import motor.motor_asyncio
import os
import uuid
import json
from datetime import datetime
from typing import Dict, List, Optional
from pydantic import BaseModel
import asyncio

# Database setup
MONGO_URL = os.environ.get("MONGO_URL")
DB_NAME = os.environ.get("DB_NAME", "bluetooth_messaging_db")

client = motor.motor_asyncio.AsyncIOMotorClient(MONGO_URL)
database = client[DB_NAME]
users_collection = database.users
messages_collection = database.messages

# FastAPI app
app = FastAPI(title="Bluetooth-Style Messaging API")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Pydantic models
class User(BaseModel):
    id: str
    username: str
    device_id: str
    is_online: bool = True
    last_seen: datetime
    avatar_color: str

class Message(BaseModel):
    id: str
    sender_id: str
    receiver_id: str
    content: str
    timestamp: datetime
    message_type: str = "text"

class CreateUser(BaseModel):
    username: str

# WebSocket connection manager
class ConnectionManager:
    def __init__(self):
        self.active_connections: Dict[str, WebSocket] = {}
        self.user_connections: Dict[str, str] = {}  # user_id -> websocket_id

    async def connect(self, websocket: WebSocket, user_id: str):
        await websocket.accept()
        connection_id = str(uuid.uuid4())
        self.active_connections[connection_id] = websocket
        self.user_connections[user_id] = connection_id
        
        # Update user online status
        await users_collection.update_one(
            {"id": user_id},
            {"$set": {"is_online": True, "last_seen": datetime.now()}}
        )
        
        # Notify others that user is online
        await self.broadcast_user_status(user_id, True)
        return connection_id

    async def disconnect(self, user_id: str):
        if user_id in self.user_connections:
            connection_id = self.user_connections[user_id]
            if connection_id in self.active_connections:
                del self.active_connections[connection_id]
            del self.user_connections[user_id]
            
            # Update user offline status
            await users_collection.update_one(
                {"id": user_id},
                {"$set": {"is_online": False, "last_seen": datetime.now()}}
            )
            
            # Notify others that user is offline
            await self.broadcast_user_status(user_id, False)

    async def send_personal_message(self, message: dict, user_id: str):
        if user_id in self.user_connections:
            connection_id = self.user_connections[user_id]
            if connection_id in self.active_connections:
                websocket = self.active_connections[connection_id]
                try:
                    await websocket.send_text(json.dumps(message))
                    return True
                except:
                    # Connection is broken, remove it
                    await self.disconnect(user_id)
        return False

    async def broadcast_user_status(self, user_id: str, is_online: bool):
        message = {
            "type": "user_status",
            "user_id": user_id,
            "is_online": is_online,
            "timestamp": datetime.now().isoformat()
        }
        
        for connection_id, websocket in self.active_connections.items():
            try:
                await websocket.send_text(json.dumps(message))
            except:
                # Remove broken connections
                pass

manager = ConnectionManager()

# Generate unique device ID (simulating Bluetooth device ID)
def generate_device_id():
    return f"BT-{uuid.uuid4().hex[:8].upper()}"

def generate_avatar_color():
    colors = ["#FF6B6B", "#4ECDC4", "#45B7D1", "#96CEB4", "#FECA57", "#FF9FF3", "#54A0FF", "#5F27CD"]
    import random
    return random.choice(colors)

# API Routes
@app.get("/api/health")
async def health_check():
    return {"status": "healthy"}

@app.post("/api/users")
async def create_user(user_data: CreateUser):
    # Generate unique user ID and device ID
    user_id = str(uuid.uuid4())
    device_id = generate_device_id()
    
    # Check if username already exists
    existing_user = await users_collection.find_one({"username": user_data.username})
    if existing_user:
        raise HTTPException(status_code=400, detail="Username already exists")
    
    user = User(
        id=user_id,
        username=user_data.username,
        device_id=device_id,
        is_online=False,
        last_seen=datetime.now(),
        avatar_color=generate_avatar_color()
    )
    
    await users_collection.insert_one(user.dict())
    return {"user": user.dict(), "message": "User created successfully"}

@app.get("/api/users/{user_id}")
async def get_user(user_id: str):
    user = await users_collection.find_one({"id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user

@app.get("/api/users")
async def get_all_users(current_user_id: Optional[str] = None):
    query = {}
    if current_user_id:
        query = {"id": {"$ne": current_user_id}}
    
    users = await users_collection.find(query, {"_id": 0}).to_list(100)
    return {"users": users}

@app.get("/api/messages/{user_id}/{contact_id}")
async def get_messages(user_id: str, contact_id: str):
    messages = await messages_collection.find({
        "$or": [
            {"sender_id": user_id, "receiver_id": contact_id},
            {"sender_id": contact_id, "receiver_id": user_id}
        ]
    }, {"_id": 0}).sort("timestamp", 1).to_list(100)
    
    return {"messages": messages}

@app.post("/api/messages")
async def send_message(message_data: dict):
    message_id = str(uuid.uuid4())
    message = Message(
        id=message_id,
        sender_id=message_data["sender_id"],
        receiver_id=message_data["receiver_id"],
        content=message_data["content"],
        timestamp=datetime.now(),
        message_type=message_data.get("message_type", "text")
    )
    
    # Save message to database
    await messages_collection.insert_one(message.dict())
    
    # Send message via WebSocket to receiver
    websocket_message = {
        "type": "new_message",
        "message": message.dict()
    }
    
    # Convert datetime to string for JSON serialization
    websocket_message["message"]["timestamp"] = message.timestamp.isoformat()
    
    success = await manager.send_personal_message(websocket_message, message_data["receiver_id"])
    
    return {"message": message.dict(), "delivered": success}

# WebSocket endpoint
@app.websocket("/api/ws/{user_id}")
async def websocket_endpoint(websocket: WebSocket, user_id: str):
    connection_id = await manager.connect(websocket, user_id)
    
    try:
        while True:
            data = await websocket.receive_text()
            message_data = json.loads(data)
            
            # Handle different message types
            if message_data.get("type") == "ping":
                await websocket.send_text(json.dumps({"type": "pong"}))
            elif message_data.get("type") == "typing":
                # Forward typing indicator to receiver
                typing_message = {
                    "type": "typing",
                    "sender_id": user_id,
                    "is_typing": message_data.get("is_typing", False)
                }
                await manager.send_personal_message(typing_message, message_data.get("receiver_id"))
            
    except WebSocketDisconnect:
        await manager.disconnect(user_id)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)