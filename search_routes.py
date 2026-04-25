"""
Search API Routes
FastAPI endpoints for document search functionality.
"""

from typing import Optional, Dict, Any
from datetime import datetime
from fastapi import APIRouter, HTTPException, Query, Depends, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from search_indexer import get_search_indexer, queue_document_indexing
from document_store import get_document_store
from search_history import get_search_history_manager, RateLimitExceeded

# Create router
search_router = APIRouter(prefix="/api/search", tags=["search"])


# Request/Response models
class SearchRequest(BaseModel):
    query: str
    file_type: Optional[str] = None
    account_id: Optional[str] = None
    date_from: Optional[str] = None
    date_to: Optional[str] = None
    limit: int = 20


class SearchResult(BaseModel):
    document_id: str
    filename: str
    file_type: str
    account_name: Optional[str]
    uploaded_at: str
    score: float
    highlight: str


class SearchResponse(BaseModel):
    success: bool
    query: str
    total: int
    results: list[SearchResult]
    filters: Dict[str, Any]
    processing_time_ms: float


class FilterOptionsResponse(BaseModel):
    success: bool
    file_types: list[Dict[str, Any]]
    accounts: list[Dict[str, Any]]


# Dependency for tenant extraction
async def get_tenant_id(request: Request) -> str:
    """
    Extract tenant ID from request.
    In production, this would come from JWT token or API key metadata.
    For demo, use a default tenant or extract from header.
    """
    tenant_id = request.headers.get("X-Tenant-ID")
    if not tenant_id:
        # Default tenant for demo
        tenant_id = "default"
    return tenant_id


