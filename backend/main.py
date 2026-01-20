"""FastAPI backend for LLM Council."""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import List, Dict, Any, Optional
import uuid
import json
import asyncio
import httpx

from . import storage
from . import config
from .council import run_full_council, generate_conversation_title, stage1_collect_responses, stage2_collect_rankings, stage3_synthesize_final, calculate_aggregate_rankings

app = FastAPI(title="LLM Council API")

# Enable CORS for local development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class CreateConversationRequest(BaseModel):
    """Request to create a new conversation."""
    pass


class SendMessageRequest(BaseModel):
    """Request to send a message in a conversation."""
    content: str


class ConversationMetadata(BaseModel):
    """Conversation metadata for list view."""
    id: str
    created_at: str
    title: str
    message_count: int


class Conversation(BaseModel):
    """Full conversation with all messages."""
    id: str
    created_at: str
    title: str
    messages: List[Dict[str, Any]]


class SettingsRequest(BaseModel):
    """Request to update settings."""
    council_models: List[str]
    chairman_model: str
    api_key: Optional[str] = None
    api_base_url: Optional[str] = None


class SettingsResponse(BaseModel):
    """Response with current settings."""
    council_models: List[str]
    chairman_model: str
    api_key: str = ""
    api_base_url: str = ""


class TestConnectionRequest(BaseModel):
    """Request to test API connection."""
    api_key: str
    api_base_url: str


@app.get("/api/settings", response_model=SettingsResponse)
async def get_settings():
    """Get current council settings."""
    settings = config.get_settings()
    return settings


@app.post("/api/settings")
async def update_settings(request: SettingsRequest):
    """Update council settings."""
    if not request.council_models:
        raise HTTPException(status_code=400, detail="At least one council model is required")
    if not request.chairman_model:
        raise HTTPException(status_code=400, detail="Chairman model is required")
    
    success = config.save_settings(
        request.council_models, 
        request.chairman_model,
        request.api_key,
        request.api_base_url
    )
    if not success:
        raise HTTPException(status_code=500, detail="Failed to save settings")
    
    return {"success": True, "message": "Settings saved successfully"}


@app.post("/api/settings/test-connection")
async def test_connection(request: TestConnectionRequest):
    """Test API connection with provided credentials."""
    if not request.api_key:
        return {"success": False, "message": "API Key is required"}
    if not request.api_base_url:
        return {"success": False, "message": "API Base URL is required"}
    
    # Construct the models endpoint to test connection
    api_url = f"{request.api_base_url.rstrip('/')}/models"
    
    headers = {
        "Authorization": f"Bearer {request.api_key}",
        "Content-Type": "application/json",
    }
    
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(api_url, headers=headers)
            
            if response.status_code == 200:
                return {"success": True, "message": "Connection successful!"}
            elif response.status_code == 401:
                return {"success": False, "message": "Invalid API Key"}
            elif response.status_code == 403:
                return {"success": False, "message": "API Key does not have permission"}
            else:
                return {"success": False, "message": f"API returned status {response.status_code}"}
    except httpx.TimeoutException:
        return {"success": False, "message": "Connection timeout - check the Base URL"}
    except httpx.ConnectError:
        return {"success": False, "message": "Cannot connect - check the Base URL"}
    except Exception as e:
        return {"success": False, "message": f"Connection failed: {str(e)}"}


class TestModelRequest(BaseModel):
    """Request to test a specific model."""
    model: str


@app.post("/api/settings/test-model")
async def test_model(request: TestModelRequest):
    """Test if a specific model is accessible."""
    from .openrouter import query_model
    
    if not request.model:
        return {"success": False, "message": "Model name is required"}
    
    # Send a minimal test message
    test_messages = [{"role": "user", "content": "Hi"}]
    
    try:
        result = await query_model(request.model, test_messages, timeout=15.0)
        
        if result is not None:
            return {"success": True, "message": "Model is accessible"}
        else:
            return {"success": False, "message": "Model not accessible or API key invalid"}
    except Exception as e:
        return {"success": False, "message": f"Test failed: {str(e)}"}


@app.get("/")
async def root():
    """Health check endpoint."""
    return {"status": "ok", "service": "LLM Council API"}


@app.get("/api/conversations", response_model=List[ConversationMetadata])
async def list_conversations():
    """List all conversations (metadata only)."""
    return storage.list_conversations()


