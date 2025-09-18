from fastapi import FastAPI, APIRouter, HTTPException, Query, Path
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, HttpUrl
from typing import List, Optional, Dict, Any
import uuid
from datetime import datetime
from bson import ObjectId
import json
import hashlib
import time
import requests
import asyncio

# Emergency imports
from emergentintegrations.llm.chat import LlmChat, UserMessage

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# API Keys
EMERGENT_LLM_KEY = os.environ.get('EMERGENT_LLM_KEY')
SPOONACULAR_API_KEY = os.environ.get('SPOONACULAR_API_KEY', 'demo_key')

app = FastAPI(title="Cooking App API", version="1.0.0")
api_router = APIRouter(prefix="/api")

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Models
class PyObjectId(ObjectId):
    @classmethod
    def __get_validators__(cls):
        yield cls.validate

    @classmethod
    def validate(cls, v):
        if not ObjectId.is_valid(v):
            raise ValueError("Invalid objectid")
        return ObjectId(v)

    @classmethod
    def __modify_schema__(cls, field_schema):
        field_schema.update(type="string")

class Recipe(BaseModel):
    id: Optional[PyObjectId] = Field(default_factory=PyObjectId, alias="_id")
    spoonacular_id: Optional[int] = None
    title: str
    image: Optional[str] = None
    ready_in_minutes: Optional[int] = None
    servings: Optional[int] = None
    ingredients: List[str] = []
    instructions: Optional[str] = None
    nutrition: Optional[Dict[str, Any]] = None
    source_url: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    
    class Config:
        allow_population_by_field_name = True
        arbitrary_types_allowed = True
        json_encoders = {ObjectId: str}

class User(BaseModel):
    id: Optional[PyObjectId] = Field(default_factory=PyObjectId, alias="_id")
    username: str
    email: Optional[str] = None
    favorite_recipes: List[str] = []  # Recipe IDs
    dietary_preferences: List[str] = []
    created_at: datetime = Field(default_factory=datetime.utcnow)
    
    class Config:
        allow_population_by_field_name = True
        arbitrary_types_allowed = True
        json_encoders = {ObjectId: str}

class ChatMessage(BaseModel):
    id: Optional[PyObjectId] = Field(default_factory=PyObjectId, alias="_id")
    user_id: str
    message: str
    response: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    
    class Config:
        allow_population_by_field_name = True
        arbitrary_types_allowed = True
        json_encoders = {ObjectId: str}

class RecipeSearchRequest(BaseModel):
    query: str
    cuisine: Optional[str] = None
    diet: Optional[str] = None
    number: int = 10

class ChatRequest(BaseModel):
    message: str
    user_id: Optional[str] = "default_user"

class UserCreateRequest(BaseModel):
    username: str
    email: Optional[str] = None

# Spoonacular Service
class SpoonacularService:
    def __init__(self):
        self.base_url = "https://api.spoonacular.com"
        self.api_key = SPOONACULAR_API_KEY
        self._request_cache = {}
        
    def _cache_key(self, endpoint: str, params: Dict[str, Any]) -> str:
        cache_data = f"{endpoint}:{json.dumps(params, sort_keys=True)}"
        return hashlib.md5(cache_data.encode()).hexdigest()
    
    def _make_request(self, endpoint: str, params: Dict[str, Any]) -> Dict[str, Any]:
        cache_key = self._cache_key(endpoint, params)
        if cache_key in self._request_cache:
            cache_entry = self._request_cache[cache_key]
            if time.time() - cache_entry['timestamp'] < 3600:  # 1 hour cache
                return cache_entry['data']
        
        params['apiKey'] = self.api_key
        url = f"{self.base_url}/{endpoint}"
        
        try:
            response = requests.get(url, params=params, timeout=30)
            response.raise_for_status()
            data = response.json()
            
            # Cache response
            self._request_cache[cache_key] = {
                'data': data,
                'timestamp': time.time()
            }
            
            return data
        except requests.exceptions.RequestException as e:
            logger.error(f"Spoonacular API error: {str(e)}")
            # Return mock data for demo
            return self._get_mock_data(endpoint, params)
    
    def _get_mock_data(self, endpoint: str, params: Dict[str, Any]) -> Dict[str, Any]:
        """Return mock data when API is unavailable"""
        if 'complexSearch' in endpoint:
            return {
                "results": [
                    {
                        "id": 716429,
                        "title": "Pasta com Alho e Couve-flor",
                        "image": "https://spoonacular.com/recipeImages/716429-312x231.jpg",
                        "readyInMinutes": 30,
                        "servings": 2,
                        "extendedIngredients": [
                            {
                                "id": 11135,
                                "name": "couve-flor",
                                "amount": 1,
                                "unit": "cabeça",
                                "original": "1 cabeça de couve-flor"
                            }
                        ]
                    }
                ]
            }
        return {}
    
    async def search_recipes(self, search_request: RecipeSearchRequest) -> List[Recipe]:
        params = {
            'query': search_request.query,
            'number': search_request.number,
            'addRecipeInformation': True,
            'fillIngredients': True
        }
        
        if search_request.cuisine:
            params['cuisine'] = search_request.cuisine
        if search_request.diet:
            params['diet'] = search_request.diet
            
        data = self._make_request('recipes/complexSearch', params)
        recipes = []
        
        for recipe_data in data.get('results', []):
            recipe = Recipe(
                spoonacular_id=recipe_data.get('id'),
                title=recipe_data.get('title', ''),
                image=recipe_data.get('image'),
                ready_in_minutes=recipe_data.get('readyInMinutes'),
                servings=recipe_data.get('servings'),
                ingredients=[ing.get('original', '') for ing in recipe_data.get('extendedIngredients', [])],
                source_url=recipe_data.get('sourceUrl')
            )
            recipes.append(recipe)
            
        return recipes