@search_router.get("/", response_model=SearchResponse)
async def search_documents(
    q: str = Query(..., min_length=1, description="Search query"),
    type: Optional[str] = Query(None, description="Filter by file type"),
    account: Optional[str] = Query(None, description="Filter by account ID"),
    date_from: Optional[str] = Query(None, description="Start date (ISO format)"),
    date_to: Optional[str] = Query(None, description="End date (ISO format)"),
    limit: int = Query(20, ge=1, le=100, description="Max results"),
    tenant_id: str = Depends(get_tenant_id)
):
    """
    Search documents with full-text search.
    
    Returns documents matching the query with highlighted snippets.
    Results are filtered by tenant for isolation.
    """
    try:
        indexer = get_search_indexer()
        
        result = indexer.search(
            query=q,
            tenant_id=tenant_id,
            file_type=type,
            account_id=account,
            date_from=date_from,
            date_to=date_to,
            limit=limit
        )
        
        if not result["success"]:
            raise HTTPException(status_code=500, detail=result.get("error", "Search failed"))
        
        # Get filter options for the response
        filters = indexer.get_filter_options(tenant_id)
        
        return SearchResponse(
            success=True,
            query=result["query"],
            total=result["total"],
            results=[SearchResult(**r) for r in result["results"]],
            filters=filters,
            processing_time_ms=result["processing_time_ms"]
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Search error: {str(e)}")


@search_router.post("/", response_model=SearchResponse)
async def search_documents_post(
    request: SearchRequest,
    tenant_id: str = Depends(get_tenant_id)
):
    """
    Search documents with POST request (for complex queries).
    """
    return await search_documents(
        q=request.query,
        type=request.file_type,
        account=request.account_id,
        date_from=request.date_from,
        date_to=request.date_to,
        limit=request.limit,
        tenant_id=tenant_id
    )


@search_router.get("/filters", response_model=FilterOptionsResponse)
async def get_filter_options(
    tenant_id: str = Depends(get_tenant_id)
):
    """
    Get available filter options for the tenant.
    
    Returns list of file types and accounts with document counts.
    """
    try:
        indexer = get_search_indexer()
        options = indexer.get_filter_options(tenant_id)
        
        return FilterOptionsResponse(
            success=True,
            file_types=options["file_types"],
            accounts=options["accounts"]
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get filters: {str(e)}")


@search_router.get("/suggest")
async def get_search_suggestions(
    q: str = Query(..., min_length=2, description="Partial query"),
    limit: int = Query(5, ge=1, le=10),
    tenant_id: str = Depends(get_tenant_id)
):
    """
    Get search suggestions based on partial query.
    
    Returns suggested completions based on indexed content.
    """
    try:
        indexer = get_search_indexer()
        
        # Search with the partial query
        result = indexer.search(
            query=q,
            tenant_id=tenant_id,
            limit=limit
        )
        
        if not result["success"]:
            return {"success": False, "suggestions": []}
        
        # Extract unique terms from results
        suggestions = []
        seen = set()
        
        for doc in result["results"]:
            # Add filename as suggestion
            if doc["filename"] and doc["filename"] not in seen:
                suggestions.append({
                    "text": doc["filename"],
                    "type": "filename",
                    "document_id": doc["document_id"]
                })
                seen.add(doc["filename"])
            
            # Add account name as suggestion
            if doc["account_name"] and doc["account_name"] not in seen:
                suggestions.append({
                    "text": doc["account_name"],
                    "type": "account",
                    "document_id": doc["document_id"]
                })
                seen.add(doc["account_name"])
        
        return {
            "success": True,
            "query": q,
            "suggestions": suggestions[:limit]
        }
        
    except Exception as e:
        return {"success": False, "error": str(e), "suggestions": []}


@search_router.get("/recent")
async def get_recent_documents(
    limit: int = Query(10, ge=1, le=50),
    file_type: Optional[str] = None,
    tenant_id: str = Depends(get_tenant_id)
):
    """
    Get recently uploaded documents.
    
    Useful for "recent files" section in search UI.
    """
    try:
        store = get_document_store()
        
        documents = store.list_documents(
            tenant_id=tenant_id,
            file_type=file_type,
            limit=limit
        )
        
        results = []
        for doc in documents:
            results.append({
                "document_id": doc.document_id,
                "filename": doc.filename,
                "file_type": doc.file_type,
                "account_name": doc.account_name,
                "uploaded_at": doc.uploaded_at.isoformat() if doc.uploaded_at else None
            })
        
        return {
            "success": True,
            "total": len(results),
            "documents": results
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get recent documents: {str(e)}")


@search_router.get("/stats")
async def get_search_stats(
    tenant_id: str = Depends(get_tenant_id)
):
    """
    Get search statistics for the tenant.
    """
    try:
        store = get_document_store()
        stats = store.get_statistics(tenant_id)
        
        return {
            "success": True,
            "statistics": stats
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get stats: {str(e)}")


# ============================================================================
# Phase 3: Advanced Features
# ============================================================================

# Additional dependencies for user identification
async def get_user_id(request: Request) -> str:
    """
    Extract user ID from request.
    In production, this would come from JWT token.
    For demo, use header or generate from IP.
    """
    user_id = request.headers.get("X-User-ID")
    if not user_id:
        # Generate user ID from IP + User-Agent hash for demo
        import hashlib
        client_info = f"{request.client.host}:{request.headers.get('user-agent', 'unknown')}"
        user_id = hashlib.md5(client_info.encode()).hexdigest()[:16]
    return user_id


# Rate limiting check
async def check_rate_limit(request: Request, user_id: str = Depends(get_user_id)):
    """Dependency to check rate limit before processing request."""
    history_manager = get_search_history_manager()
    rate_info = history_manager.check_rate_limit(user_id)
    
    if not rate_info["allowed"]:
        raise HTTPException(
            status_code=429,
            detail={
                "error": "Rate limit exceeded",
                "limit": rate_info["limit"],
                "remaining": 0,
                "reset_time": rate_info["reset_time"].isoformat(),
                "retry_after_seconds": rate_info.get("retry_after_seconds", 60)
            }
        )
    
    # Store rate info in request state for response headers
    request.state.rate_limit = rate_info
    return rate_info


@search_router.get("/fuzzy")
async def fuzzy_search(
    q: str = Query(..., min_length=1, description="Search query with fuzzy matching"),
    type: Optional[str] = Query(None, description="Filter by file type"),
    account: Optional[str] = Query(None, description="Filter by account ID"),
    limit: int = Query(20, ge=1, le=100),
    fuzziness: int = Query(1, ge=0, le=2, description="Fuzziness level (0=exact, 1=typo-tolerant, 2=very-fuzzy)"),
    tenant_id: str = Depends(get_tenant_id),
    user_id: str = Depends(get_user_id),
    rate_info: Dict = Depends(check_rate_limit)
):
    """
    Fuzzy search with typo tolerance.
    
    Fuzziness levels:
    - 0: Exact matching (no fuzzy)
    - 1: Typo-tolerant (1 character difference) - default
    - 2: Very fuzzy (2 character differences)
    """
    try:
        import time
        start_time = time.time()
        
        indexer = get_search_indexer()
        
        # Perform fuzzy search
        result = indexer.fuzzy_search(
            query=q,
            tenant_id=tenant_id,
            file_type=type,
            account_id=account,
            limit=limit,
            fuzziness=fuzziness
        )
        
        if not result["success"]:
            raise HTTPException(status_code=500, detail=result.get("error", "Search failed"))
        
        response_time = (time.time() - start_time) * 1000
        
        # Track analytics
        history_manager = get_search_history_manager()
        history_manager.add_analytics(
            user_id=user_id,
            tenant_id=tenant_id,
            query=q,
            filters={"file_type": type, "account_id": account, "fuzzy": True, "fuzziness": fuzziness},
            result_count=result["total"],
            response_time_ms=response_time
        )
        
        response = {
            "success": True,
            "query": result["query"],
            "fuzzy_matched": result.get("fuzzy_matched", False),
            "suggested_query": result.get("suggested_query"),
            "total": result["total"],
            "results": result["results"],
            "processing_time_ms": result["processing_time_ms"]
        }
        
        # Add rate limit headers
        headers = {
            "X-RateLimit-Limit": str(rate_info["limit"]),
            "X-RateLimit-Remaining": str(rate_info["remaining"]),
            "X-RateLimit-Reset": rate_info["reset_time"].isoformat()
        }
        
        return JSONResponse(content=response, headers=headers)
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Fuzzy search error: {str(e)}")


@search_router.get("/history")
async def get_search_history(
    limit: int = Query(20, ge=1, le=100),
    tenant_id: str = Depends(get_tenant_id),
    user_id: str = Depends(get_user_id)
):
    """
    Get user's recent search history.
    """
    try:
        history_manager = get_search_history_manager()
        history = history_manager.get_search_history(user_id, tenant_id, limit)
        
        return {
            "success": True,
            "history": [
                {
                    "id": h.id,
                    "query": h.query,
                    "filters": h.filters,
                    "result_count": h.result_count,
                    "clicked_result": h.clicked_result,
                    "created_at": h.created_at.isoformat() if h.created_at else None
                }
                for h in history
            ]
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get history: {str(e)}")


@search_router.delete("/history")
async def clear_search_history(
    tenant_id: str = Depends(get_tenant_id),
    user_id: str = Depends(get_user_id)
):
    """
    Clear user's search history.
    """
    try:
        history_manager = get_search_history_manager()
        deleted_count = history_manager.clear_search_history(user_id, tenant_id)
        
        return {
            "success": True,
            "deleted_count": deleted_count
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to clear history: {str(e)}")


@search_router.post("/history/track")
async def track_search_click(
    request: Request,
    tenant_id: str = Depends(get_tenant_id),
    user_id: str = Depends(get_user_id)
):
    """
    Track when user clicks a search result.
    Updates search history with clicked document.
    """
    try:
        data = await request.json()
        query = data.get("query")
        document_id = data.get("document_id")
        
        if not query or not document_id:
            raise HTTPException(status_code=400, detail="query and document_id required")
        
        # Add to search history with clicked result
        history_manager = get_search_history_manager()
        history_id = history_manager.add_search_history(
            user_id=user_id,
            tenant_id=tenant_id,
            query=query,
            clicked_result=document_id
        )
        
        return {
            "success": True,
            "history_id": history_id
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to track click: {str(e)}")


# Saved searches endpoints
class SavedSearchRequest(BaseModel):
    name: str
    query: str
    file_type: Optional[str] = None
    account_id: Optional[str] = None
    is_quick_access: bool = False


@search_router.post("/saved")
async def save_search(
    request: SavedSearchRequest,
    tenant_id: str = Depends(get_tenant_id),
    user_id: str = Depends(get_user_id)
):
    """
    Save a search for quick re-run.
    """
    try:
        filters = {}
        if request.file_type:
            filters["file_type"] = request.file_type
        if request.account_id:
            filters["account_id"] = request.account_id
        
        history_manager = get_search_history_manager()
        saved_id = history_manager.save_search(
            user_id=user_id,
            tenant_id=tenant_id,
            name=request.name,
            query=request.query,
            filters=filters if filters else None,
            is_quick_access=request.is_quick_access
        )
        
        return {
            "success": True,
            "saved_id": saved_id,
            "message": f"Search '{request.name}' saved successfully"
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save search: {str(e)}")


@search_router.get("/saved")
async def get_saved_searches(
    quick_access_only: bool = Query(False, description="Only return quick-access searches"),
    tenant_id: str = Depends(get_tenant_id),
    user_id: str = Depends(get_user_id)
):
    """
    Get user's saved searches.
    """
    try:
        history_manager = get_search_history_manager()
        saved = history_manager.get_saved_searches(
            user_id=user_id, 
            tenant_id=tenant_id,
            quick_access_only=quick_access_only
        )
        
        return {
            "success": True,
            "saved_searches": [
                {
                    "id": s.id,
                    "name": s.name,
                    "query": s.query,
                    "filters": s.filters,
                    "is_quick_access": s.is_quick_access,
                    "created_at": s.created_at.isoformat() if s.created_at else None,
                    "last_run_at": s.last_run_at.isoformat() if s.last_run_at else None,
                    "run_count": s.run_count
                }
                for s in saved
            ]
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get saved searches: {str(e)}")


@search_router.post("/saved/{saved_id}/run")
async def run_saved_search(
    saved_id: str,
    tenant_id: str = Depends(get_tenant_id),
    user_id: str = Depends(get_user_id),
    rate_info: Dict = Depends(check_rate_limit)
):
    """
    Run a saved search and return results.
    """
    try:
        import time
        start_time = time.time()
        
        history_manager = get_search_history_manager()
        
        # Get saved search
        saved_searches = history_manager.get_saved_searches(user_id, tenant_id)
        saved = next((s for s in saved_searches if s.id == saved_id), None)
        
        if not saved:
            raise HTTPException(status_code=404, detail="Saved search not found")
        
        # Run the search
        indexer = get_search_indexer()
        result = indexer.search(
            query=saved.query,
            tenant_id=tenant_id,
            file_type=saved.filters.get("file_type") if saved.filters else None,
            account_id=saved.filters.get("account_id") if saved.filters else None,
            limit=20
        )
        
        # Update run statistics
        history_manager.run_saved_search(saved_id)
        
        response_time = (time.time() - start_time) * 1000
        
        # Track analytics
        history_manager.add_analytics(
            user_id=user_id,
            tenant_id=tenant_id,
            query=saved.query,
            filters=saved.filters,
            result_count=result["total"],
            response_time_ms=response_time
        )
        
        response = {
            "success": True,
            "saved_search": {
                "id": saved.id,
                "name": saved.name,
                "query": saved.query
            },
            "total": result["total"],
            "results": result["results"],
            "processing_time_ms": result["processing_time_ms"]
        }
        
        headers = {
            "X-RateLimit-Limit": str(rate_info["limit"]),
            "X-RateLimit-Remaining": str(rate_info["remaining"]),
            "X-RateLimit-Reset": rate_info["reset_time"].isoformat()
        }
        
        return JSONResponse(content=response, headers=headers)
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to run saved search: {str(e)}")


@search_router.delete("/saved/{saved_id}")
async def delete_saved_search(
    saved_id: str,
    tenant_id: str = Depends(get_tenant_id),
    user_id: str = Depends(get_user_id)
):
    """
    Delete a saved search.
    """
    try:
        history_manager = get_search_history_manager()
        deleted = history_manager.delete_saved_search(saved_id, user_id)
        
        if not deleted:
            raise HTTPException(status_code=404, detail="Saved search not found")
        
        return {
            "success": True,
            "message": "Saved search deleted"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to delete saved search: {str(e)}")


# Analytics endpoints (admin/tenant-level)
@search_router.get("/analytics/summary")
async def get_analytics_summary(
    since_days: int = Query(30, ge=1, le=365, description="Number of days to include"),
    tenant_id: str = Depends(get_tenant_id)
):
    """
    Get search analytics summary for the tenant.
    
    Requires admin permissions in production.
    """
    try:
        history_manager = get_search_history_manager()
        summary = history_manager.get_search_analytics_summary(tenant_id, since_days)
        
        return {
            "success": True,
            "period_days": since_days,
            "summary": summary
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get analytics: {str(e)}")


@search_router.get("/analytics/zero-results")
async def get_zero_result_queries(
    limit: int = Query(100, ge=1, le=500),
    since_days: int = Query(30, ge=1, le=365),
    tenant_id: str = Depends(get_tenant_id)
):
    """
    Get queries that returned no results.
    
    Useful for identifying content gaps or search quality issues.
    """
    try:
        history_manager = get_search_history_manager()
        queries = history_manager.get_zero_result_queries(tenant_id, limit, since_days)
        
        return {
            "success": True,
            "period_days": since_days,
            "zero_result_queries": queries
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get zero-result queries: {str(e)}")