@app.post("/api/conversations", response_model=Conversation)
async def create_conversation(request: CreateConversationRequest):
    """Create a new conversation."""
    conversation_id = str(uuid.uuid4())
    conversation = storage.create_conversation(conversation_id)
    return conversation


@app.get("/api/conversations/{conversation_id}", response_model=Conversation)
async def get_conversation(conversation_id: str):
    """Get a specific conversation with all its messages."""
    conversation = storage.get_conversation(conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return conversation


@app.delete("/api/conversations/{conversation_id}")
async def delete_conversation(conversation_id: str):
    """Delete a conversation."""
    success = storage.delete_conversation(conversation_id)
    if not success:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return {"success": True}


class RenameConversationRequest(BaseModel):
    """Request to rename a conversation."""
    title: str


@app.patch("/api/conversations/{conversation_id}")
async def rename_conversation(conversation_id: str, request: RenameConversationRequest):
    """Rename a conversation."""
    success = storage.update_conversation_title(conversation_id, request.title)
    if not success:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return {"success": True}


@app.post("/api/conversations/{conversation_id}/message")
async def send_message(conversation_id: str, request: SendMessageRequest):
    """
    Send a message and run the 3-stage council process.
    Returns the complete response with all stages.
    """
    # Check if conversation exists
    conversation = storage.get_conversation(conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    # Check if this is the first message
    is_first_message = len(conversation["messages"]) == 0

    # Add user message
    storage.add_user_message(conversation_id, request.content)

    # If this is the first message, generate a title
    if is_first_message:
        title = await generate_conversation_title(request.content)
        storage.update_conversation_title(conversation_id, title)

    # Run the 3-stage council process
    stage1_results, stage2_results, stage3_result, metadata = await run_full_council(
        request.content
    )

    # Add assistant message with all stages
    storage.add_assistant_message(
        conversation_id,
        stage1_results,
        stage2_results,
        stage3_result
    )

    # Return the complete response with metadata
    return {
        "stage1": stage1_results,
        "stage2": stage2_results,
        "stage3": stage3_result,
        "metadata": metadata
    }


@app.post("/api/conversations/{conversation_id}/message/stream")
async def send_message_stream(conversation_id: str, request: SendMessageRequest):
    """
    Send a message and stream the 3-stage council process.
    Returns Server-Sent Events as each stage completes.
    """
    # Check if conversation exists
    conversation = storage.get_conversation(conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    # Check if this is the first message
    is_first_message = len(conversation["messages"]) == 0

    async def event_generator():
        try:
            # Add user message
            storage.add_user_message(conversation_id, request.content)

            # Start title generation in parallel (don't await yet)
            title_task = None
            if is_first_message:
                title_task = asyncio.create_task(generate_conversation_title(request.content))

            # Stage 1: Collect responses
            yield f"data: {json.dumps({'type': 'stage1_start'})}\n\n"
            stage1_results = await stage1_collect_responses(request.content)
            yield f"data: {json.dumps({'type': 'stage1_complete', 'data': stage1_results})}\n\n"

            # Stage 2: Collect rankings
            yield f"data: {json.dumps({'type': 'stage2_start'})}\n\n"
            stage2_results, label_to_model = await stage2_collect_rankings(request.content, stage1_results)
            aggregate_rankings = calculate_aggregate_rankings(stage2_results, label_to_model)
            yield f"data: {json.dumps({'type': 'stage2_complete', 'data': stage2_results, 'metadata': {'label_to_model': label_to_model, 'aggregate_rankings': aggregate_rankings}})}\n\n"

            # Stage 3: Synthesize final answer
            yield f"data: {json.dumps({'type': 'stage3_start'})}\n\n"
            stage3_result = await stage3_synthesize_final(request.content, stage1_results, stage2_results)
            yield f"data: {json.dumps({'type': 'stage3_complete', 'data': stage3_result})}\n\n"

            # Wait for title generation if it was started
            if title_task:
                title = await title_task
                storage.update_conversation_title(conversation_id, title)
                yield f"data: {json.dumps({'type': 'title_complete', 'data': {'title': title}})}\n\n"

            # Save complete assistant message
            storage.add_assistant_message(
                conversation_id,
                stage1_results,
                stage2_results,
                stage3_result
            )

            # Send completion event
            yield f"data: {json.dumps({'type': 'complete'})}\n\n"

        except Exception as e:
            # Send error event
            yield f"data: {json.dumps({'type': 'error', 'message': str(e)})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
        }
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