# AI Chat Service
class ChatService:
    def __init__(self):
        self.api_key = EMERGENT_LLM_KEY
        
    async def get_cooking_response(self, message: str, user_id: str) -> str:
        try:
            chat = LlmChat(
                api_key=self.api_key,
                session_id=f"cooking_chat_{user_id}",
                system_message="""Você é um assistente de culinária especializado em ajudar pessoas a cozinhar. 
                Você deve:
                1. Dar dicas práticas de cozinha
                2. Sugerir receitas baseadas em ingredientes disponíveis
                3. Ajudar com técnicas de preparo
                4. Oferecer alternativas para ingredientes
                5. Dar conselhos nutricionais básicos
                6. Sempre responder em português brasileiro
                7. Ser amigável e encorajador
                
                Mantenha suas respostas focadas em culinária e seja sempre útil e prático."""
            ).with_model("openai", "gpt-4o")
            
            user_message = UserMessage(text=message)
            response = await chat.send_message(user_message)
            
            return response
        except Exception as e:
            logger.error(f"AI Chat error: {str(e)}")
            return "Desculpe, estou tendo problemas técnicos. Tente novamente em alguns minutos. 🍳"

# Initialize services
spoonacular_service = SpoonacularService()  
chat_service = ChatService()

# Routes
@api_router.get("/")
async def root():
    return {"message": "Cooking App API", "status": "healthy"}

@api_router.post("/recipes/search")
async def search_recipes(search_request: RecipeSearchRequest):
    try:
        recipes = await spoonacular_service.search_recipes(search_request)
        # Save to database
        for recipe in recipes:
            recipe_dict = recipe.dict(by_alias=True)
            recipe_dict.pop('_id', None)  # Remove _id for insertion
            await db.recipes.update_one(
                {"spoonacular_id": recipe.spoonacular_id},
                {"$set": recipe_dict},
                upsert=True
            )
        return recipes
    except Exception as e:
        logger.error(f"Search error: {str(e)}")
        raise HTTPException(status_code=500, detail="Erro na busca de receitas")

@api_router.get("/recipes")
async def get_recipes():
    try:
        recipes = await db.recipes.find().limit(20).to_list(20)
        return recipes
    except Exception as e:
        logger.error(f"Get recipes error: {str(e)}")
        raise HTTPException(status_code=500, detail="Erro ao buscar receitas")

@api_router.post("/users")
async def create_user(user_request: UserCreateRequest):
    try:
        user = User(**user_request.dict())
        user_dict = user.dict(by_alias=True)
        user_dict.pop('_id', None)
        result = await db.users.insert_one(user_dict)
        user_dict['_id'] = str(result.inserted_id)
        return user_dict
    except Exception as e:
        logger.error(f"Create user error: {str(e)}")
        raise HTTPException(status_code=500, detail="Erro ao criar usuário")

@api_router.get("/users/{user_id}")
async def get_user(user_id: str):
    try:
        user = await db.users.find_one({"_id": ObjectId(user_id)})
        if not user:
            raise HTTPException(status_code=404, detail="Usuário não encontrado")
        user['_id'] = str(user['_id'])
        return user
    except Exception as e:
        logger.error(f"Get user error: {str(e)}")
        raise HTTPException(status_code=500, detail="Erro ao buscar usuário")

@api_router.post("/users/{user_id}/favorites/{recipe_id}")
async def add_favorite(user_id: str, recipe_id: str):
    try:
        await db.users.update_one(
            {"_id": ObjectId(user_id)},
            {"$addToSet": {"favorite_recipes": recipe_id}}
        )
        return {"message": "Receita adicionada aos favoritos"}
    except Exception as e:
        logger.error(f"Add favorite error: {str(e)}")
        raise HTTPException(status_code=500, detail="Erro ao adicionar favorito")

@api_router.delete("/users/{user_id}/favorites/{recipe_id}")
async def remove_favorite(user_id: str, recipe_id: str):
    try:
        await db.users.update_one(
            {"_id": ObjectId(user_id)},
            {"$pull": {"favorite_recipes": recipe_id}}
        )
        return {"message": "Receita removida dos favoritos"}
    except Exception as e:
        logger.error(f"Remove favorite error: {str(e)}")
        raise HTTPException(status_code=500, detail="Erro ao remover favorito")

@api_router.post("/chat")
async def chat_with_ai(chat_request: ChatRequest):
    try:
        response = await chat_service.get_cooking_response(
            chat_request.message, 
            chat_request.user_id
        )
        
        # Save chat to database
        chat_message = ChatMessage(
            user_id=chat_request.user_id,
            message=chat_request.message,
            response=response
        )
        chat_dict = chat_message.dict(by_alias=True)
        chat_dict.pop('_id', None)
        await db.chat_messages.insert_one(chat_dict)
        
        return {"response": response}
    except Exception as e:
        logger.error(f"Chat error: {str(e)}")
        raise HTTPException(status_code=500, detail="Erro no chat")

@api_router.get("/chat/{user_id}")
async def get_chat_history(user_id: str, limit: int = 20):
    try:
        messages = await db.chat_messages.find(
            {"user_id": user_id}
        ).sort("timestamp", -1).limit(limit).to_list(limit)
        
        for msg in messages:
            msg['_id'] = str(msg['_id'])
            
        return messages
    except Exception as e:
        logger.error(f"Get chat history error: {str(e)}")
        raise HTTPException(status_code=500, detail="Erro ao buscar histórico")

app.include_router(api_router)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)